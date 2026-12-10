#!/usr/bin/env python3
"""Build and check a Typst + Touying deck or plain Typst poster (standard library; PyMuPDF optional).

Reuses Typst and Latin Modern `kpsewhich` discovery from the canonical
`process-symbols/scripts/build.py` (in `vendor/process-symbols/` or the plugin layout),
emits PDF + `--deps` + compile log + `<pse-slide-meta>` telemetry (`typst eval`),
checks embedded fonts (`pdffonts`, zero Type 3) and missing glyphs, lints raw Unicode
sub/superscripts in local sources, and classifies compiler warnings.

Compiler warning normalization and taxonomy adapted from SeaSlides
(https://github.com/touying-typ/seaslides), MIT License:
Copyright (c) 2026 OrangeX4 <orangex4@qq.com>
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any
import unicodedata


DECK_FONTS = (
    "lmroman10-regular.otf",
    "lmsans10-regular.otf",
    "lmmono10-regular.otf",
    "latinmodern-math.otf",
)
VALID_SLIDE_KINDS = frozenset({"title", "section", "content", "results"})

# --- Compiler warning normalization & taxonomy (adapted from SeaSlides, MIT) ---
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_FAKE_FONT_PREFIX = re.compile(r"^(?:warning:\s*)?unknown font family:\s*", re.IGNORECASE)
_WARNING_PREFIX = re.compile(r"^warning:\s*", re.IGNORECASE)
_LOCATION_END = re.compile(r"\.typ:\d+:\d+")

WARNING_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "CONTENT_OVERFLOW",
        "blocker",
        re.compile(
            r"content (?:did not|does not) fit|content overflow|"
            r"detecting slide content overflow|slide (?:body |header )?overflow|"
            r"section divider overflow|poster slot overflow",
            re.IGNORECASE,
        ),
    ),
    (
        "LAYOUT_NONCONVERGENCE",
        "blocker",
        re.compile(
            r"layout (?:did not|does not) converge|layout non.?convergence|"
            r"document did not converge|page(?:\s+number)?\s*(?:[:#]\s*)?\d+\s+"
            r"did not stabiliz(?:e|ed|ing)",
            re.IGNORECASE,
        ),
    ),
    (
        "MISSING_RESOURCE",
        "blocker",
        re.compile(
            r"(?:file|resource|image) (?:is )?not found|"
            r"missing (?:file|resource|image)|"
            r"(?:could not|failed to) load (?:an? )?(?:image|resource)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "FONT_FALLBACK",
        "review",
        re.compile(
            r"unknown font family|font family .* not found|fallback font|"
            r"font .* does not contain|failed to load font|could not find font",
            re.IGNORECASE,
        ),
    ),
)


@dataclass(frozen=True)
class CompilerWarning:
    code: str
    severity: str
    message: str
    location: str | None = None
    detail: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


def normalize_warning_message(raw: str) -> str:
    """Strip uniwarn backspace control chars and fake font-family transport prefix."""
    text = str(raw or "")
    has_backspace = "\b" in text
    cleaned = _CONTROL_CHARS.sub("", text.replace("\b", ""))
    cleaned = " ".join(cleaned.split())
    marker = cleaned.lower().find("[touying]")
    if marker >= 0:
        return cleaned[marker:]
    if has_backspace and _FAKE_FONT_PREFIX.match(cleaned):
        return _FAKE_FONT_PREFIX.sub("", cleaned, count=1).strip()
    return _WARNING_PREFIX.sub("", cleaned, count=1).strip()


def extract_location(detail: str) -> str | None:
    """Extract `.typ:line:col` or `@preview/...:line:col` from Typst trace lines."""
    for raw_line in detail.splitlines():
        match = _LOCATION_END.search(raw_line)
        if not match:
            continue
        candidate = raw_line[: match.end()]
        candidate = re.sub(r"^[\s\u2500-\u257f]+", "", candidate)
        candidate = re.sub(r"^(?:--?>|at)\s+", "", candidate, flags=re.IGNORECASE)
        preview = candidate.find("@preview/")
        if preview >= 0:
            return candidate[preview:]
        drive = re.search(r"[A-Za-z]:[\\/]", candidate)
        if drive:
            return candidate[drive.start() :]
        if candidate.startswith("/"):
            return candidate
        if not re.match(r"^(?:warning|error|help|hint|note)\s*:", candidate, re.I):
            return candidate
        fallback = re.search(r"([^\s:]+\.typ:\d+:\d+)$", candidate)
        if fallback:
            return fallback.group(1)
    return None


def classify_warning(raw_message: str, detail: str | None = None) -> CompilerWarning:
    """Classify one normalized Typst compiler warning while preserving unknowns."""
    normalized = normalize_warning_message(raw_message)
    raw_detail = detail if detail is not None else raw_message
    location = extract_location(raw_detail)
    for code, severity, pattern in WARNING_RULES:
        if pattern.search(normalized):
            return CompilerWarning(
                code=code,
                severity=severity,
                message=normalized,
                location=location,
                detail=raw_detail.strip() or None,
            )
    return CompilerWarning(
        code="UNKNOWN_WARNING",
        severity="review",
        message=normalized,
        location=location,
        detail=raw_detail.strip() or None,
    )


def parse_compiler_errors(stderr_text: str) -> list[CompilerWarning]:
    """Parse multi-line `error:` diagnostic blocks emitted by Typst CLI."""
    blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in stderr_text.splitlines():
        if re.match(r"^error:\s*", line, re.IGNORECASE):
            if current is not None:
                blocks.append(current)
            current = [line]
        elif re.match(r"^warning:\s*", line, re.IGNORECASE):
            if current is not None:
                blocks.append(current)
            current = None
        elif current is not None:
            if line.strip() == "":
                blocks.append(current)
                current = None
            else:
                current.append(line)
    if current is not None:
        blocks.append(current)
    parsed: list[CompilerWarning] = []
    for block in blocks:
        stripped = re.sub(r"^error:\s*", "", block[0], count=1, flags=re.IGNORECASE).strip()
        classified = classify_warning(stripped, "\n".join(block))
        code = classified.code if classified.code != "UNKNOWN_WARNING" else "COMPILE_ERROR"
        parsed.append(
            CompilerWarning(
                code=code,
                severity="blocker",
                message=classified.message,
                location=classified.location,
                detail=classified.detail,
            )
        )
    return parsed


def parse_compiler_warnings(stderr_text: str) -> list[CompilerWarning]:
    """Parse multi-line `warning:` diagnostic blocks emitted by Typst CLI."""
    blocks: list[list[str]] = []
    current: list[str] | None = None
    for line in stderr_text.splitlines():
        if re.match(r"^warning:\s*", line, re.IGNORECASE):
            if current is not None:
                blocks.append(current)
            current = [line]
        elif re.match(r"^error:\s*", line, re.IGNORECASE):
            if current is not None:
                blocks.append(current)
            current = None
        elif current is not None:
            if line.strip() == "":
                blocks.append(current)
                current = None
            else:
                current.append(line)
    if current is not None:
        blocks.append(current)
    return [classify_warning(block[0], "\n".join(block)) for block in blocks]


# --- Process-symbols builder reuse ---


def locate_process_symbols_builder(source: Path, project_root: Path) -> Path | None:
    """Locate canonical `process-symbols/scripts/build.py` across copy and plugin layouts."""
    script_dir = Path(__file__).resolve().parent
    candidates = (
        project_root / "vendor/process-symbols/scripts/build.py",
        project_root / "assets/visualize/process-symbols/scripts/build.py",
        project_root / "process-symbols/scripts/build.py",
        script_dir / "../../process-symbols/scripts/build.py",
        source.resolve().parent / "../../process-symbols/scripts/build.py",
    )
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved.is_file():
            return resolved
    return None


def load_process_symbols_builder(source: Path, project_root: Path):
    path = locate_process_symbols_builder(source, project_root)
    if path is None:
        raise RuntimeError(
            "Cannot locate canonical process-symbols/scripts/build.py under "
            f"{project_root} (expected vendor/process-symbols/scripts/build.py or plugin layout)."
        )
    spec = importlib.util.spec_from_file_location("pse_process_symbols_build", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load process-symbols builder at {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def detect_project_root(source: Path) -> Path:
    """Walk upward from source to find a root holding `vendor/process-symbols` or `process-symbols`."""
    start = source.resolve().parent
    for directory in (start, *start.parents):
        if (directory / "vendor/process-symbols/lib.typ").is_file():
            return directory
        if (directory / "assets/visualize/process-symbols/lib.typ").is_file():
            return directory
        if (directory / "process-symbols/lib.typ").is_file():
            return directory
    return Path.cwd().resolve()


def resolve_typst(ps_build, explicit_typst: str | None) -> tuple[str, str]:
    if explicit_typst:
        version = ps_build.typst_version(explicit_typst)
        if not ps_build.compatible(version):
            raise RuntimeError(
                f"Typst executable {explicit_typst!r} is missing or older than "
                f"{ps_build.MINIMUM_VERSION[0]}.{ps_build.MINIMUM_VERSION[1]} (reported: {version!r})."
            )
        return explicit_typst, version
    pinned_only = os.environ.get("PSE_USE_PINNED_TYPST") == "1"
    found = ps_build.find_typst(pinned_only=pinned_only)
    if found is None:
        raise RuntimeError(ps_build.install_hint())
    return found


def resolve_fonts(ps_build, extra_font_paths: list[str]) -> list[str]:
    discovered: list[str] = []
    try:
        discovered = ps_build.font_directories(DECK_FONTS)
    except TypeError:
        discovered = ps_build.font_directories()
    combined = list(dict.fromkeys([*extra_font_paths, *discovered]))
    if not combined:
        raise RuntimeError(
            "Latin Modern fonts (Roman, Sans, Mono, Math) were not found via kpsewhich; "
            "pass --font-path DIR with their OTF directory."
        )
    return combined


# --- PDF & Telemetry verification ---


def pdf_page_count(pdf_path: Path) -> int | None:
    pdfinfo = shutil.which("pdfinfo")
    if pdfinfo:
        proc = subprocess.run([pdfinfo, str(pdf_path)], capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            match = re.search(r"^Pages:\s*(\d+)\s*$", proc.stdout, re.MULTILINE)
            if match:
                return int(match.group(1))
    # Minimal fallback when pdfinfo is absent: count uncompressed PDF page objects.
    raw = pdf_path.read_bytes()
    matches = re.findall(rb"/Type\s*/Page\b(?!s)", raw)
    return len(matches) if matches else None


def check_pdffonts(pdf_path: Path) -> tuple[list[str], list[str]]:
    """Verify embedded fonts and zero Type 3 fonts via `pdffonts`."""
    pdffonts = shutil.which("pdffonts")
    if not pdffonts:
        return [f"{pdf_path}: required tool 'pdffonts' is unavailable"], []
    proc = subprocess.run([pdffonts, str(pdf_path)], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        return [f"{pdf_path}: pdffonts failed ({detail})"], []
    rows = [line for line in proc.stdout.splitlines()[2:] if line.strip()]
    errors: list[str] = []
    if not rows:
        errors.append(f"{pdf_path}: pdffonts listed no fonts")
    for row in rows:
        parts = row.split()
        if "Type 3" in row:
            errors.append(f"{pdf_path}: Type 3 font detected: {row}")
        if len(parts) < 6 or parts[-5] != "yes":
            errors.append(f"{pdf_path}: font is not embedded: {row}")
    return errors, rows


# Latin Modern Sans lacks U+2070-U+208B script digits/signs; Latin-1 ¹²³ render but mismatch #super[] metrics.
RAW_SCRIPT_CHARS = re.compile("[⁰¹²³⁴-⁻₀-₋]")
LM_SANS_MISSING_SCRIPTS = frozenset("⁰⁴⁵⁶⁷⁸⁹⁺⁻₀₁₂₃₄₅₆₇₈₉₊₋")


def find_missing_glyphs(
    pdf_path: Path,
) -> tuple[list[dict[str, Any]], str | None, str | None, dict[str, set[str]] | None, dict[str, int] | None]:
    """Find .notdef / NUL / U+FFFD glyphs in compiled PDF text.

    Returns (findings, tool error, glyph check mode, script fonts, extracted script counts). PyMuPDF sees
    glyph id 0 (.notdef) directly and maps each rendered raw sub/superscript to its font names; script fonts
    is None when that cannot be known (any .notdef hides its character, and the `pdftotext` fallback drops
    .notdef glyphs while still extracting characters rendered cleanly in another font).
    """
    try:
        import pymupdf
    except ImportError:
        pymupdf = None
    script_fonts: dict[str, set[str]] | None = None
    extracted_counts: dict[str, int] | None = None
    if pymupdf is not None:
        mode = "pymupdf"
        script_fonts = {}
        pages_text = []
        with pymupdf.open(str(pdf_path)) as doc:
            for page in doc:
                chars = []
                for trace in page.get_texttrace():
                    for c in trace.get("chars") or ():
                        missing = c[1] == 0 or c[0] in (0, 0xFFFD)
                        chars.append("\ufffd" if missing else chr(c[0]))
                        if not missing and RAW_SCRIPT_CHARS.fullmatch(chr(c[0])):
                            script_fonts.setdefault(chr(c[0]), set()).add(str(trace.get("font", "")))
                pages_text.append("".join(chars))
        if any("\ufffd" in text for text in pages_text):
            script_fonts = None
    else:
        mode = "pdftotext-fallback"
        pdftotext = shutil.which("pdftotext")
        if not pdftotext:
            return [], "missing-glyph check needs PyMuPDF or 'pdftotext'; neither is available", None, None, None
        proc = subprocess.run(
            [pdftotext, "-enc", "UTF-8", str(pdf_path), "-"],
            capture_output=True, text=True, errors="replace", check=False,
        )
        if proc.returncode != 0:
            return [], f"pdftotext failed ({(proc.stderr or proc.stdout).strip()})", mode, None, None
        pages_text = proc.stdout.split("\f")
        extracted_counts = {}
        for text in pages_text:
            for match in RAW_SCRIPT_CHARS.finditer(text):
                ch = match.group(0)
                extracted_counts[ch] = extracted_counts.get(ch, 0) + 1
    findings: list[dict[str, Any]] = []
    for page_no, text in enumerate(pages_text, start=1):
        for match in re.finditer("[\x00\ufffd]", text):
            context = text[max(0, match.start() - 24) : match.end() + 24].replace("\x00", "\ufffd")
            findings.append({"page": page_no, "context": " ".join(context.split())})
    return findings, None, mode, script_fonts, extracted_counts


def _code_outside_comments(text: str) -> str:
    """Blank Typst `//` and nested `/* */` comments, keeping strings, raw blocks, URLs, columns and newlines."""
    out: list[str] = []
    i, n = 0, len(text)
    in_string = False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
            out.append(ch)
        elif ch == "`":
            # Raw text is displayed verbatim: `//` and `/*` inside it are content, not comments.
            ticks = len(text) - i - len(text[i:].lstrip("`"))
            if ticks == 2:
                end = i + 2
            else:
                fence = "`" * ticks if ticks >= 3 else "`"
                end = text.find(fence, i + ticks)
                end = n if end < 0 else end + len(fence)
            out.append(text[i:end])
            i = end
            continue
        elif (link := re.match(r"https?://[^\s\]]*", text[i:])) is not None:
            out.append(link.group(0))
            i += link.end()
            continue
        elif text.startswith("//", i):
            end = text.find("\n", i)
            end = n if end < 0 else end
            out.append(" " * (end - i))
            i = end
            continue
        elif text.startswith("/*", i):
            depth, end = 0, i
            while end < n:
                if text.startswith("/*", end):
                    depth, end = depth + 1, end + 2
                elif text.startswith("*/", end):
                    depth, end = depth - 1, end + 2
                    if depth == 0:
                        break
                else:
                    end += 1
            out.append("".join(c if c == "\n" else " " for c in text[i:end]))
            i = end
            continue
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def local_typst_sources(deps_path: Path, source: Path, project_root: Path) -> list[Path]:
    """Entry `.typ` plus local `.typ` inputs from Typst `--deps`, excluding packages and vendored libraries."""
    sources = [source]
    try:
        inputs = json.loads(deps_path.read_text(encoding="utf-8")).get("inputs", [])
    except (OSError, ValueError, AttributeError):
        return sources
    for item in inputs:
        path = Path(item)
        path = (path if path.is_absolute() else Path.cwd() / path).resolve()
        if path.suffix != ".typ" or path in sources or not path.is_relative_to(project_root):
            continue
        if {"vendor", "process-symbols"} & set(path.relative_to(project_root).parts):
            continue
        sources.append(path)
    return sources


def find_raw_unicode_scripts(paths: list[Path]) -> list[dict[str, Any]]:
    """Report raw Unicode sub/superscripts in authored Typst source with file:line:column and a fix."""
    findings: list[dict[str, Any]] = []
    for path in paths:
        try:
            code = _code_outside_comments(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
        for line_no, line in enumerate(code.splitlines(), start=1):
            for match in RAW_SCRIPT_CHARS.finditer(line):
                char = match.group(0)
                func = "sub" if "SUBSCRIPT" in unicodedata.name(char) else "super"
                findings.append(
                    {
                        "file": str(path),
                        "line": line_no,
                        "column": match.start() + 1,
                        "char": char,
                        "suggestion": f"#{func}[{unicodedata.normalize('NFKC', char)}]",
                    }
                )
    return findings


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_telemetry(
    meta: Any,
    expected_pages: int | None,
) -> tuple[list[str], list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate `<pse-slide-meta>` structure, types, page mapping, and budget verdict.

    Returns (errors, over_budget_findings, results_without_visual_findings).
    """
    errors: list[str] = []
    over_budget: list[dict[str, Any]] = []
    results_no_visual: list[dict[str, Any]] = []

    if not isinstance(meta, list) or not meta:
        return ["telemetry must be a non-empty JSON array of slide records"], over_budget, results_no_visual

    seen_slides: list[int] = []
    for index, entry in enumerate(meta, start=1):
        prefix = f"telemetry[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix}: expected object, got {type(entry).__name__}")
            continue
        slide = entry.get("slide")
        kind = entry.get("kind")
        title = entry.get("title")
        section = entry.get("section")
        words = entry.get("words")
        has_visual = entry.get("has_visual")
        word_budget = entry.get("word_budget")
        within_budget = entry.get("within_budget")

        if not _is_strict_int(slide) or slide < 1:
            errors.append(f"{prefix}: 'slide' must be a positive integer, got {slide!r}")
        else:
            seen_slides.append(slide)
        if not isinstance(kind, str) or kind not in VALID_SLIDE_KINDS:
            errors.append(f"{prefix}: 'kind' must be one of {sorted(VALID_SLIDE_KINDS)}, got {kind!r}")
        if not isinstance(title, str):
            errors.append(f"{prefix}: 'title' must be a string, got {type(title).__name__}")
        if not isinstance(section, str):
            errors.append(f"{prefix}: 'section' must be a string, got {type(section).__name__}")
        if not _is_strict_int(words) or words < 0:
            errors.append(f"{prefix}: 'words' must be a non-negative integer, got {words!r}")
        if not isinstance(has_visual, bool):
            errors.append(f"{prefix}: 'has_visual' must be a boolean, got {has_visual!r}")
        if not _is_strict_int(word_budget) or word_budget <= 0:
            errors.append(f"{prefix}: 'word_budget' must be a positive integer, got {word_budget!r}")
        if not isinstance(within_budget, bool):
            errors.append(f"{prefix}: 'within_budget' must be a boolean, got {within_budget!r}")

        if _is_strict_int(words) and _is_strict_int(word_budget) and isinstance(within_budget, bool):
            expected_within = words <= word_budget
            if within_budget != expected_within:
                errors.append(
                    f"{prefix} (slide {slide}): inconsistent within_budget={within_budget} "
                    f"for words={words} vs word_budget={word_budget}"
                )
            if not expected_within:
                over_budget.append(
                    {"slide": slide, "title": title, "words": words, "word_budget": word_budget}
                )
        if kind == "results" and has_visual is False:
            results_no_visual.append({"slide": slide, "title": title})

    if seen_slides:
        expected_sequence = list(range(1, len(meta) + 1))
        if seen_slides != expected_sequence:
            errors.append(
                f"slide page mapping mismatch: expected {expected_sequence}, got {seen_slides}"
            )
    if expected_pages is not None and len(meta) != expected_pages:
        errors.append(
            f"telemetry count ({len(meta)}) does not match PDF page count ({expected_pages})"
        )

    return errors, over_budget, results_no_visual


# --- Main build entry point ---


def common_typst_flags(root: Path, fonts: list[str], inputs: list[str]) -> list[str]:
    flags = [
        "--root",
        str(root),
        "--ignore-system-fonts",
        "--ignore-embedded-fonts",
    ]
    for directory in fonts:
        flags += ["--font-path", directory]
    for pair in inputs:
        flags += ["--input", pair]
    return flags


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compile and check a Typst + Touying deck or plain Typst poster.",
        epilog=(
            "Manual telemetry alternative: typst query --field value <source.typ> '<pse-slide-meta>'. "
            "Then run latex_visual_qa.py on the PDF with --profile touying (deck) or --profile standalone (poster)."
        ),
    )
    parser.add_argument("source", type=Path, help=".typ deck or poster source file")
    parser.add_argument(
        "out_dir_positional",
        nargs="?",
        type=Path,
        help="optional output directory (same as --out-dir)",
    )
    parser.add_argument(
        "-o",
        "--out-dir",
        type=Path,
        default=None,
        help="output directory for PDF, deps, logs, telemetry, and diagnostics",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="explicit Typst project root (defaults to directory containing process-symbols)",
    )
    parser.add_argument(
        "--typst",
        type=str,
        default=None,
        help="explicit Typst executable path",
    )
    parser.add_argument(
        "--font-path",
        action="append",
        default=[],
        metavar="DIR",
        help="additional font directory containing Latin Modern OTF fonts (repeatable)",
    )
    parser.add_argument(
        "--input",
        dest="inputs",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Typst sys.inputs pair passed to both compile and eval (repeatable)",
    )
    parser.add_argument(
        "--poster",
        action="store_true",
        help="plain Typst poster mode (skip <pse-slide-meta> slide telemetry checks)",
    )
    args = parser.parse_args(argv)
    if args.out_dir is not None and args.out_dir_positional is not None:
        parser.error("specify the output directory either positionally or with --out-dir, not both")
    args.resolved_out_dir = args.out_dir or args.out_dir_positional or (args.source.parent / "build")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    source = args.source.resolve()
    if source.suffix != ".typ" or not source.is_file():
        print(f"ERROR: not a .typ file: {args.source}", file=sys.stderr)
        return 1

    project_root = args.root.resolve() if args.root else detect_project_root(source)
    out_dir = args.resolved_out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        ps_build = load_process_symbols_builder(source, project_root)
        typst_bin, version = resolve_typst(ps_build, args.typst)
        fonts = resolve_fonts(ps_build, args.font_path)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    stem = source.stem
    pdf_path = out_dir / f"{stem}.pdf"
    deps_path = out_dir / f"{stem}.deps.json"
    log_path = out_dir / f"{stem}.compile.log"
    telemetry_path = out_dir / f"{stem}.telemetry.json"
    diagnostics_path = out_dir / f"{stem}.diagnostics.json"

    common = common_typst_flags(project_root, fonts, args.inputs)

    compile_cmd = [
        typst_bin,
        "compile",
        *common,
        "--format",
        "pdf",
        "--deps",
        str(deps_path),
        "--deps-format",
        "json",
        "--",
        str(source),
        str(pdf_path),
    ]
    compile_proc = subprocess.run(compile_cmd, capture_output=True, text=True, errors="replace", check=False)
    log_text = (compile_proc.stdout or "") + (compile_proc.stderr or "")
    log_path.write_text(log_text, encoding="utf-8")

    warnings = parse_compiler_warnings(compile_proc.stderr or "")
    compile_errors = parse_compiler_errors(compile_proc.stderr or "")
    if compile_proc.returncode != 0:
        failed_report = {
            "status": "error",
            "compile_returncode": compile_proc.returncode,
            "source": str(source),
            "root": str(project_root),
            "typst": {"executable": typst_bin, "version": version},
            "pdf": None,
            "pages": None,
            "deps": str(deps_path) if deps_path.is_file() else None,
            "log": str(log_path),
            "telemetry": None,
            "fonts": {"count": 0, "errors": []},
            "warnings": [w.to_dict() for w in warnings],
            "compile_errors": [e.to_dict() for e in compile_errors],
            "findings": {
                "over_budget": [],
                "results_without_visual": [],
            },
            "telemetry_errors": [],
        }
        diagnostics_path.write_text(json.dumps(failed_report, indent=2) + "\n", encoding="utf-8")
        for err in compile_errors:
            loc = f" ({err.location})" if err.location else ""
            print(f"FAIL [{err.code}]{loc}: {err.message}", file=sys.stderr)
        print(f"FAIL: Typst compilation failed ({source}):\n{compile_proc.stderr}", file=sys.stderr)
        return compile_proc.returncode

    pages = pdf_page_count(pdf_path)
    font_errors, font_rows = check_pdffonts(pdf_path)
    missing_glyphs, glyph_tool_error, glyph_mode, script_fonts, extracted_counts = find_missing_glyphs(pdf_path)
    raw_scripts: list[dict[str, Any]] = []
    if any("LMSans" in row for row in font_rows):
        raw_scripts = find_raw_unicode_scripts(local_typst_sources(deps_path, source, project_root))
        if script_fonts is not None:
            # The PDF shows which font renders each script: drop source hits only ever set cleanly in other fonts.
            raw_scripts = [
                f for f in raw_scripts
                if f["char"] not in script_fonts or any("LMSans" in name for name in script_fonts[f["char"]])
            ]
        if glyph_mode == "pdftotext-fallback":
            # pdftotext drops .notdef glyphs but keeps characters rendered cleanly in another font (e.g. DejaVu Sans).
            counts = extracted_counts or {}
            source_counts: dict[str, int] = {}
            for f in raw_scripts:
                source_counts[f["char"]] = source_counts.get(f["char"], 0) + 1
            for f in raw_scripts:
                ch = f["char"]
                if ch in LM_SANS_MISSING_SCRIPTS and counts.get(ch, 0) < source_counts[ch]:
                    missing_glyphs.append(
                        {"source": f"{f['file']}:{f['line']}:{f['column']}", "context": f"raw {ch!r}"}
                    )
            raw_scripts = [
                f for f in raw_scripts
                if not (f["char"] in LM_SANS_MISSING_SCRIPTS and counts.get(f["char"], 0) >= source_counts[f["char"]])
            ]

    telemetry_data: list[dict[str, Any]] | None = None
    telemetry_errors: list[str] = []
    over_budget: list[dict[str, Any]] = []
    results_no_visual: list[dict[str, Any]] = []

    if not args.poster:
        eval_cmd = [
            typst_bin,
            "eval",
            "query(<pse-slide-meta>).map(it => it.value)",
            "--in",
            str(source),
            *common,
        ]
        eval_proc = subprocess.run(eval_cmd, capture_output=True, text=True, errors="replace", check=False)
        if eval_proc.returncode != 0:
            telemetry_errors.append(f"typst eval telemetry failed: {eval_proc.stderr.strip()}")
        else:
            try:
                parsed = json.loads(eval_proc.stdout)
            except json.JSONDecodeError as exc:
                telemetry_errors.append(f"invalid telemetry JSON from typst eval: {exc}")
            else:
                telemetry_path.write_text(json.dumps(parsed, indent=2) + "\n", encoding="utf-8")
                t_errs, over_budget, results_no_visual = validate_telemetry(parsed, pages)
                telemetry_errors.extend(t_errs)
                if isinstance(parsed, list):
                    telemetry_data = parsed

    blocker_warnings = [w for w in warnings if w.severity == "blocker"]
    unit = "page" if args.poster else "slide"
    failures = [*font_errors, *telemetry_errors]
    if glyph_tool_error:
        failures.append(glyph_tool_error)
    failures.extend(
        f"missing glyph (blank .notdef/NUL) "
        f"{'at ' + item['source'] if 'source' in item else f'on {unit} ' + str(item['page'])}: {item['context']!r}; "
        "use #sub[]/#super[] or a glyph the deck font contains"
        for item in missing_glyphs
    )
    failures.extend(f"compiler blocker [{w.code}]: {w.message}" for w in blocker_warnings)

    report = {
        "status": "error" if failures else "ok",
        "compile_returncode": 0,
        "source": str(source),
        "root": str(project_root),
        "typst": {"executable": typst_bin, "version": version},
        "pdf": str(pdf_path),
        "pages": pages,
        "deps": str(deps_path),
        "log": str(log_path),
        "telemetry": str(telemetry_path) if not args.poster and telemetry_path.is_file() else None,
        "fonts": {"count": len(font_rows), "errors": font_errors},
        "glyph_check_mode": glyph_mode,
        "warnings": [w.to_dict() for w in warnings],
        "compile_errors": [],
        "findings": {
            "over_budget": over_budget,
            "results_without_visual": results_no_visual,
            "missing_glyphs": missing_glyphs,
            "raw_unicode_scripts": raw_scripts,
        },
        "telemetry_errors": telemetry_errors,
    }
    diagnostics_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"Typst: {typst_bin} ({version})")
    print(f"PDF: {pdf_path} ({pages if pages is not None else '?'} pages)")
    print(f"Deps: {deps_path}")
    print(f"Fonts: {len(font_rows)} embedded subset(s), {len(font_errors)} error(s)")

    if telemetry_data is not None:
        print(f"Telemetry ({len(telemetry_data)} slides): {telemetry_path}")
        for entry in telemetry_data:
            if isinstance(entry, dict):
                status = "ok" if entry.get("within_budget") else "OVER-BUDGET"
                print(
                    f"  Slide {entry.get('slide')}: [{entry.get('kind')}] "
                    f"{entry.get('words')}/{entry.get('word_budget')} words ({status}) "
                    f"visual={entry.get('has_visual')} | {entry.get('title')}"
                )
    if over_budget:
        for item in over_budget:
            print(
                f"FINDING [over-budget]: Slide {item['slide']} ({item['words']}/{item['word_budget']} words): {item['title']}"
            )
    if results_no_visual:
        for item in results_no_visual:
            print(
                f"FINDING [results-without-visual]: Slide {item['slide']} declares kind=results with has_visual=false: {item['title']}"
            )
    for item in raw_scripts:
        print(
            f"FINDING [raw-unicode-script]: {item['file']}:{item['line']}:{item['column']}: raw {item['char']!r} "
            f"is missing from or mismatched in Latin Modern Sans; write {item['suggestion']} "
            "(in a string title, pass content such as [CO#sub[2]] instead)"
        )
    if warnings:
        print(f"Compiler warnings ({len(warnings)}):")
        for w in warnings:
            loc = f" ({w.location})" if w.location else ""
            print(f"  [{w.code}/{w.severity}]{loc}: {w.message}")

    if failures:
        for msg in failures:
            print(f"FAIL: {msg}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
