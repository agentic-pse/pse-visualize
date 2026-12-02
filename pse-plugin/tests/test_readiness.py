from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from plugin.scripts.workflow import check_readiness


class ReadinessTests(unittest.TestCase):
    def _mock_doctor_payload(self) -> dict:
        return {
            "ok": False,
            "identity": {"package": {"name": "pse-zotero"}},
            "readiness": {
                "zotero_local_api": {"ready": False},
                "retained_corpus": {"ready": True},
                "data": {"ready": True},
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
        self.assertIn("Mathpix: not ready (explicit library consent is not granted)", output)


if __name__ == "__main__":
    unittest.main()
