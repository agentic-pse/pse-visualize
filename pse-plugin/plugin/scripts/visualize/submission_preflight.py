#!/usr/bin/env python3
"""Audit a LaTeX submission directory or .tex entry point before journal or arXiv upload."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workflow"))
from pse_hook_common import context_root, find_records_dir, nearest_context


DEFAULT_MAX_MB = 10.0

SYNC_BIBLIOGRAPHY = Path(__file__).resolve().parents[1] / "sources/sync_bibliography.py"
BIB_EXPORT_DECLARATION = re.compile(
    r"(?im)^[ \t]*(?:[-*][ \t]+)?`?bibliography[ \t]+export[ \t]*:[ \t]*([^\r\n]*?)[ \t]*$"
)

BIB_CMD_RE = re.compile(r"\\(?:bibliography|addbibresource|printbibliography)\b")
INCLUDE_CMD_RE = re.compile(
    r"\\(?P<cmd>input|include|includegraphics)(?:\s*\[[^\]]*\])?\s*\{(?P<target>[^{}\n]+)\}"
)
GRAPHICSPATH_RE = re.compile(r"\\graphicspath\s*\{((?:\{[^{}]*\}\s*)+)\}")
# Split literal marker spellings so plugin placeholder checks do not match this source file.
PRIVATE_MARKER_RE = re.compile(
    r"\b(?:TO" + r"DO|FIX" + r"ME|XXX|NOTE\s+TO)\b",
    re.IGNORECASE,
)

STRAY_EDITORIAL_RE = re.compile(
    r"(?:^|[-_. ])(?:rebuttal|referee|reviewer|response[-_ ]?to[-_ ]?ref|cover[-_ ]?letter|"
    r"decision[-_ ]?letter|scratch|todo|notes|draft|latexdiff|diff)(?:$|[-_. ])",
    re.IGNORECASE,
)
STRAY_AUX_SUFFIXES = {
    ".aux", ".log", ".out", ".toc", ".lof", ".lot", ".fls", ".fdb_latexmk",
    ".synctex", ".nav", ".snm", ".vrb", ".blg", ".bcf", ".run.xml", ".bak",
}
STRAY_EXACT_NAMES = {".ds_store", "thumbs.db"}
GRAPHIC_EXTENSIONS = ("", ".pdf", ".png", ".jpg", ".jpeg", ".eps")

BLIND_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
BLIND_REPO_URL_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:github\.com|gitlab\.com|bitbucket\.org|orcid\.org)/[^\s}\\)]+",
    re.IGNORECASE,
)
BLIND_CMD_HEAD_RE = re.compile(
    r"\\(?P<cmd>author|affil|affiliation|institute|address|email|ead|thanks|orcid|orcidlink|orcidID)\*?(?![A-Za-z])",
    re.IGNORECASE,
)
BLIND_ACK_RE = re.compile(
    r"\\(?:section|subsection|paragraph)\*?\s*\{[^}]*(?:acknowledg|funding|grant)[^}]*\}"
    r"|\\begin\{(?:acknowledgments?|funding)\}",
    re.IGNORECASE,
)
ANONYMOUS_RE = re.compile(r"^\s*(?:anonymous(?:\s+authors?)?|blinded|redacted|omitted)?\s*$", re.IGNORECASE)


# Undefined-macro check. A macro counts as defined when the bundle, the loaded class or packages
# (read through kpsewhich, following their own loads), or the TeX primitives below define it.
MACRO_USE_RE = re.compile(r"(?<!\\)(?:\\\\)*\\([A-Za-z]+)")
DEFINITION_RE = re.compile(
    r"\\(?:[egx]?def|let|global\s*\\let|futurelet\s*\\[A-Za-z]+|(?:re)?newcommand|providecommand|newrobustcmd"
    r"|renewrobustcmd|providerobustcmd|(?:New|Renew|Provide|Declare)(?!Option\b)[A-Za-z]+"
    r"|newtcbox|newif|newlength|newcount|newdimen|newskip|newmuskip|newtoks"
    r"|newbox|newsavebox|newread|newwrite|newlanguage|newfam|newinsert|chardef|mathchardef|countdef|dimendef|skipdef"
    r"|toksdef|font|UnicodeMathSymbol\s*\{[^{}]*\}|cs_(?:new|g?set)(?:_protected)?(?:_nopar)?(?:_eq)?:[Nc]\w*"
    r")\*?\s*(?:<>)?\s*\{?\s*\\([A-Za-z]+)"
)
NAMED_DEFINITION_RE = re.compile(
    r"\\(?:@namedef|(?:re)?newenvironment\*?|(?:New|Renew|Provide|Declare)DocumentEnvironment|newtheorem\*?"
    r"|newcounter)\s*\{([A-Za-z]+)\}|\\csname\s*([A-Za-z]+)\s*\\endcsname")
PACKAGE_LOAD_RE = re.compile(
    r"\\(?:usepackage|RequirePackage|RequirePackageWithOptions|documentclass|LoadClass|LoadClassWithOptions"
    r"|usetheme|usecolortheme|usefonttheme|useinnertheme|useoutertheme)\s*(?:\[[^\]]*\])?\s*\{([^{}]+)\}"
    r"|\\input\s*\{?\s*([\w./-]+\.(?:tex|ltx|def|cfg|sty|code\.tex))")
LOAD_SUFFIX = {"documentclass": ".cls", "LoadClass": ".cls", "LoadClassWithOptions": ".cls",
               "usetheme": ".sty", "usecolortheme": ".sty", "usefonttheme": ".sty",
               "useinnertheme": ".sty", "useoutertheme": ".sty"}
THEME_PREFIX = {"usetheme": "beamertheme", "usecolortheme": "beamercolortheme", "usefonttheme": "beamerfonttheme",
                "useinnertheme": "beamerinnertheme", "useoutertheme": "beameroutertheme"}
# Drawing, code, and unit arguments hold macros that exist only inside them.
LOCAL_MACRO_REGION_RE = re.compile(
    r"(?s)\\begin\{(tikzpicture|pgfpicture|axis|semilogxaxis|semilogyaxis|loglogaxis|polaraxis|groupplot"
    r"|verbatim\*?|lstlisting|minted|comment|filecontents\*?|circuitikz|forest)\}.*?\\end\{\1\}"
    r"|\\verb\*?(.).*?\2|\\tikz\b[^;]*;"
    r"|\\(?:si|SI|unit|qty|SIrange|qtyrange|SIlist|qtylist|SIproduct|qtyproduct|tikzset|pgfplotsset|pgfkeys"
    r"|url|href|ce)\s*(?:\[[^\]]*\])?\s*\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}(?:\s*\{(?:[^{}]|\{[^{}]*\})*\})?"
)
# TeX82 and e-TeX primitives and common pdfTeX, LuaTeX, and XeTeX ones: no package file defines them.
PRIMITIVES = set("""
accent adjdemerits advance afterassignment aftergroup atop atopwithdelims badness baselineskip batchmode begingroup
belowdisplayshortskip belowdisplayskip binoppenalty botmark box boxmaxdepth brokenpenalty catcode char chardef
cleaders closein closeout clubpenalty copy count countdef cr crcr csname day deadcycles def defaulthyphenchar
defaultskewchar delcode delimiter delimiterfactor delimitershortfall dimen dimendef discretionary displayindent
displaylimits displaystyle displaywidowpenalty displaywidth divide doublehyphendemerits dp dump edef else
emergencystretch end endcsname endgroup endinput endlinechar eqno errhelp errmessage errorcontextlines
errorstopmode escapechar everycr everydisplay everyhbox everyjob everymath everypar everyvbox exhyphenpenalty
expandafter fam fi finalhyphendemerits firstmark floatingpenalty font fontdimen fontname futurelet gdef global
globaldefs halign hangafter hangindent hbadness hbox hfil hfill hfilneg hfuzz hoffset holdinginserts hrule hsize
hskip hss ht hyphenation hyphenchar hyphenpenalty if ifcase ifcat ifdim ifeof iffalse ifhbox ifhmode ifinner
ifmmode ifnum ifodd iftrue ifvbox ifvmode ifvoid ifx ignorespaces immediate indent input inputlineno insert
insertpenalties interlinepenalty jobname kern language lastbox lastkern lastpenalty lastskip lccode leaders left
lefthyphenmin leftskip leqno let limits linepenalty lineskip lineskiplimit long looseness lower lowercase mag mark
mathaccent mathbin mathchar mathchardef mathchoice mathclose mathcode mathinner mathop mathopen mathord mathpunct
mathrel mathsurround maxdeadcycles maxdepth meaning medmuskip message mkern month moveleft moveright mskip multiply
muskip muskipdef newlinechar noalign noboundary noexpand noindent nolimits nonscript nonstopmode nulldelimiterspace
nullfont number omit openin openout or outer output outputpenalty over overfullrule overline overwithdelims
pagedepth pagefilllstretch pagefillstretch pagefilstretch pagegoal pageshrink pagestretch pagetotal par parfillskip
parindent parshape parskip patterns pausing penalty postdisplaypenalty predisplaypenalty predisplaysize
pretolerance prevdepth prevgraf radical raise read relax relpenalty right righthyphenmin rightskip romannumeral
scriptfont scriptscriptfont scriptscriptstyle scriptspace scriptstyle scrollmode setbox setlanguage sfcode shipout
show showbox showboxbreadth showboxdepth showlists showthe skewchar skip skipdef spacefactor spaceskip span special
splitbotmark splitfirstmark splitmaxdepth splittopskip string tabskip textfont textstyle the thickmuskip
thinmuskip time toks toksdef tolerance topmark topskip tracingcommands tracinglostchars tracingmacros
tracingonline tracingoutput tracingpages tracingparagraphs tracingrestores tracingstats uccode uchyph underline
unhbox unhcopy unkern unpenalty unskip unvbox unvcopy uppercase vadjust valign vbadness vbox vcenter vfil vfill
vfilneg vfuzz voffset vrule vsize vskip vsplit vss vtop wd widowpenalty write xdef xleaders xspaceskip year
beginL beginR botmarks clubpenalties currentgrouplevel currentgrouptype currentifbranch currentiflevel
currentiftype detokenize dimexpr displaywidowpenalties endL endR eTeXrevision eTeXversion everyeof firstmarks
fontchardp fontcharht fontcharic fontcharwd glueexpr glueshrink glueshrinkorder gluestretch gluestretchorder
gluetomu ifcsname ifdefined iffontchar interactionmode interlinepenalties lastlinefit lastnodetype marks middle
muexpr mutoglue numexpr pagediscards parshapedimen parshapeindent parshapelength predisplaydirection protected
readline savinghyphcodes savingvdiscards scantokens showgroups showifs showtokens splitbotmarks splitdiscards
splitfirstmarks TeXXeTstate topmarks tracingassigns tracinggroups tracingifs tracingnesting tracingscantokens
unexpanded unless widowpenalties expanded shellescape strcmp pdfoutput pdfstrcmp pdfliteral pdfpageheight
pdfpagewidth pdfcompresslevel pdfminorversion pdfinfo pdfcatalog pdfstartlink pdfendlink pdfdest pdfximage
pdfrefximage pdfsavepos pdflastxpos pdflastypos pdfelapsedtime pdfresettimer pdfshellescape pdfuniformdeviate
pdfrandomseed pdfmdfivesum pdffilemoddate pdffilesize pdfescapestring pdfescapename directlua latelua
luaescapestring luatexversion luatexrevision pdfvariable pdfextension pdffeedback Uchar Umathchardef Umathcode
Udelimiter Uradical Uroot Umathaccent XeTeXversion
""".split())
# Kernel and common package macros, for scans without a TeX installation.
CORE_MACROS = set("""
documentclass usepackage begin end item section subsection subsubsection paragraph subparagraph chapter part
caption label ref pageref eqref cite citep citet citeauthor citeyear nocite bibliography bibliographystyle
addbibresource printbibliography footnote footnotemark footnotetext emph textbf textit texttt textrm textsf
textsc textup textsl textnormal textsuperscript textsubscript underline mbox makebox fbox framebox parbox raisebox
rule centering raggedright raggedleft newline linebreak pagebreak newpage clearpage cleardoublepage nobreak
allowbreak noindent vspace hspace smallskip medskip bigskip quad qquad enspace enskip thinspace negthinspace
ldots dots cdots vdots ddots today maketitle title author date thanks and tableofcontents listoffigures
listoftables appendix input include includeonly includegraphics graphicspath tiny scriptsize footnotesize small
normalsize large Large LARGE huge Huge bfseries itshape mdseries rmfamily sffamily ttfamily upshape slshape
scshape normalfont em selectfont fontsize setlength addtolength settowidth settoheight settodepth newcommand
renewcommand providecommand newenvironment renewenvironment newcounter setcounter addtocounter stepcounter
refstepcounter value arabic roman Roman alph Alph fnsymbol thepage thesection thefigure thetable theequation
textwidth linewidth textheight columnwidth paperwidth paperheight hline cline multicolumn tabularnewline
arraystretch tabcolsep arraycolsep extracolsep frac sqrt sum prod int oint lim limsup liminf sup inf max min
exp log ln sin cos tan sec csc cot arcsin arccos arctan sinh cosh tanh coth det dim gcd hom ker Pr arg deg
mathrm mathbf mathit mathsf mathtt mathcal mathnormal boldmath unboldmath ensuremath text operatorname
alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi rho
varrho sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi
Omega pm mp times div cdot ast star circ bullet cap cup vee wedge setminus oplus otimes leq le geq ge neq ne
equiv approx sim simeq cong propto ll gg subset supset subseteq supseteq in ni notin mid parallel perp
leftarrow rightarrow Leftarrow Rightarrow leftrightarrow Leftrightarrow to mapsto longrightarrow uparrow
downarrow infty partial nabla forall exists emptyset prime hbar ell Re Im aleph angle triangle neg lnot
langle rangle lfloor rfloor lceil rceil lbrace rbrace vert Vert backslash big Big bigg Bigg bigl bigr Bigl
Bigr hat bar vec dot ddot tilde widehat widetilde overline underbrace overbrace overrightarrow stackrel
substack binom dbinom tbinom dfrac tfrac boxed tag notag nonumber intertext xrightarrow xleftarrow mathbb
mathfrak varnothing leqslant geqslant lesssim gtrsim therefore because square checkmark
SI si num qty unit ang numrange qtyrange tablenum sisetup DeclareSIUnit toprule midrule bottomrule cmidrule
addlinespace specialrule href url hyperref hypersetup autoref nameref phantomsection texorpdfstring nolinkurl
hyperlink hypertarget color textcolor colorbox fcolorbox definecolor colorlet pagecolor cref Cref crefname
tikz usetikzlibrary pgfplotsset usepgfplotslibrary ce frametitle framesubtitle pause only uncover visible
invisible alt onslide alert structure usetheme usecolortheme usefonttheme useinnertheme useoutertheme
setbeamercolor setbeamerfont setbeamertemplate titlepage institute logo titlegraphic column againframe note
newrobustcmd DeclareRobustCommand NewDocumentCommand RenewDocumentCommand ProvideDocumentCommand
DeclareDocumentCommand NewDocumentEnvironment RenewDocumentEnvironment DeclareMathOperator newtheorem theoremstyle
newlength newsavebox savebox usebox sbox newif AtBeginDocument AtEndDocument makeatletter makeatother protect
RequirePackage PassOptionsToPackage PassOptionsToClass DocumentMetadata ProvidesPackage NeedsTeXFormat
ss ae AE oe OE o O aa AA l L i j S P dag ddag copyright pounds textbackslash textasciitilde textendash textemdash
textquotedblleft textquotedblright textregistered texttrademark textdegree textbullet slash LaTeX TeX LaTeXe
phantom vphantom hphantom smash mathstrut strut null leavevmode qedhere enquote nobreakspace space
geometry pagestyle thispagestyle rm bf it tt sf sc empty nointerlineskip arraybackslash path urlstyle
PackageError PackageWarning ClassError ClassWarning
""".split())

def _find_tex_files(names: list[str]) -> dict[str, Path]:
    """Resolve TeX input files with one kpsewhich call; missing names are absent from the result."""
    kpsewhich = shutil.which("kpsewhich")
    if not kpsewhich or not names:
        return {}
    try:
        result = subprocess.run([kpsewhich, *names], capture_output=True, text=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    found = {Path(line.strip()).name: Path(line.strip()) for line in result.stdout.splitlines() if line.strip()}
    return {name: found[name] for name in names if name in found}


def _definitions(text: str) -> set[str]:
    names = {match.group(1) for match in DEFINITION_RE.finditer(text)}
    for match in NAMED_DEFINITION_RE.finditer(text):
        name = match.group(1) or match.group(2)
        names |= {name, f"end{name}", f"the{name}"}
    names |= {f"{name[2:]}{state}" for name in list(names) if name.startswith("if") for state in ("true", "false")}
    return names


def _loads(text: str, inputs: bool = False) -> list[str]:
    """Class, package, and theme files a source loads; package files also follow their own inputs."""
    files = []
    for match in PACKAGE_LOAD_RE.finditer(text):
        if match.group(2):
            if inputs:
                files.append(match.group(2))
            continue
        command = re.match(r"\\(\w+)", match.group(0)).group(1)
        for name in match.group(1).split(","):
            name = name.strip()
            if name:
                files.append(THEME_PREFIX.get(command, "") + name + LOAD_SUFFIX.get(command, ".sty"))
    return files


def _package_definitions(requested: list[str], find_files) -> tuple[set[str], list[str]]:
    """Harvest definitions from the kernel and loaded files, breadth first; return names and unread packages."""
    defined: set[str] = set()
    unread = []
    seen: set[str] = set()
    level = ["latex.ltx", *requested]
    # shortcut: at most 600 files and regex harvesting; a macro made by a computed \csname loop needs a real build.
    while level and len(seen) < 600:
        level = [name for name in dict.fromkeys(level) if name not in seen]
        seen.update(level)
        found = find_files(level)
        following = []
        for name in level:
            path = found.get(name)
            if path is None:
                if name in requested:
                    unread.append(name)
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            defined |= _definitions(text)
            following += _loads(text, inputs=True)
        level = following
    return defined, unread


def _undefined_macro_findings(tex_files: list[Path], root_dir: Path, find_files=_find_tex_files) -> list["PreflightFinding"]:
    sources = {}
    for path in tex_files:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        sources[path] = "\n".join(_strip_tex_comment(line) for line in lines)
    # A fragment without a document class has unknown packages; only a complete document can be judged.
    if not any(re.search(r"\\documentclass\b", text) for text in sources.values()):
        return []
    local = [path for path in root_dir.rglob("*") if path.suffix.lower() in {".sty", ".cls", ".def"}]
    defined = PRIMITIVES | set().union(*(_definitions(text) for text in sources.values()))
    local_names = {path.name for path in local}
    for path in local:
        defined |= _definitions(path.read_text(encoding="utf-8", errors="replace"))
    requested = [name for text in sources.values() for name in _loads(text) if name not in local_names]
    harvested, unread = _package_definitions(requested, find_files)
    defined |= CORE_MACROS | harvested
    unread = list(dict.fromkeys(unread))
    # Without a readable TeX tree the core list is a sample, so its findings are advisory.
    caveat = ("no TeX installation was read" if not harvested
              else f"not inspected: {', '.join(unread)}" if unread else "")
    findings, reported = [], set()
    for path, text in sources.items():
        visible = LOCAL_MACRO_REGION_RE.sub(lambda match: re.sub(r"[^\n]", " ", match.group(0)), text)
        for match in MACRO_USE_RE.finditer(visible):
            name = match.group(1)
            if name in defined or name in reported:
                continue
            reported.add(name)
            message = f"\\{name} is used but defined neither in the submission nor in a loaded class or package"
            if caveat:
                message += f" ({caveat}; confirm with a full build)"
            findings.append(PreflightFinding(
                severity="warning" if caveat else "error", code="undefined_macro",
                path=path.relative_to(root_dir).as_posix(), line=visible.count("\n", 0, match.start()) + 1,
                message=message))
    return findings


@dataclass(frozen=True)
class PreflightFinding:
    severity: str  # error | warning
    code: str
    path: str
    line: int | None
    message: str

    def to_dict(self) -> dict[str, object]:
        return {
            "severity": self.severity,
            "code": self.code,
            "path": self.path,
            "line": self.line,
            "message": self.message,
        }


def _strip_tex_comment(line: str) -> str:
    """Return the non-comment portion of a TeX line (preserving escaped %)."""
    match = re.search(r"(?<!\\)(?:\\\\)*%", line)
    return line[: match.end() - 1] if match else line


def _scan_bracket_arg(text: str, pos: int) -> int:
    """Scan a balanced [...] optional TeX argument starting at text[pos] == '['."""
    n = len(text)
    bracket_depth = 1
    brace_depth = 0
    pos += 1
    while pos < n and bracket_depth > 0:
        ch = text[pos]
        if ch == "\\" and pos + 1 < n:
            pos += 2
            continue
        if ch == "{":
            brace_depth += 1
        elif ch == "}" and brace_depth > 0:
            brace_depth -= 1
        elif brace_depth == 0:
            if ch == "[":
                bracket_depth += 1
            elif ch == "]":
                bracket_depth -= 1
        pos += 1
    return pos


def _scan_blind_commands(stripped_text: str, rel_tex: str) -> list[PreflightFinding]:
    """Scan full comment-stripped TeX text for identifying commands with balanced braces."""
    findings: list[PreflightFinding] = []
    n = len(stripped_text)
    for match in BLIND_CMD_HEAD_RE.finditer(stripped_text):
        pos = match.end()
        while pos < n and stripped_text[pos].isspace():
            pos += 1
        while pos < n and stripped_text[pos] == "[":
            pos = _scan_bracket_arg(stripped_text, pos)
            while pos < n and stripped_text[pos].isspace():
                pos += 1
        if pos >= n or stripped_text[pos] != "{":
            continue
        depth = 1
        pos += 1
        val_start = pos
        while pos < n and depth > 0:
            ch = stripped_text[pos]
            if ch == "\\" and pos + 1 < n:
                pos += 2
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    break
            pos += 1
        raw_val = stripped_text[val_start:pos]
        val = " ".join(raw_val.split())
        cmd_raw = match.group("cmd")
        cmd_name = cmd_raw.lower()
        if cmd_name == "author" and ANONYMOUS_RE.match(val):
            continue
        if val or cmd_name in {"orcid", "orcidlink", "orcidid"}:
            lineno = stripped_text.count("\n", 0, match.start()) + 1
            findings.append(
                PreflightFinding(
                    severity="error",
                    code="double_blind_leak",
                    path=rel_tex,
                    line=lineno,
                    message=f"possible double-blind leak in \\{cmd_raw}{{{val}}}",
                )
            )
    return findings


def _is_absolute_tex_path(raw: str) -> bool:
    return raw.startswith("/") or bool(re.match(r"^[A-Za-z]:[\\/]", raw))


def _resolve_exact_case(base_dir: Path, rel_path: Path) -> tuple[bool, bool, str | None]:
    """Check whether base_dir/rel_path exists with exact filename casing.

    Returns (exists_exact, exists_case_mismatch, actual_relative_posix).
    """
    current = base_dir
    actual_parts: list[str] = []
    mismatched = False
    for part in rel_path.parts:
        if part in {"", "."}:
            continue
        if part == "..":
            current = current.parent
            actual_parts.append(part)
            continue
        if not current.is_dir():
            return False, False, None
        try:
            entries = list(current.iterdir())
        except OSError:
            return False, False, None
        names = {entry.name: entry for entry in entries}
        if part in names:
            current = names[part]
            actual_parts.append(part)
            continue
        lower_matches = [entry for entry in entries if entry.name.lower() == part.lower()]
        if lower_matches:
            chosen = sorted(lower_matches, key=lambda e: e.name)[0]
            current = chosen
            actual_parts.append(chosen.name)
            mismatched = True
            continue
        return False, False, None
    if not current.is_file():
        return False, False, None
    return (not mismatched), mismatched, "/".join(actual_parts)


def _find_referenced_file(
    raw_target: str,
    cmd: str,
    root_dir: Path,
    source_dir: Path,
    graphics_dirs: list[Path],
) -> tuple[str, str | None, Path | None]:
    """Resolve a relative TeX target.

    Returns (state, detail, resolved_path) where state is 'exact', 'case_mismatch', or 'missing'.
    """
    cleaned = raw_target.strip()
    target_path = Path(cleaned)
    known_graphic_exts = {ext for ext in GRAPHIC_EXTENSIONS if ext}
    extensions = (
        ("", ".tex")
        if cmd in {"input", "include"}
        else (("",) if target_path.suffix.lower() in known_graphic_exts else GRAPHIC_EXTENSIONS)
    )
    search_dirs: list[Path] = [root_dir]
    if source_dir != root_dir:
        search_dirs.append(source_dir)
    if cmd == "includegraphics":
        search_dirs.extend(graphics_dirs)

    mismatch_detail: str | None = None
    mismatch_resolved: Path | None = None
    for base in search_dirs:
        for ext in extensions:
            candidate = Path(cleaned + ext) if ext and not cleaned.endswith(ext) else target_path
            exact, mismatch, actual = _resolve_exact_case(base, candidate)
            if exact and actual is not None:
                return "exact", actual, (base / actual).resolve()
            if mismatch and mismatch_detail is None and actual is not None:
                mismatch_detail = actual
                mismatch_resolved = (base / actual).resolve()
    if mismatch_detail is not None:
        return "case_mismatch", mismatch_detail, mismatch_resolved
    return "missing", None, None


def _collect_graphics_paths(tex_files: list[Path], root_dir: Path) -> list[Path]:
    dirs: list[Path] = []
    for path in tex_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in GRAPHICSPATH_RE.finditer(text):
            for entry in re.findall(r"\{([^{}]+)\}", match.group(1)):
                p = Path(entry.strip())
                resolved = p if p.is_absolute() else (root_dir / p)
                if resolved.is_dir() and resolved not in dirs:
                    dirs.append(resolved)
    return dirs


def _discover_entry_and_root(target: Path) -> tuple[Path, Path | None]:
    if target.is_file():
        return target.parent.resolve(), target.resolve()
    root_dir = target.resolve()
    tex_candidates = sorted(root_dir.glob("*.tex"))
    for candidate in tex_candidates:
        text = candidate.read_text(encoding="utf-8", errors="replace")
        if r"\documentclass" in text:
            return root_dir, candidate.resolve()
    return root_dir, tex_candidates[0].resolve() if tex_candidates else None


def _bibliography_findings(root_dir: Path, bib_source: Path | None) -> list[PreflightFinding]:
    """Compare the project (and bundle) bibliography snapshot with its configured Better BibTeX export."""
    context = nearest_context(root_dir, Path(root_dir.anchor))
    project = context_root(context) if context else None
    context_path = context.relative_to(project).as_posix() if context else ""
    project_snapshot = find_records_dir(project) / "latex/references.bib" if project else None
    base, snapshot = (project, project_snapshot) if project else (root_dir, Path("references.bib"))
    if bib_source is None:
        if context is None:
            return []
        text = context.read_text(encoding="utf-8", errors="replace")
        declared = []
        for raw in BIB_EXPORT_DECLARATION.findall(text):
            cleaned = raw.strip().strip("`").strip()
            if not cleaned or cleaned.startswith("<"):
                continue
            declared.append(cleaned)
        if not declared:
            return []
        if len(declared) > 1:
            return [PreflightFinding(
                severity="warning", code="bibliography_export_unusable", path=context_path, line=None,
                message="several `bibliography export:` lines are declared; keep one (freshness not checked)")]
        try:
            bib_source = project / Path(declared[0]).expanduser()
        except RuntimeError as exc:
            return [PreflightFinding(
                severity="warning", code="bibliography_export_unusable", path=context_path, line=None,
                message=f"freshness not checked: {exc}")]

    try:
        source = bib_source.expanduser().resolve()
    except RuntimeError as exc:
        return [PreflightFinding(
            severity="warning", code="bibliography_export_unusable", path=snapshot.as_posix(), line=None,
            message=f"freshness not checked: {exc}")]

    targets: list[tuple[Path, str]] = [(base / snapshot, snapshot.as_posix())]
    bundle_bib = root_dir / "references.bib"
    if project is not None and bundle_bib.is_file() and bundle_bib.resolve() != (project / project_snapshot).resolve():
        targets.append((bundle_bib, "references.bib"))

    findings: list[PreflightFinding] = []
    for destination, rel_path in targets:
        result = subprocess.run(
            [sys.executable, str(SYNC_BIBLIOGRAPHY), str(source), str(destination), "--check"],
            capture_output=True, text=True, check=False,
        )
        if result.returncode == 0:
            continue
        if result.returncode == 1 and result.stdout.startswith("Bibliography differs"):
            command = shlex.join(["python3", str(SYNC_BIBLIOGRAPHY), str(source), str(destination)])
            findings.append(PreflightFinding(
                severity="error", code="bibliography_stale", path=rel_path, line=None,
                message=(f"snapshot is missing or differs from the Better BibTeX export {source}; "
                         f"refresh through the approved pse:zotero route: {command}"),
            ))
        else:
            reason = (result.stderr.strip().splitlines() or ["no diagnostic"])[-1]
            findings.append(PreflightFinding(
                severity="warning", code="bibliography_export_unusable", path=rel_path, line=None,
                message=f"freshness not checked: {reason}",
            ))
            break
    return findings


def audit_submission(
    target: Path,
    *,
    double_blind: bool = False,
    max_mb: float = DEFAULT_MAX_MB,
    bib_source: Path | None = None,
) -> dict[str, object]:
    root_dir, entry_tex = _discover_entry_and_root(target)
    findings: list[PreflightFinding] = []

    all_files = sorted(
        path
        for path in root_dir.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root_dir).parts
    )
    tex_files = [path for path in all_files if path.suffix.lower() == ".tex"]
    bbl_files = [path for path in all_files if path.suffix.lower() == ".bbl"]
    graphics_dirs = _collect_graphics_paths(tex_files, root_dir)

    uses_bibliography = False
    bib_first_loc: tuple[str, int] | None = None
    referenced_files: set[Path] = set()

    for tex_path in tex_files:
        rel_tex = tex_path.relative_to(root_dir).as_posix()
        lines = tex_path.read_text(encoding="utf-8", errors="replace").splitlines()
        stripped_lines: list[str] = []
        for lineno, raw_line in enumerate(lines, 1):
            # 1. Private comment / unresolved marker check (including inside % comments)
            marker = PRIVATE_MARKER_RE.search(raw_line)
            if marker:
                findings.append(
                    PreflightFinding(
                        severity="error",
                        code="private_marker",
                        path=rel_tex,
                        line=lineno,
                        message=f"unresolved private marker {marker.group(0)!r}",
                    )
                )

            code_line = _strip_tex_comment(raw_line)
            stripped_lines.append(code_line)
            if not code_line.strip():
                continue

            # 2. Bibliography usage detection
            if BIB_CMD_RE.search(code_line):
                uses_bibliography = True
                if bib_first_loc is None:
                    bib_first_loc = (rel_tex, lineno)

            # 3. \input / \include / \includegraphics path checks
            for match in INCLUDE_CMD_RE.finditer(code_line):
                cmd = match.group("cmd")
                raw_ref = match.group("target").strip()
                if "\\" in raw_ref:
                    # Skip dynamic macro paths
                    continue
                if _is_absolute_tex_path(raw_ref):
                    findings.append(
                        PreflightFinding(
                            severity="error",
                            code="absolute_path",
                            path=rel_tex,
                            line=lineno,
                            message=f"\\{cmd}{{{raw_ref}}} uses an absolute path; use a portable relative path",
                        )
                    )
                    continue
                state, actual, resolved_path = _find_referenced_file(
                    raw_ref, cmd, root_dir, tex_path.parent, graphics_dirs
                )
                if resolved_path is not None:
                    referenced_files.add(resolved_path)
                if state == "case_mismatch":
                    findings.append(
                        PreflightFinding(
                            severity="error",
                            code="case_mismatch",
                            path=rel_tex,
                            line=lineno,
                            message=(
                                f"\\{cmd}{{{raw_ref}}} does not match exact filename case on disk "
                                f"(found '{actual}')"
                            ),
                        )
                    )
                elif state == "missing":
                    findings.append(
                        PreflightFinding(
                            severity="error",
                            code="missing_include",
                            path=rel_tex,
                            line=lineno,
                            message=f"\\{cmd}{{{raw_ref}}} target file not found in submission directory",
                        )
                    )

            # 4. Double-blind anonymization checks (line-level patterns)
            if double_blind:
                for email in BLIND_EMAIL_RE.findall(code_line):
                    findings.append(
                        PreflightFinding(
                            severity="error",
                            code="double_blind_leak",
                            path=rel_tex,
                            line=lineno,
                            message=f"possible email leak in double-blind submission: {email}",
                        )
                    )
                for url in BLIND_REPO_URL_RE.findall(code_line):
                    findings.append(
                        PreflightFinding(
                            severity="error",
                            code="double_blind_leak",
                            path=rel_tex,
                            line=lineno,
                            message=f"possible identifying URL in double-blind submission: {url}",
                        )
                    )
                if BLIND_ACK_RE.search(code_line):
                    findings.append(
                        PreflightFinding(
                            severity="error",
                            code="double_blind_leak",
                            path=rel_tex,
                            line=lineno,
                            message="acknowledgments or funding block present in double-blind submission",
                        )
                    )

        if double_blind:
            findings.extend(_scan_blind_commands("\n".join(stripped_lines), rel_tex))

    # 5. Macros used but defined nowhere fail the build late; report them before upload.
    findings.extend(_undefined_macro_findings(tex_files, root_dir))

    # 5. Missing .bbl when bibliography commands are present
    if uses_bibliography:
        expected_bbl = entry_tex.with_suffix(".bbl") if entry_tex else None
        has_expected = expected_bbl is not None and expected_bbl.is_file()
        if not has_expected and not bbl_files:
            rel_path, line_num = bib_first_loc or (entry_tex.name if entry_tex else ".", None)
            findings.append(
                PreflightFinding(
                    severity="error",
                    code="missing_bbl",
                    path=rel_path,
                    line=line_num,
                    message="bibliography command present but no .bbl file found for arXiv/journal submission",
                )
            )

    # A configured Better BibTeX export must match the committed snapshot.
    findings.extend(_bibliography_findings(root_dir, bib_source))

    # 6. Stray editorial / rebuttal / cover-letter / scratch / auxiliary files
    bundle_bytes = 0
    for path in all_files:
        rel = path.relative_to(root_dir).as_posix()
        bundle_bytes += path.stat().st_size
        name_lower = path.name.lower()
        suffixes_lower = "".join(s.lower() for s in path.suffixes)
        if name_lower in STRAY_EXACT_NAMES or path.suffix.lower() in STRAY_AUX_SUFFIXES or suffixes_lower.endswith(".synctex.gz"):
            findings.append(
                PreflightFinding(
                    severity="warning",
                    code="stray_aux_file",
                    path=rel,
                    line=None,
                    message=f"stray build or OS file in submission bundle: {rel}",
                )
            )
        elif path.resolve() not in referenced_files and STRAY_EDITORIAL_RE.search(path.stem):
            findings.append(
                PreflightFinding(
                    severity="error",
                    code="stray_editorial_file",
                    path=rel,
                    line=None,
                    message=f"stray review, rebuttal, cover-letter, or scratch file in submission bundle: {rel}",
                )
            )

    # 7. Bundle size check
    max_bytes = int(max_mb * 1024 * 1024)
    if bundle_bytes > max_bytes:
        findings.append(
            PreflightFinding(
                severity="warning",
                code="bundle_size",
                path=".",
                line=None,
                message=(
                    f"submission bundle is {bundle_bytes / (1024 * 1024):.2f} MB "
                    f"(exceeds {max_mb:.1f} MB warning threshold)"
                ),
            )
        )

    errors = sum(1 for f in findings if f.severity == "error")
    warnings = sum(1 for f in findings if f.severity == "warning")
    status = "fail" if errors else ("warn" if warnings else "pass")
    return {
        "target": str(target),
        "root_dir": str(root_dir),
        "entry_tex": str(entry_tex) if entry_tex else None,
        "double_blind": double_blind,
        "bundle_bytes": bundle_bytes,
        "max_bytes": max_bytes,
        "status": status,
        "counts": {"errors": errors, "warnings": warnings, "total": len(findings)},
        "findings": [f.to_dict() for f in findings],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit a LaTeX submission directory or .tex entry point before upload."
    )
    parser.add_argument("target", type=Path, help="Submission directory or main .tex entry point")
    parser.add_argument(
        "--double-blind",
        action="store_true",
        help="Check for author, affiliation, email, acknowledgment, and repository URL leaks",
    )
    parser.add_argument(
        "--max-mb",
        type=float,
        default=DEFAULT_MAX_MB,
        help=f"Bundle size warning threshold in MB (default: {DEFAULT_MAX_MB})",
    )
    parser.add_argument(
        "--bib-source",
        type=Path,
        help="Better BibTeX export to check the snapshot against "
             "(default: the `bibliography export:` line in docs/pse/CONTEXT.md, or legacy docs/scientific/CONTEXT.md)",
    )
    parser.add_argument("--warnings-as-errors", action="store_true", help="Exit 1 on warnings too")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report")
    args = parser.parse_args(argv)

    if not args.target.exists():
        print(f"submission_preflight error: target does not exist: {args.target}", file=sys.stderr)
        return 2
    if args.max_mb <= 0:
        print("submission_preflight error: --max-mb must be positive", file=sys.stderr)
        return 2

    report = audit_submission(
        args.target, double_blind=args.double_blind, max_mb=args.max_mb, bib_source=args.bib_source
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for item in report["findings"]:
            loc = f"{item['path']}:{item['line']}" if item["line"] is not None else str(item["path"])
            print(f"{item['severity'].upper():7s} [{item['code']}] {loc}: {item['message']}")
        counts = report["counts"]
        mb = report["bundle_bytes"] / (1024 * 1024)
        print(
            f"Preflight {report['status']}: {counts['errors']} error(s), "
            f"{counts['warnings']} warning(s), bundle {mb:.2f} MB."
        )

    if report["counts"]["errors"] > 0:
        return 1
    if args.warnings_as_errors and report["counts"]["warnings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
