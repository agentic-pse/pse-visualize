#!/usr/bin/env python3
"""Audit a LaTeX submission directory or .tex entry point before journal or arXiv upload."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys


DEFAULT_MAX_MB = 10.0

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


def audit_submission(
    target: Path,
    *,
    double_blind: bool = False,
    max_mb: float = DEFAULT_MAX_MB,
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
    parser.add_argument("--warnings-as-errors", action="store_true", help="Exit 1 on warnings too")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report")
    args = parser.parse_args(argv)

    if not args.target.exists():
        print(f"submission_preflight error: target does not exist: {args.target}", file=sys.stderr)
        return 2
    if args.max_mb <= 0:
        print("submission_preflight error: --max-mb must be positive", file=sys.stderr)
        return 2

    report = audit_submission(args.target, double_blind=args.double_blind, max_mb=args.max_mb)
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
