#!/usr/bin/env python3
"""Report local PSE Visualize tool readiness without installing tools or using paid APIs."""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from latex_visual_qa import backend_problems, format_backend_error  # noqa: E402
LATIN_MODERN_OTF = ("lmroman10-regular.otf", "latinmodern-math.otf")
CHEME_TEX_FILES = ("beamer.cls", "mhchem.sty")
TIKZ_TEX_FILES = ("tikz.sty", "pgfplots.sty")
TEX_ENGINES = ("lualatex", "pdflatex", "xelatex", "tectonic")
BIB_TOOLS = ("biber", "bibtex")
HOUSE_COMMANDS = ("kpsewhich", "lualatex", "latexmk", "biber", "dvilualatex", "dvisvgm")
HOUSE_TEX_FILES = ("beamer.cls", "tikz.sty", "pgfplots.sty", "siunitx.sty", "booktabs.sty", "mhchem.sty")


def load_typst_build():
    """The vendorable figure builder owns Typst discovery; flat installs without `flowsheet`/`touying` omit it."""
    path = PLUGIN_ROOT / "assets/visualize/process-symbols/scripts/build.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("pse_typst_build", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


typst_build = load_typst_build()


def tier_state(values: list[bool]) -> str:
    if all(values):
        return "ready"
    return "partial" if any(values) else "unavailable"


def python_module_available(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def kpsewhich_present(filename: str, kpsewhich_bin: str | None = None) -> bool:
    exe = kpsewhich_bin if kpsewhich_bin is not None else shutil.which("kpsewhich")
    if not exe:
        return False
    try:
        result = subprocess.run(
            [exe, filename],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def latex_check() -> str:
    """Check the PSE house-template toolchain (Quarto with LuaLaTeX and Biber) without a shell."""
    paths = {name: shutil.which(name) for name in ("quarto", *HOUSE_COMMANDS)}
    for name, path in paths.items():
        if not path:
            return f"missing command: {name}"
    try:
        root = subprocess.run(
            [paths["kpsewhich"], "-var-value=TEXMFROOT"],
            capture_output=True, text=True, errors="replace", timeout=15, check=False,
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"check could not run ({exc})"
    if not root or not Path(root).is_dir():
        return f"active TeX distribution root is missing or unreadable: {root or '<empty>'}"
    tinytex = (Path.home() / ".TinyTeX").resolve()
    uses_tinytex = Path(root).resolve() == tinytex
    for name in HOUSE_COMMANDS:
        resolved = Path(paths[name]).resolve()
        if resolved.is_relative_to(tinytex) != uses_tinytex:
            where = "outside TinyTeX" if uses_tinytex else f"inside TinyTeX while active TEXMFROOT is {root}"
            return f"{name} resolves {where}: {resolved}"
    for filename in HOUSE_TEX_FILES:
        if not kpsewhich_present(filename, paths["kpsewhich"]):
            return f"missing TeX file: {filename}"
    return f"ready ({'TinyTeX' if uses_tinytex else 'TeX Live'} ({root}))"


def typst_line(found: tuple[str, str] | None) -> str:
    if typst_build is None:
        return f"{shutil.which('typst') or 'not found'} (version not checked; process-symbols not installed)"
    if found:
        return f"{found[1]} at {found[0]}"
    on_path = shutil.which("typst")
    if not on_path:
        return "not found"
    version = typst_build.typst_version(on_path)
    minimum = ".".join(map(str, typst_build.MINIMUM_VERSION))
    if version is None:
        return f"{on_path} did not report a version"
    return f"{version} on PATH is older than {minimum}"


def _format_tool_group(missing: list[str]) -> str:
    return "ready" if not missing else f"missing {', '.join(missing)}"


def _tex_files(names: tuple[str, ...], kpsewhich: str | None) -> str:
    if not kpsewhich:
        return "not checked (kpsewhich not found)"
    return _format_tool_group([name for name in names if not kpsewhich_present(name, kpsewhich)])


def sections() -> list[dict]:
    engines = [name for name in TEX_ENGINES if shutil.which(name)]
    bib_tools = [name for name in BIB_TOOLS if shutil.which(name)]
    latexmk = shutil.which("latexmk")
    quarto = shutil.which("quarto")
    kpsewhich = shutil.which("kpsewhich")
    typst = typst_build.find_typst() if typst_build else None

    plain_latex_state = "ready" if engines else "unavailable"
    house_missing = [name for name in ("lualatex", "biber") if not shutil.which(name)]
    cheme = _tex_files(CHEME_TEX_FILES, kpsewhich)
    quarto_cheme_state = tier_state([quarto is not None, bool(engines) and cheme == "ready"])
    latex_status = latex_check()

    matplotlib_ready = python_module_available("matplotlib")
    qa_problems = backend_problems()
    qa_ready = not qa_problems
    qa_status = "ready" if qa_ready else format_backend_error(qa_problems)
    lm_otf_missing = (
        ["kpsewhich"]
        if not kpsewhich
        else [font for font in LATIN_MODERN_OTF if not kpsewhich_present(font, kpsewhich)]
    )
    has_typst = typst if typst_build else shutil.which("typst")
    flowsheet_missing = [*(() if typst_build else ("process-symbols (not installed)",)),
                         *(() if has_typst else ("typst",)), *lm_otf_missing]
    flowsheet_ready = not flowsheet_missing
    visuals_state = tier_state([matplotlib_ready, qa_ready, flowsheet_ready])

    groups = [
        ("Writing & prose inspection", "ready" if sys.version_info >= (3, 11) else "incomplete", [
            f"Python: {'.'.join(map(str, sys.version_info[:3]))}",
            "Skills: pse-visualize:write, pse-visualize:prose",
            "Checks: kit/check_prose.py, scripts/visualize/submission_preflight.py",
        ]),
        ("Documents (Plain LaTeX)", plain_latex_state, [
            f"TeX engines: {', '.join(engines) or 'none found (lualatex, pdflatex, xelatex, or tectonic)'}",
            f"Bibliography tools: {', '.join(bib_tools) or 'none found (biber or bibtex)'}",
            f"latexmk: {'present' if latexmk else 'missing'}",
            f"LuaLaTeX + Biber (optional; PSE house templates): {_format_tool_group(house_missing)}",
            "Skills: pse-visualize:latex, pse-visualize:tikz",
        ]),
        ("Documents (Quarto / Beamer / ChemE)", quarto_cheme_state, [
            f"Quarto: {'present' if quarto else 'missing'}; used by pse-visualize:quarto and manuscript rendering",
            f"Beamer / ChemE packages (beamer.cls, mhchem.sty): {cheme}",
            f"TikZ packages (tikz.sty, pgfplots.sty): {_tex_files(TIKZ_TEX_FILES, kpsewhich)}",
            f"PSE house LaTeX toolchain check: {latex_status}",
            "Skills: pse-visualize:quarto, pse-visualize:beamer, pse-visualize:tikz",
        ]),
        ("Visuals & QA", visuals_state, [
            f"matplotlib (pse-visualize:plot): {'present' if matplotlib_ready else 'missing'}",
            f"PDF visual QA (pymupdf, numpy; latex_visual_qa.py): {qa_status}",
            f"Flowsheet Typst & Latin Modern OTF (typst, lmroman10-regular.otf, latinmodern-math.otf; pse-visualize:flowsheet, pse-visualize:touying): {_format_tool_group(flowsheet_missing)}",
            f"Typst: {typst_line(typst)}",
        ]),
    ]
    return [{"name": name, "status": status, "details": details} for name, status, details in groups]


def report() -> str:
    lines = ["PSE Visualize readiness (read-only)"]
    for section in sections():
        lines.append(f"{section['name']} — {section['status']}")
        lines.extend(f"  {detail}" for detail in section["details"])
    return "\n".join(lines)


def run_latex_toolchain_check() -> int:
    """Standalone CLI for the PSE house LaTeX toolchain check (single owner for check-latex-toolchain.sh)."""
    status = latex_check()
    if not status.startswith("ready (") or not status.endswith(")"):
        print(f"PSE LaTeX toolchain check failed: {status}", file=sys.stderr)
        print("Setup: quarto install tinytex --update-path", file=sys.stderr)
        return 1
    distribution = status[len("ready (") : -1]
    lualatex = shutil.which("lualatex")
    quarto = shutil.which("quarto")
    kpsewhich = shutil.which("kpsewhich")
    engine = ""
    if lualatex:
        res = subprocess.run([lualatex, "--version"], capture_output=True, text=True, errors="replace", timeout=15, check=False)
        engine = res.stdout.splitlines()[0].strip() if res.stdout.splitlines() else ""
    manager = ""
    if quarto:
        res = subprocess.run([quarto, "--version"], capture_output=True, text=True, errors="replace", timeout=15, check=False)
        manager = res.stdout.strip()
    print("PSE LaTeX toolchain ready")
    print(f"distribution: {distribution}")
    print(f"engine: {engine}")
    print(f"manager: Quarto {manager}")
    if kpsewhich and kpsewhich_present("sfrm1000.pfb", kpsewhich):
        print("cm-super: present")
    else:
        print(
            "cm-super: missing; pdfLaTeX T1 Computer Modern may fall back to bitmap fonts without Type 1 coverage "
            "(install cm-super or use lmodern).",
            file=sys.stderr,
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print the same report as JSON")
    parser.add_argument(
        "--latex-toolchain",
        action="store_true",
        help="run the strict PSE house LaTeX toolchain preflight and exit non-zero if incomplete",
    )
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if args.latex_toolchain:
        return run_latex_toolchain_check()
    print(json.dumps({"platform": sys.platform, "sections": sections()}, indent=2) if args.json else report())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
