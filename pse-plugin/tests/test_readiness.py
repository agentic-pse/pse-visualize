from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plugin.scripts.workflow import check_readiness


class ReadinessTests(unittest.TestCase):
    def _mock_doctor_payload(self) -> dict:
        return {
            "ok": False,
            "identity": {"package": {"name": "pse-zotero"}},
            "readiness": {
                "zotero_local_api": {"ready": False},
                "retained_corpus": {"ready": True},
                "mathpix": {"ready": False, "reason": "explicit library consent is not granted"},
            },
        }

    def test_plain_latex_and_quarto_not_downgraded_by_missing_snakemake(self) -> None:
        commands = {
            "git": "/usr/bin/git",
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": "/usr/local/bin/quarto",
            "kpsewhich": "/usr/bin/kpsewhich",
            "snakemake": None,
            "typst": "/usr/local/bin/typst",
            "pdffonts": "/usr/bin/pdffonts",
            "pdftotext": "/usr/bin/pdftotext",
            "pdftoppm": "/usr/bin/pdftoppm",
            "mutool": "/usr/bin/mutool",
            "pse-zotero": "/usr/local/bin/pse-zotero",
        }
        doctor = self._mock_doctor_payload()
        with (
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness, "latex_check", return_value="ready (TeX Live /usr/share/texlive)"),
            patch.object(check_readiness, "kpsewhich_present", return_value=True),
            patch.object(check_readiness, "python_module_available", return_value=True),
            patch.object(
                check_readiness.subprocess,
                "run",
                return_value=check_readiness.subprocess.CompletedProcess(
                    ["pse-zotero", "doctor", "--json"], 1, stdout=json.dumps(doctor), stderr=""
                ),
            ),
        ):
            output = check_readiness.report()

        self.assertIn("Documents (Plain LaTeX) — ready", output)
        self.assertIn("Documents (Quarto / Beamer / ChemE) — ready", output)
        self.assertIn("Visuals & QA — ready", output)
        self.assertIn("Workflow automation (optional) — unavailable", output)
        self.assertIn("Snakemake: missing; optional workflow automation", output)

    def test_plain_latex_stays_ready_when_quarto_is_absent(self) -> None:
        commands = {
            "git": "/usr/bin/git",
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": None,
            "kpsewhich": "/usr/bin/kpsewhich",
            "snakemake": None,
            "typst": "/usr/local/bin/typst",
            "pdffonts": "/usr/bin/pdffonts",
            "pdftotext": "/usr/bin/pdftotext",
            "pdftoppm": "/usr/bin/pdftoppm",
            "mutool": "/usr/bin/mutool",
            "pse-zotero": None,
        }
        with (
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness, "latex_check", return_value="missing command: quarto"),
            patch.object(check_readiness, "kpsewhich_present", return_value=True),
            patch.object(check_readiness, "python_module_available", return_value=True),
        ):
            output = check_readiness.report()

        self.assertIn("Documents (Plain LaTeX) — ready", output)
        self.assertIn("Documents (Quarto / Beamer / ChemE) — unavailable", output)
        self.assertIn("Quarto: missing", output)

    def test_reports_shipped_skill_runtime_dependencies_and_missing_classes(self) -> None:
        commands = {
            "git": "/usr/bin/git",
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": "/usr/local/bin/quarto",
            "kpsewhich": "/usr/bin/kpsewhich",
            "snakemake": "/usr/local/bin/snakemake",
            "typst": "/usr/local/bin/typst",
            "pdffonts": "/usr/bin/pdffonts",
            "pdftotext": "/usr/bin/pdftotext",
            "pdftoppm": None,
            "mutool": None,
            "pse-zotero": "/usr/local/bin/pse-zotero",
        }
        present_tex = {
            "beamer.cls": False,
            "mhchem.sty": True,
            "lmroman10-regular.otf": True,
            "latinmodern-math.otf": False,
        }
        present_mods = {"matplotlib": True, "cv2": False}
        doctor = self._mock_doctor_payload()

        with (
            patch.object(check_readiness.shutil, "which", side_effect=commands.get),
            patch.object(check_readiness, "latex_check", return_value="missing TeX file: beamer.cls"),
            patch.object(
                check_readiness,
                "kpsewhich_present",
                side_effect=lambda name, _exe=None: present_tex.get(name, False),
            ),
            patch.object(
                check_readiness,
                "python_module_available",
                side_effect=lambda name: present_mods.get(name, False),
            ),
            patch.object(
                check_readiness.subprocess,
                "run",
                return_value=check_readiness.subprocess.CompletedProcess(
                    ["pse-zotero", "doctor", "--json"], 1, stdout=json.dumps(doctor), stderr=""
                ),
            ),
        ):
            output = check_readiness.report()

        self.assertIn("Documents (Plain LaTeX) — ready", output)
        self.assertIn("Documents (Quarto / Beamer / ChemE) — partial", output)
        self.assertIn("Beamer / ChemE packages (beamer.cls, mhchem.sty): missing beamer.cls", output)
        self.assertIn("LaTeX toolchain check: missing TeX file: beamer.cls", output)
        self.assertIn("Visuals & QA — partial", output)
        self.assertIn("matplotlib (pse:plot): present", output)
        self.assertIn("cv2 / OpenCV (pse:digitize): missing", output)
        self.assertIn("PDF visual QA (pdffonts, pdftotext, pdftoppm, mutool; latex_visual_qa.py): missing pdftoppm, mutool", output)
        self.assertIn("Flowsheet Typst & Latin Modern OTF (typst, lmroman10-regular.otf, latinmodern-math.otf; pse:flowsheet): missing latinmodern-math.otf", output)
        self.assertIn("Workflow automation (optional) — ready", output)
        self.assertIn("Sources — partial", output)
        self.assertIn("Retained corpus: ready", output)
        self.assertNotIn("Retained data", output)
        self.assertIn("Mathpix: not ready (explicit library consent is not granted)", output)

    def test_broken_or_missing_mutool_is_diagnosed_not_reported_present(self) -> None:
        commands = {name: f"/usr/bin/{name}" for name in (
            "git", "lualatex", "latexmk", "quarto", "kpsewhich", "typst", "pdffonts", "pdftotext", "pdftoppm", "mutool")}
        loader = "mutool: error while loading shared libraries: libgumbo.so.1: cannot open shared object file"

        def run(arguments, **_):
            broken = arguments[0].endswith("mutool")
            return check_readiness.subprocess.CompletedProcess(arguments, 127 if broken else 0, stdout="",
                                                               stderr=loader if broken else "version 24")

        patches = (
            patch.object(check_readiness, "latex_check", return_value="ready (TeX Live)"),
            patch.object(check_readiness, "kpsewhich_present", return_value=True),
            patch.object(check_readiness, "python_module_available", return_value=True),
            patch.object(check_readiness.subprocess, "run", side_effect=run),
        )
        for case, which in (("broken", commands.get), ("missing", {**commands, "mutool": None}.get)):
            with self.subTest(case), patch.object(check_readiness.shutil, "which", side_effect=which):
                for item in patches:
                    item.start()
                try:
                    output = check_readiness.report()
                finally:
                    for item in patches:
                        item.stop()
                self.assertIn("Visuals & QA — partial", output)
                line = next(line for line in output.splitlines() if line.strip().startswith("PDF visual QA"))
                if case == "broken":
                    self.assertIn("mutool at /usr/bin/mutool cannot load", line)
                    self.assertIn("libgumbo.so.1", line)
                else:
                    self.assertIn("missing mutool (install MuPDF tools)", line)

    def test_pinned_flowsheet_typst_satisfies_readiness_without_typst_on_path(self) -> None:
        commands = {
            "git": "/usr/bin/git",
            "lualatex": "/usr/bin/lualatex",
            "latexmk": "/usr/bin/latexmk",
            "quarto": "/usr/local/bin/quarto",
            "kpsewhich": "/usr/bin/kpsewhich",
            "snakemake": None,
            "typst": None,
            "pdffonts": "/usr/bin/pdffonts",
            "pdftotext": "/usr/bin/pdftotext",
            "pdftoppm": "/usr/bin/pdftoppm",
            "mutool": "/usr/bin/mutool",
            "pse-zotero": None,
        }
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            pinned = fake_home / ".local/bin/typst-0.15.1"
            pinned.parent.mkdir(parents=True)
            pinned.write_text("#!/bin/sh\necho 'typst 0.15.1'\n", encoding="utf-8")
            pinned.chmod(0o755)

            with (
                patch.object(check_readiness.Path, "home", return_value=fake_home),
                patch.object(check_readiness.shutil, "which", side_effect=commands.get),
                patch.object(check_readiness, "tool_problem", return_value=None),
                patch.object(check_readiness, "latex_check", return_value="ready (TeX Live)"),
                patch.object(check_readiness, "kpsewhich_present", return_value=True),
                patch.object(check_readiness, "python_module_available", return_value=True),
            ):
                output_present = check_readiness.report()

            self.assertIn(
                "Flowsheet Typst & Latin Modern OTF (typst, lmroman10-regular.otf, latinmodern-math.otf; pse:flowsheet): ready",
                output_present,
            )
            self.assertIn("Visuals & QA — ready", output_present)

            # Without the pinned binary or typst on PATH, typst is reported missing
            pinned.unlink()
            with (
                patch.object(check_readiness.Path, "home", return_value=fake_home),
                patch.object(check_readiness.shutil, "which", side_effect=commands.get),
                patch.object(check_readiness, "tool_problem", return_value=None),
                patch.object(check_readiness, "latex_check", return_value="ready (TeX Live)"),
                patch.object(check_readiness, "kpsewhich_present", return_value=True),
                patch.object(check_readiness, "python_module_available", return_value=True),
            ):
                output_missing = check_readiness.report()

            self.assertIn(
                "Flowsheet Typst & Latin Modern OTF (typst, lmroman10-regular.otf, latinmodern-math.otf; pse:flowsheet): missing typst",
                output_missing,
            )


if __name__ == "__main__":
    unittest.main()
