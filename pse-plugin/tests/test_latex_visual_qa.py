from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugin/scripts/visualize/latex_visual_qa.py"
FIXTURES = ROOT / "tests/fixtures/latex-visual-qa"


def load_module():
    spec = importlib.util.spec_from_file_location("latex_visual_qa", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


qa = load_module()


def make_pgm_bytes(bg: int, ink: int, *, size: int = 40, ink_pixels: int = 200) -> bytes:
    arr = np.full((size, size), bg, dtype=np.uint8)
    flat = arr.reshape(-1)
    flat[:ink_pixels] = ink
    header = f"P5\n# synthetic contrast fixture\n{size} {size}\n255\n".encode("ascii")
    return header + arr.tobytes()


SAMPLE_PDFIMAGES_LIST = """\
page   num  type   width height color comp bpc  enc interp  object ID x-ppi y-ppi size ratio
--------------------------------------------------------------------------------------------
   1     0 image    1200    800  rgb     3   8  image  no        10  0   300   300 45.2K 1.6%
   1     1 image     400    300  rgb     3   8  image  no        12  0   180   180 12.0K 3.3%
   1     2 smask     400    300  gray    1   8  image  no        13  0    90    90  1.0K 0.8%
   2     3 image     320    240  rgb     3   8  image  no        15  0   120   120  9.5K 4.1%
"""


class LatexVisualQaUpgradesTests(unittest.TestCase):
    def test_parse_and_inspect_embedded_image_dpi_by_profile(self) -> None:
        records = qa.parse_pdfimages_list(SAMPLE_PDFIMAGES_LIST)
        # smask row is skipped; only the 3 image rows remain.
        self.assertEqual(3, len(records))
        self.assertEqual([300.0, 180.0, 120.0], [r["x_ppi"] for r in records])

        fake_proc = subprocess.CompletedProcess(["pdfimages", "-list", "doc.pdf"], 0, SAMPLE_PDFIMAGES_LIST, "")
        with patch.object(qa, "command", return_value=fake_proc):
            article_issues = qa.inspect_embedded_images(Path("doc.pdf"), "pdfimages", qa.PROFILES["article"]["min_image_dpi"])
            beamer_issues = qa.inspect_embedded_images(Path("doc.pdf"), "pdfimages", qa.PROFILES["beamer"]["min_image_dpi"])

        # article (<250 dpi): flags 180 dpi and 120 dpi
        self.assertEqual(2, len(article_issues))
        self.assertEqual(["low_dpi_image", "low_dpi_image"], [item["code"] for item in article_issues])
        self.assertEqual([180.0, 120.0], [item["x_ppi"] for item in article_issues])

        # beamer (<150 dpi): flags only 120 dpi (180 dpi passes)
        self.assertEqual(1, len(beamer_issues))
        self.assertEqual(2, beamer_issues[0]["page"])
        self.assertEqual(120.0, beamer_issues[0]["x_ppi"])

    def test_pgm_parser_and_contrast_flags_washed_out_renders(self) -> None:
        sharp_white = make_pgm_bytes(bg=255, ink=20)
        sharp_dark = make_pgm_bytes(bg=20, ink=240)
        washed_out = make_pgm_bytes(bg=255, ink=195)
        blank = make_pgm_bytes(bg=255, ink=255, ink_pixels=0)

        m_sharp = qa.measure_pgm_contrast(sharp_white)
        m_dark = qa.measure_pgm_contrast(sharp_dark)
        m_washed = qa.measure_pgm_contrast(washed_out)
        m_blank = qa.measure_pgm_contrast(blank)

        self.assertTrue(m_sharp["has_ink"])
        self.assertFalse(m_sharp["low_contrast"])
        self.assertGreater(m_sharp["contrast_ratio"], 10.0)

        self.assertTrue(m_dark["has_ink"])
        self.assertFalse(m_dark["low_contrast"])
        self.assertGreater(m_dark["contrast_ratio"], 10.0)

        self.assertTrue(m_washed["has_ink"])
        self.assertTrue(m_washed["low_contrast"])
        self.assertLess(m_washed["contrast_ratio"], 3.0)

        self.assertFalse(m_blank["has_ink"])
        self.assertFalse(m_blank["low_contrast"])

    def test_inspect_grayscale_contrast_flags_only_washed_out_page(self) -> None:
        def fake_pdftoppm(exe: str, *args: str) -> subprocess.CompletedProcess[str]:
            prefix = Path(args[-1])
            (prefix.parent / "page-1.pgm").write_bytes(make_pgm_bytes(bg=255, ink=15))
            (prefix.parent / "page-2.pgm").write_bytes(make_pgm_bytes(bg=255, ink=195))
            return subprocess.CompletedProcess([exe, *args], 0, "", "")

        with patch.object(qa, "command", side_effect=fake_pdftoppm):
            issues = qa.inspect_grayscale_contrast(Path("paper.pdf"), "pdftoppm", 150, min_contrast=3.0)

        self.assertEqual(1, len(issues))
        self.assertEqual("low_grayscale_contrast", issues[0]["code"])
        self.assertEqual(2, issues[0]["page"])
        self.assertLess(issues[0]["contrast_ratio"], 3.0)


class VisualQaFixtureTests(unittest.TestCase):
    def test_compiled_fixtures_pass_clean_and_flag_each_overlap(self) -> None:
        for tool in ("pdflatex", "kpsewhich", "pdffonts", "pdftotext", "pdftoppm", "mutool"):
            if problem := qa.tool_problem(tool, shutil.which(tool)):
                self.skipTest(problem)
        if subprocess.run(["kpsewhich", "tikz.sty"], capture_output=True).returncode:
            self.skipTest("tikz.sty is unavailable")

        # fixture: (exit code, finding codes, text named by the findings)
        expected = {
            "clean": (0, set(), set()),
            "text-overlap": (1, {"text_overlap"}, {"Overlapping", "Crossing"}),
            "text-graphic-overlap": (0, {"text_graphic_overlap"}, {"Crossed label"}),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for name, (exit_code, codes, words) in expected.items():
                with self.subTest(name):
                    shutil.copyfile(FIXTURES / f"{name}.tex", Path(tmp) / f"{name}.tex")
                    build = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{name}.tex"],
                                           cwd=tmp, capture_output=True, text=True, check=False)
                    self.assertEqual(0, build.returncode, build.stdout[-2000:])
                    output = Path(tmp) / f"qa-{name}"
                    result = subprocess.run(
                        [sys.executable, str(SCRIPT), str(Path(tmp) / f"{name}.pdf"),
                         "--profile", "standalone", "--output-dir", str(output)],
                        capture_output=True, text=True, check=False)
                    self.assertEqual(exit_code, result.returncode, result.stdout + result.stderr)
                    issues = json.loads((output / "report.json").read_text())["issues"]
                    self.assertEqual(codes, {issue["code"] for issue in issues})
                    named = " ".join(str(issue["text"]) for issue in issues)
                    for word in words:
                        self.assertIn(word, named)


class VisualQaToolDiagnosticsTests(unittest.TestCase):
    def test_missing_or_broken_mutool_stops_with_an_actionable_message(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir, pdf = Path(tmp) / "bin", Path(tmp) / "paper.pdf"
            bin_dir.mkdir()
            pdf.write_bytes(b"%PDF-1.4\n")
            for name in ("pdffonts", "pdftotext", "pdftoppm"):
                (bin_dir / name).write_text("#!/bin/sh\necho 'version 24' >&2\n", encoding="utf-8")
                (bin_dir / name).chmod(0o755)
            mutool = bin_dir / "mutool"
            mutool.write_text("#!/bin/sh\necho 'mutool: error while loading shared libraries: libgumbo.so.1: "
                              "cannot open shared object file' >&2\nexit 127\n", encoding="utf-8")
            mutool.chmod(0o755)
            for case, expected in (("broken", "mutool at"), ("missing", "mutool missing (install MuPDF tools)")):
                if case == "missing":
                    mutool.unlink()
                with self.subTest(case):
                    result = subprocess.run(
                        [sys.executable, str(SCRIPT), str(pdf), "--profile", "article", "--output-dir", str(Path(tmp) / "qa")],
                        env={"PATH": str(bin_dir)}, text=True, capture_output=True, check=False)
                    self.assertEqual(2, result.returncode, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertIn(expected, result.stderr)
                    if case == "broken":
                        self.assertIn("libgumbo.so.1", result.stderr)
                        self.assertIn("reinstall MuPDF tools", result.stderr)


if __name__ == "__main__":
    unittest.main()
