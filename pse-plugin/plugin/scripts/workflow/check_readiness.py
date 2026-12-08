#!/usr/bin/env python3
"""Report local PSE tool readiness without installing tools or using paid APIs."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PLUGIN_ROOT / "scripts/visualize"))
from latex_visual_qa import TOOL_SOURCES, tool_problem  # noqa: E402  (one owner for QA executable diagnostics)
VISUAL_QA_TOOLS = ("pdffonts", "pdftotext", "pdftoppm", "mutool")
LATIN_MODERN_OTF = ("lmroman10-regular.otf", "latinmodern-math.otf")
CHEME_TEX_FILES = ("beamer.cls", "mhchem.sty")
PINNED_TYPST_NAME = "typst-0.15.1"


def doctor_status(executable: str | None) -> tuple[dict | None, str]:
    if executable is None:
        return None, "pse-zotero is not on PATH"
    try:
        result = subprocess.run(
            [executable, "doctor", "--json"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"pse-zotero doctor failed: {exc}"
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        detail = result.stderr.strip() or "doctor did not return JSON"
        return None, f"pse-zotero doctor failed: {detail}"
    if not isinstance(payload, dict) or not isinstance(payload.get("readiness"), dict):
        return None, "pse-zotero doctor returned no readiness report"
    return payload, ""


def readiness_line(readiness: dict | None, key: str) -> str:
    entry = readiness.get(key) if readiness else None
    if not isinstance(entry, dict):
        return "not reported"
    return "ready" if entry.get("ready") is True else "not ready"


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
    checker = PLUGIN_ROOT / "scripts/visualize/check-latex-toolchain.sh"
    try:
        result = subprocess.run(
            ["bash", str(checker)], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"check could not run ({exc})"
    if result.returncode == 0:
        for line in result.stdout.splitlines():
            if line.startswith("distribution: "):
                return f"ready ({line.removeprefix('distribution: ').strip()})"
        return "ready (PSE LaTeX toolchain)"
    first_line = next((line.strip() for line in result.stderr.splitlines() if line.strip()), "check failed")
    return first_line.removeprefix("PSE LaTeX toolchain check failed: ")


def find_typst() -> str | None:
    pinned = Path.home() / ".local/bin" / PINNED_TYPST_NAME
    if pinned.is_file() and os.access(pinned, os.X_OK):
        return str(pinned)
    return shutil.which("typst")


def _format_tool_group(missing: list[str]) -> str:
    return "ready" if not missing else f"missing {', '.join(missing)}"


def report() -> str:
    git = shutil.which("git")
    python_ready = sys.version_info >= (3, 11)
    python_version = ".".join(map(str, sys.version_info[:3]))
    core_ready = git is not None and python_ready

    lualatex = shutil.which("lualatex")
    latexmk = shutil.which("latexmk")
    quarto = shutil.which("quarto")
    kpsewhich = shutil.which("kpsewhich")
    snakemake = shutil.which("snakemake")
    typst = find_typst()

    # Separate plain LaTeX from Quarto/Beamer/ChemE and optional Snakemake automation.
    plain_latex_state = tier_state([lualatex is not None, latexmk is not None])
    cheme_missing = (
        ["kpsewhich"]
        if not kpsewhich
        else [name for name in CHEME_TEX_FILES if not kpsewhich_present(name, kpsewhich)]
    )
    latex_status = latex_check()
    quarto_cheme_state = tier_state(
        [quarto is not None, not cheme_missing and latex_status.startswith("ready ")]
    )

    # Actual runtime dependencies of shipped visualization & QA skills.
    matplotlib_ready = python_module_available("matplotlib")
    cv2_ready = python_module_available("cv2")
    qa_paths = {tool: shutil.which(tool) for tool in VISUAL_QA_TOOLS}
    qa_missing = [tool for tool, path in qa_paths.items() if path is None]
    qa_broken = [problem for tool, path in qa_paths.items()
                 if path is not None and (problem := tool_problem(tool, path, subprocess.run))]
    qa_ready = not qa_missing and not qa_broken
    install = ", ".join(dict.fromkeys(TOOL_SOURCES[tool] for tool in qa_missing))
    qa_status = "; ".join([*([f"{_format_tool_group(qa_missing)} (install {install})"] if qa_missing else []),
                           *qa_broken]) or "ready"
    lm_otf_missing = (
        ["kpsewhich"]
        if not kpsewhich
        else [font for font in LATIN_MODERN_OTF if not kpsewhich_present(font, kpsewhich)]
    )
    flowsheet_missing = ([*(() if typst else ("typst",)), *lm_otf_missing])
    flowsheet_ready = not flowsheet_missing
    visuals_state = tier_state([matplotlib_ready, cv2_ready, qa_ready, flowsheet_ready])

    workflow_auto_state = "ready" if snakemake is not None else "unavailable"

    zotero, doctor_error = doctor_status(shutil.which("pse-zotero"))
    readiness = zotero.get("readiness") if zotero else None
    zotero_identified = bool(zotero and zotero.get("identity", {}).get("package", {}).get("name") == "pse-zotero")
    zotero_ready = bool(
        zotero_identified
        and any(readiness_line(readiness, key) == "ready"
                for key in ("zotero_local_api", "retained_corpus", "data"))
    )
    mathpix_entry = readiness.get("mathpix", {}) if isinstance(readiness, dict) else {}
    mathpix_ready = bool(zotero_identified and isinstance(mathpix_entry, dict) and mathpix_entry.get("ready") is True)
    sources_state = tier_state([zotero_ready, mathpix_ready])

    lines = [
        "PSE readiness (read-only)",
        f"Core — {'ready' if core_ready else 'incomplete'}",
        f"  Git: {'present' if git else 'missing'}",
        f"  Python: {python_version} ({'supported' if python_ready else 'Python 3.11 or newer required'})",
        "  Skills: pse:setup, pse:design, pse:build, pse:analyze, pse:review",
        "  Numerical runs also need the repository's selected solver and dependencies.",
        f"Documents (Plain LaTeX) — {plain_latex_state}",
        f"  LuaLaTeX: {'present' if lualatex else 'missing'}",
        f"  latexmk: {'present' if latexmk else 'missing'}",
        "  Skills: pse:latex, pse:tikz",
        f"Documents (Quarto / Beamer / ChemE) — {quarto_cheme_state}",
        f"  Quarto: {'present' if quarto else 'missing'}; used by pse:quarto and manuscript rendering",
        f"  Beamer / ChemE packages (beamer.cls, mhchem.sty): {_format_tool_group(cheme_missing)}",
        f"  LaTeX toolchain check: {latex_status}",
        "  Skills: pse:quarto, pse:beamer, pse:tikz",
        f"Visuals & QA — {visuals_state}",
        f"  matplotlib (pse:plot): {'present' if matplotlib_ready else 'missing'}",
        f"  cv2 / OpenCV (pse:digitize): {'present' if cv2_ready else 'missing'}",
        f"  PDF visual QA (pdffonts, pdftotext, pdftoppm, mutool; latex_visual_qa.py): {qa_status}",
        f"  Flowsheet Typst & Latin Modern OTF (typst, lmroman10-regular.otf, latinmodern-math.otf; pse:flowsheet): {_format_tool_group(flowsheet_missing)}",
        f"Workflow automation (optional) — {workflow_auto_state}",
        f"  Snakemake: {'present' if snakemake else 'missing'}; optional workflow automation for pse:setup and pse:analyze",
        f"Sources — {sources_state}",
    ]
    if zotero is None:
        lines.append(f"  Zotero companion: unavailable ({doctor_error})")
        lines.append("  Standalone citation verifier: verify_citations.py (zero-dependency stdlib)")
        lines.append("  Source skills: pse:research, pse:zotero, pse:data")
        lines.append("  Mathpix: not checked; pse:zotero")
    else:
        if not zotero_identified:
            lines.append("  Zotero companion: doctor response did not identify pse-zotero")
        else:
            lines.append("  Zotero companion: installed; read-only doctor completed")
        for key, label in (("zotero_local_api", "Zotero local API"), ("retained_corpus", "Retained corpus"), ("data", "Retained data")):
            lines.append(f"  {label}: {readiness_line(readiness, key)}")
        lines.append("  Standalone citation verifier: verify_citations.py (zero-dependency stdlib)")
        lines.append("  Source skills: pse:research, pse:zotero, pse:data")
        if isinstance(mathpix_entry, dict) and mathpix_entry.get("ready") is True:
            mathpix_state = "ready (local mpx command and recorded consent)"
        elif isinstance(mathpix_entry, dict) and isinstance(mathpix_entry.get("reason"), str):
            mathpix_state = f"not ready ({mathpix_entry['reason']})"
        else:
            mathpix_state = "not reported"
        lines.append(f"  Mathpix: {mathpix_state}; used by pse:zotero (no conversion is run by this check)")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
