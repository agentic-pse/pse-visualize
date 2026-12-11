"""Bounded TeX source projection for prose inspection."""

from pathlib import Path
import re

SPACE = re.compile(r"\s*")
COMMAND = re.compile(r"\\([A-Za-z@]+)\*?|\\[^\n]")
INCLUDE = re.compile(r"\\(?:input|include)\s*\{([^{}\n]+)\}")
DEFINITION = re.compile(r"\\(?:newcommand|renewcommand|providecommand|DeclareRobustCommand|def)\*?\s*")
STORED_DEFINITION = re.compile(
    r"\\cs_(?:new|set)(?:_[a-z]+)*:[Nc]p?[nex]\s*(?:\\[A-Za-z_:@]+|\{[^{}]*\})(?:\s*#\d+)*"
    r"|\\expandafter\s*\\def\s*\\csname\b[^\\]*\\endcsname\b"
)
VALUE_SETTER = re.compile(r"(?m)^[ \t]*\\resultvalue[ \t]*\{[^{}\n]+\}[ \t]*\{[^{}\n]*\}[ \t]*$")
TABULAR = r"tabular\*?|tabularx|tabulary|longtable|tblr|longtblr"
HIDDEN_ENV = (r"verbatim\*?|lstlisting|minted|tikzpicture|pgfpicture|axis|groupplot|"
              r"semilog[xy]axis|loglogaxis|polaraxis|filecontents\*?|comment")
EQUATION_ENV = r"equation\*?|align\*?|gather\*?|displaymath|math|multline\*?"
INLINE_MATH = r"(?s)(?<!\\)\$\$.*?\$\$|(?<!\\)\$[^$]*?(?<!\\)\$|\\\(.*?\\\)|\\\[.*?\\\]"
QUANTITY = re.compile(r"\\(?:si|SI|unit|num|qty|numrange|qtyrange|tablenum|ang)\*?$")
HEADING = r"(?:sub)*section|chapter|paragraph"
DECLARATION = re.compile(
    r"\b(?:funding|disclaimers?|conflicts? of interest|competing interests?|"
    r"declarations? of (?:competing interest|interest)|disclosures?)\b", re.I
)
# Administrative back matter, by whole title: a study of "public funding" is still science.
_AVAILABLE = r"(?:(?:research|source|data|code|software|materials?)(?:\s*(?:,|and|&))*\s*)+"
_BACK_MATTER = (
    r"(?:funding|acknowledge?ments?|disclaimers?|disclosures?|declarations?(?:\s+of\s+(?:competing|conflicts?|interests?|generative|AI)\b[^.:]*)?"
    r"|(?:conflicts?\s*of|competing(?:\s+financial)?|financial)\s*interests?"
    r"|(?:credit\s+)?author(?:s|s['’]|['’]s)?\s*contributions?|credit\s+authorship\s+contributions?|author\s+information"
    r"|" + _AVAILABLE + r"availability|availability\s+of\s+" + _AVAILABLE
    + r"|ethics|ethical\s+approval|ethics\s+approval|(?:informed\s+)?consent(?:\s+(?:to|for)\s+\w+)?)"
)
_BACK_MATTER_TITLE = (r"(?:statements?\s+(?:of|on)\s+)?" + _BACK_MATTER + r"(?:\s*(?:,|and|&)+\s*" + _BACK_MATTER
                      + r")*(?:\s+(?:statements?|sources?|information))?")
BACK_MATTER = re.compile(r"\s*(?:[\dA-Z]+(?:\.\d+)*\.?\s+)?" + _BACK_MATTER_TITLE + r"\s*[.:]?\s*(?:\{[^}]*\}\s*)?", re.I)
RUN_IN_BACK_MATTER = re.compile(r"[\s*_]*" + _BACK_MATTER_TITLE + r"[\s*_]*[.:]", re.I)
# Publisher classes set the same sections as environments or commands.
BACK_MATTER_NAMES = (r"funding|acknowledge?ments?|acks?|disclaimer|disclosures?|conflictsofinterest|competinginterests?|"
                     r"authorcontributions?|dataavailability|codeavailability|ethics")
UNPRINTED = {
    "author": 1, "affiliation": 1, "affil": 1, "institute": 1, "address": 1,
    "orcid": 1, "orcidlink": 1, "orcidID": 1, "thanks": 1, "email": 1,
    "ead": 1, "corref": 1, "cortext": 2, "authorrunning": 1, "titlerunning": 1,
    "lstinputlisting": 1, "includegraphics": 1, "inputminted": 2, "graphicspath": 1,
    "label": 1, "bibliography": 1, "addbibresource": 1, "bibliographystyle": 1,
    "usepackage": 1, "documentclass": 1, "definecolor": 3, "colorlet": 2,
    "setlength": 2, "newlength": 1, "hypersetup": 1, "tnote": 1,
    "ref": 1, "eqref": 1, "pageref": 1, "autoref": 1, "cref": 1, "Cref": 1,
    "includeonly": 1, "addplot": 1, "addplot3": 1,
}


def blank(text):
    return re.sub(r"[^\n]", " ", text)


def hide(pattern, text, flags=0):
    return re.sub(pattern, lambda match: blank(match[0]), text, flags=flags)


TYPST_STATEMENT = {"let", "set", "show", "import", "include"}
TYPST_BRANCH = {"if", "for", "while", "else"}
TYPST_LABEL = re.compile(r"<[A-Za-z][\w:.-]*>")
TYPST_NAME = re.compile(r"[A-Za-z_][\w-]*")
TYPST_URL = re.compile(r"(?:https?|ftp|file|ssh|git)://[^\s)\]>\"']+", re.I)  # `//` inside a URL is not a comment
TYPST_OPERAND = re.compile(r"\[[^\[\]]*\]")
# Static strings print when they are a text function's positional argument or a title, subtitle or caption value;
# every other string (paths, fonts, colors, imports) is code.
TYPST_TEXT_FUNCTIONS = {"text", "strong", "emph", "heading", "box", "align", "block", "pad", "place", "rect"}
TYPST_TEXT_ARGUMENTS = {"title", "subtitle", "caption"}


def typst_markup(text):
    """Blank Typst comments, raw text, code, and labels; keep markup prose, `[...]` content blocks, and printed strings in place."""
    out = list(text)
    size = len(text)

    def mask(start, end):
        for k in range(start, min(end, size)):
            if out[k] != "\n":
                out[k] = " "

    def skip(i):  # the end of a comment or raw span at i, masked; i when neither starts there
        if text.startswith("//", i):
            end = text.find("\n", i)
            end = size if end < 0 else end
        elif text.startswith("/*", i):
            depth, end = 0, i
            while end < size:
                if text.startswith("/*", end):
                    depth, end = depth + 1, end + 2
                elif text.startswith("*/", end):
                    depth, end = depth - 1, end + 2
                    if not depth:
                        break
                else:
                    end += 1
        elif text.startswith("`", i):
            ticks = re.compile(r"`+").match(text, i).end() - i
            end = i + ticks if ticks == 2 else text.find("`" * ticks, i + ticks)
            end = size if end < 0 else end + (0 if ticks == 2 else ticks)
        else:
            return i
        end = min(end, size)
        mask(i, end)
        return end

    def string(i, printed):
        end = i + 1
        while end < size and text[end] != '"':
            end += 2 if text[end] == "\\" else 1
        if printed:
            mask(i, i + 1)
            mask(end, end + 1)
        else:
            mask(i, end + 1)
        return end + 1

    def trivia(i):  # past whitespace and comments
        while True:
            i = SPACE.match(text, i).end()
            if text.startswith("//", i):
                i = text.find("\n", i) % (size + 1)  # a comment on the last line ends at size
            elif text.startswith("/*", i):
                end = text.find("*/", i + 2)
                i = size if end < 0 else end + 2
            else:
                return i

    def operand(i, after_cmp):  # `[x]` on either side of == or != in a branch header is a compared value, not content
        block = TYPST_OPERAND.match(text, i)
        return after_cmp or bool(block and text.startswith(("==", "!="), trivia(block.end())))

    def code(i, stop, func=None, rendered=False, header=False):  # code up to a stop character; content blocks inside stay markup
        key, after_cmp = None, False  # after_cmp: the last token before i was a comparison operator
        while i < size and (text[i] not in stop or header and text[i] == "[" and operand(i, after_cmp)):
            start, c = i, text[i]
            if (after := skip(i)) != i:
                i = after
            elif c == '"':
                printed = rendered and (key is None and func in TYPST_TEXT_FUNCTIONS
                                        or func is not None and key in TYPST_TEXT_ARGUMENTS)
                i = string(i, printed)
            elif c == "[":
                i = group(i, "]") if header and operand(i, after_cmp) else content(i)
            elif c in "({":
                i = group(i, ")" if c == "(" else "}", None, rendered, header and c == "(")
            elif text.startswith(("==", "!="), i):
                mask(i, i + 2)
                i += 2
            elif name := TYPST_NAME.match(text, i):
                mask(i, name.end())
                i = name.end()
                after = SPACE.match(text, i).end()
                if text.startswith(":", after):
                    key = name[0]
                elif text.startswith("(", i):
                    i = group(i, ")", name[0], rendered, header)
            else:
                if c == ",":
                    key = None
                mask(i, i + 1)
                i += 1
            after_cmp = text.startswith(("==", "!="), start) or after_cmp and (
                c.isspace() or text.startswith(("//", "/*"), start))
        return i

    def group(i, close, func=None, rendered=False, header=False):
        mask(i, i + 1)
        i = code(i + 1, close, func, rendered, header)
        mask(i, i + 1)
        return i + 1

    def content(i):
        mask(i, i + 1)
        i = markup(i + 1, "]")
        mask(i, i + 1)
        return i + 1

    def hashed(i):
        mask(i, i + 1)
        word = re.match(r"[A-Za-z_][\w.-]*", text[i + 1:])
        name = word[0] if word else ""
        j = i + 1 + len(name)
        mask(i + 1, j)
        if name in TYPST_STATEMENT:  # the statement runs to the line end unless brackets stay open
            return code(j, "\n;", rendered=name == "show")
        if name in TYPST_BRANCH:
            j = code(j, "[{\n", header=True)
        while j < size:
            if text[j] == "(" or text[j] == "{":
                j = group(j, ")" if text[j] == "(" else "}", name or None, True)
            elif text[j] == "[":
                j = content(j)
            elif text[j] == "." and re.match(r"\.[A-Za-z_]", text[j:j + 2]):
                mask(j, j + 1)
                word = re.match(r"[A-Za-z_][\w-]*", text[j + 1:])
                mask(j + 1, j + 1 + word.end())
                j += 1 + word.end()
            elif name in TYPST_BRANCH and (match := re.compile(r"\s*else\b").match(text, j)):
                mask(j, match.end())
                j = code(match.end(), "[{\n", header=True)
            else:
                break
        return j

    def markup(i, close=None):
        while i < size and text[i] != close:
            c = text[i]
            if url := TYPST_URL.match(text, i):
                i = url.end()
            elif (after := skip(i)) != i:
                i = after
            elif c == "\\":
                i += 2
            elif c == "#" and i + 1 < size and (text[i + 1].isalpha() or text[i + 1] in "({"):
                i = hashed(i)
            elif c == "[" and close == "]":
                i = content(i)
            elif c == "<" and (label := TYPST_LABEL.match(text, i)):
                mask(i, label.end())
                i = label.end()
            else:
                i += 1
        return i

    markup(0)
    return "".join(out)


GROUP_TOKENS = {
    "{": re.compile(r"\\[^\n]|[{}]"),
    "[": re.compile(r"\\[^\n]|[\[\]]"),
}


def group(text, position, opening="{", closing="}"):
    """Return the content bounds and end of a balanced argument, or None."""
    position = SPACE.match(text, position).end()
    if position == len(text) or text[position] != opening:
        return None
    depth = 1
    for token in GROUP_TOKENS[opening].finditer(text, position + 1):
        if token[0] == opening:
            depth += 1
        elif token[0] == closing:
            depth -= 1
            if depth == 0:
                return position + 1, token.start(), token.end()
    return None


# Beamer overlay specifications such as <2->, <+-> or <handout:0> select slides; they print nothing.
OVERLAY = re.compile(r"[ \t]*<[\w.,:|+@*-]+>")


def options(text, position):
    while True:
        if overlay := OVERLAY.match(text, position):
            position = overlay.end()
        elif arg := group(text, position, "[", "]"):
            position = arg[2]
        else:
            return position


def commands(text, transform):
    """Replace commands while keeping the source line of every remaining token."""
    cursor = 0
    pieces = []
    while match := COMMAND.search(text, cursor):
        end, replacement = transform(match, text)
        pieces.extend((text[cursor:match.start()], replacement))
        cursor = end
    return "".join(pieces) + text[cursor:]


def prepare_tex(text):
    """Hide source-only content and harvest zero-argument macros."""
    text = hide(r"(?<!\\)%[^\n]*", text)
    # shortcut: recognize standalone resultvalue entries; other project setters need an explicit convention.
    text = hide(VALUE_SETTER, text)
    # shortcut: mask drawing and code environments as a unit; inspect their embedded labels in print.
    text = hide(r"\\begin\{(" + HIDDEN_ENV + r")\}.*?\\end\{\1\}", text, re.S)
    macros = {}

    def prepare(match, source):
        name, end = match[1], match.end()
        if definition := STORED_DEFINITION.match(source, match.start()):
            if body := group(source, definition.end()):
                end = body[2]
        elif DEFINITION.fullmatch(match[0]):
            arg = group(source, end)
            macro = source[arg[0]:arg[1]].strip() if arg and name != "def" else None
            cursor = end
            if macro:
                cursor = arg[2]
            elif direct := re.match(r"\s*(\\[A-Za-z@]+)", source[cursor:]):
                macro, cursor = direct[1], cursor + direct.end()
            argument_start = options(source, cursor)
            parameters = re.match(r"(?:\s*#\d)+", source[argument_start:]) if name == "def" else None
            if parameters:
                argument_start += parameters.end()
            if body := group(source, argument_start):
                if macro and not parameters and source[cursor:argument_start].strip() in {"", "[0]"}:
                    macros[macro] = " ".join(source[body[0]:body[1]].split())
                end = body[2]
        elif name in UNPRINTED:
            end = options(source, end)
            for _ in range(UNPRINTED[name]):
                if arg := group(source, end):
                    end = arg[2]
                end = options(source, end)
        else:
            return end, match[0]
        return end, blank(source[match.start():end])

    return commands(text, prepare), macros


def tex_visible(text, macros, math=False, prose_only=False, hide_literals=False):
    """Project common printed commands while retaining wrapped source lines."""
    text = hide(r"\\begin\{(" + EQUATION_ENV + r")\}.*?\\end\{\1\}", text, re.S)
    # shortcut: simple macros expand up to three passes; parameterized or longer chains need a rendered read.
    for _ in range(3 if macros else 0):
        expanded = COMMAND.sub(lambda m: macros.get(m[0], m[0]), text)
        if expanded == text:
            break
        text = expanded
    if hide_literals:
        text = hide(r"``.*?''|\\begin\{(quote|quotation)\}.*?\\end\{\1\}", text, re.S)
    if not math:
        text = hide(INLINE_MATH, text)
    if prose_only:
        text = hide(r"\\begin\{(" + TABULAR + r")\}.*?\\end\{\1\}", text, re.S)

    def project(match, source):
        name, end = match[1], match.end()
        start = match.start()
        if name is None:
            return end, match[0][1:] if match[0] in {r"\#", r"\_", r"\%", r"\&", r"\$"} else " "
        arguments = end
        end = options(source, end)
        if hide_literals and name in {"enquote", "texttt"}:
            if arg := group(source, end):
                end = arg[2]
        elif hide_literals and name == "verb":
            if literal := re.match(r"(\S)[^\n]*?\1", source[arguments:]):
                end = arguments + literal.end()
        elif hide_literals and name in {"le", "leq", "ge", "geq"}:
            return end, "≤" if name.startswith("le") else "≥"
        elif "cite" in name.lower():
            note = group(source, arguments, "[", "]")
            last = note
            while last and (following := group(source, last[2], "[", "]")):
                last = following
            if arg := group(source, end):
                end = arg[2]
            if last and not prose_only:
                return end, blank(source[start:last[0]]) + source[last[0]:last[1]] + blank(source[last[1]:end])
        elif name in {"input", "include", "begin", "end", "href", "captionof", "column"}:
            if arg := group(source, end):
                end = arg[2]
            if name in {"captionof", "begin"}:
                end = options(source, end)
            # Beamer columns and minipages take a printed-nowhere width.
            if (name == "begin" and arg and source[arg[0]:arg[1]] in {"column", "minipage"}
                    and (width := group(source, end))):
                end = width[2]
        elif QUANTITY.fullmatch(match[0]):
            values = {"si": 0, "unit": 0, "numrange": 2, "qtyrange": 2}.get(name, 1)
            units = int(name in {"si", "unit", "qty", "SI", "qtyrange"})
            parts = [blank(source[start:end])]
            for index in range(values + units):
                if arg := group(source, end):
                    parts.append(source[end:arg[2]] if math and index < values else blank(source[end:arg[2]]))
                    end = arg[2]
            return end, " ".join(parts)
        elif name in {"ce", "ch"} and not math:
            if arg := group(source, end):
                end = arg[2]
        elif name in {"times", "cdot"}:
            return end, ("×" if name == "times" else "·")
        return end, blank(source[start:end])

    return commands(text, project).replace("{", " ").replace("}", " ").replace("$", " ").replace("~", " ")


def tex_sources(paths):
    """Discover explicit files and literal includes once, in manuscript order."""
    sources = {}

    def visit(path, base):
        path = path.resolve()
        if path in sources:
            return
        try:
            text, macros = prepare_tex(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError) as error:
            sources[path] = None, {}, {}, str(error)
            return
        links = {}
        sources[path] = text, macros, links, None
        for match in INCLUDE.finditer(text):
            target = Path(match[1].strip())
            if not target.suffix:
                target = target.with_suffix(".tex")
            included = path.parent / target
            if not included.is_file():
                included = base / target
            links[match.start()] = included.resolve()
            visit(included, base)

    for path in paths:
        visit(path, path.resolve().parent)
    return sources


SECTION = re.compile(r"\\(?:" + HEADING + r")\*?(?![A-Za-z])")
BOUNDARY = re.compile(
    INCLUDE.pattern + r"|\\(?:" + HEADING + r"|captionof|caption|tablefootnote|par)\*?(?![A-Za-z])"
    r"|\\(?:begin\{)?(?P<back>" + BACK_MATTER_NAMES + r")(?![A-Za-z])\*?\}?"
    r"|\\(?P<edge>begin|end)\{(?P<env>" + TABULAR + "|" + EQUATION_ENV
    + r"|document|abstract|tablenotes|(?:table|figure)\*?|threeparttable)\}|\n[ \t]*\n"
)
ROW_COMMAND = r"\\(?:toprule|midrule|bottomrule|hline|cmidrule|cline|addlinespace|endhead|endfirsthead|endfoot|endlastfoot)\b"


def table_cells(text, start, end):
    # shortcut: split only at top-level TeX row and column separators; inspect custom table macros in print.
    depth = 0
    for token in re.compile(INLINE_MATH + r"|\\\\(?:\s*\[[^\]]*\])?|\\[^\n]|[{}&]").finditer(text, start, end):
        if token[0] == "{":
            depth += 1
        elif token[0] == "}":
            depth -= 1
        elif depth == 0 and (token[0] == "&" or token[0].startswith(r"\\")):
            yield start, token.start()
            start = token.end()
    yield start, end


def tex_events(text, links):
    """Yield source spans for prose, structural boundaries, captions, cells and notes."""
    position = 0
    end_document = re.search(r"\\end\{document\}", text)
    if begin := re.search(r"\\begin\{document\}", text):
        position = begin.end()
    limit = end_document.start() if end_document else len(text)
    while match := BOUNDARY.search(text, position, limit):
        yield "paragraph", position, match.start(), None
        position = match.end()
        command = match[0]
        if match.start() in links:
            yield "include", match.start(), position, links[match.start()]
        elif match["back"]:
            yield "back matter", match.start("back"), match.end("back"), None
        elif SECTION.fullmatch(command):
            if arg := group(text, options(text, position)):
                position = arg[2]
                yield "section", arg[0], arg[1], None
        elif command.startswith((r"\caption", r"\tablefootnote")):
            if command.startswith(r"\captionof") and (arg := group(text, position)):
                position = arg[2]
            if arg := group(text, options(text, position)):
                position = arg[2]
                yield ("note" if command.startswith(r"\tablefootnote") else "caption"), arg[0], arg[1], None
        elif match["edge"] == "begin" and match["env"] != "abstract":
            env = match["env"]
            if re.fullmatch(TABULAR + "|tablenotes|" + EQUATION_ENV, env):
                close = text.find(r"\end{" + env + "}", position, limit)
                if close < 0:
                    continue
                position = options(text, position)
                if re.fullmatch(TABULAR, env):
                    for _ in range(2 if env in {"tabular*", "tabularx", "tabulary"} else 1):
                        if arg := group(text, position):
                            position = options(text, arg[2])
                    for start, end in table_cells(text, position, close):
                        cell = re.sub(ROW_COMMAND + r"\s*(?:\[[^]]*\]|\{[^}]*\})?", lambda m: blank(m[0]), text[start:end])
                        yield "cell", start, end, cell
                elif env == "tablenotes":
                    notes = list(re.finditer(r"\\item\b", text[position:close]))
                    starts = [position] + [options(text, position + note.end()) for note in notes]
                    ends = [position + note.start() for note in notes] + [close]
                    for start, end in zip(starts, ends):
                        yield "note", start, end, None
                position = close + len(env) + len(r"\end{}")
        elif match["env"] == "abstract":
            yield match["edge"] + " abstract", match.start(), position, None
    yield "paragraph", position, limit, None


CODE_COMMANDS = {"texttt", "code", "path", "nolinkurl", "lstinline", "mintinline", "verb"}


MARKDOWN_CODE = re.compile(
    r"(?P<block>^ {0,3}(?P<fence>`{3,}|~{3,})[^`\n]*\n.*?(?:^ {0,3}(?P=fence)[`~]*[ \t]*$|\Z))"
    r"|(?<!`)(?P<ticks>`+)(?!`)(?:(?!\n[ \t]*\n).)*?(?<!`)(?P=ticks)(?!`)|<(?P<tag>code|kbd)>.*?</(?P=tag)>", re.S | re.M)


def without_code(text, suffix):
    """Blank inline code, whose names are documented commands rather than prose labels."""
    if suffix == ".txt":  # plain text has no inline code syntax
        return text
    if suffix != ".tex":
        # Fenced blocks stay intact: their reader tracks the fence lines.
        return MARKDOWN_CODE.sub(lambda match: match[0] if match["block"] else blank(match[0]), text)

    def transform(match, source):
        name, start, end = match[1], match.start(), match.end()
        if name in CODE_COMMANDS:
            argument = options(source, end)
            if name == "mintinline" and (language := group(source, argument)):
                argument = language[2]
            if arg := group(source, argument):
                return arg[2], blank(source[start:arg[2]])
            if name in {"verb", "lstinline", "mintinline"} and (
                    literal := re.compile(r"([^\sA-Za-z])[^\n]*?\1").match(source, argument)):
                return literal.end(), blank(source[start:literal.end()])
        return end, match[0]

    return commands(text, transform)
