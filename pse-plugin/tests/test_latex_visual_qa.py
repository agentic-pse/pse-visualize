from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import pymupdf


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugin/scripts/visualize/latex_visual_qa.py"
READINESS_SCRIPT = ROOT / "plugin/scripts/workflow/check_readiness.py"
FIXTURES = ROOT / "tests/fixtures/latex-visual-qa"
BEAMER_W = 16.0 * 72.0 / 2.54  # 453.5433 pt (16 cm)
BEAMER_H = 9.0 * 72.0 / 2.54   # 255.1181 pt (9 cm)


def load_module():
    spec = importlib.util.spec_from_file_location("latex_visual_qa", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


qa = load_module()


def run_qa_cli(*args: str, empty_path: bool = True, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = {"PATH": ""} if empty_path else os.environ.copy()
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def make_solid_pixmap(width_px: int, height_px: int, rgb: tuple[int, int, int] = (40, 120, 200)) -> pymupdf.Pixmap:
    arr = np.zeros((height_px, width_px, 3), dtype=np.uint8)
    arr[:, :] = rgb
    return pymupdf.Pixmap(pymupdf.csRGB, width_px, height_px, arr.tobytes(), False)


def draw_rect(page: pymupdf.Page, rect: pymupdf.Rect, *, fill=None, color=None, width: float = 1.0) -> None:
    shape = page.new_shape()
    shape.draw_rect(rect)
    shape.finish(fill=fill, color=color, width=width)
    shape.commit()


def draw_line(page: pymupdf.Page, p1: tuple[float, float], p2: tuple[float, float], *, color=(0, 0, 0), width: float = 0.6) -> None:
    shape = page.new_shape()
    shape.draw_line(p1, p2)
    shape.finish(color=color, width=width)
    shape.commit()


def draw_simple_plot(page: pymupdf.Page, x0: float, y0: float, w: float = 150.0, h: float = 80.0) -> None:
    """Draw a minimal vector plot (axes + curve) clear of text."""
    shape = page.new_shape()
    shape.draw_line((x0, y0 + h), (x0 + w, y0 + h))
    shape.draw_line((x0, y0), (x0, y0 + h))
    shape.draw_polyline([(x0 + 10, y0 + h - 10), (x0 + w * 0.5, y0 + h * 0.4), (x0 + w - 10, y0 + 15)])
    shape.finish(color=(0.1, 0.2, 0.6), width=1.0)
    shape.commit()


def insert_borderless_table(page: pymupdf.Page, x0: float, y0: float, *, fontsize: float = 10.0) -> None:
    rows = [
        ("Species", "Yield", "Error"),
        ("Ethane", "0.84", "0.02"),
        ("Propane", "0.91", "0.01"),
        ("Butane", "0.78", "0.03"),
    ]
    col_xs = (x0, x0 + 85.0, x0 + 155.0)
    for r_idx, row in enumerate(rows):
        y = y0 + r_idx * 16.0
        for cx, cell in zip(col_xs, row):
            page.insert_text((cx, y), cell, fontsize=fontsize, color=(0, 0, 0))


def write_word_block(page: pymupdf.Page, x: float, y_start: float, count: int, *, fontsize: float = 10.0, words_per_line: int = 10) -> None:
    words = [f"term{i}" for i in range(1, count + 1)]
    for row_idx in range(0, len(words), words_per_line):
        line_text = " ".join(words[row_idx : row_idx + words_per_line])
        page.insert_text((x, y_start + (row_idx // words_per_line) * (fontsize * 1.45)), line_text, fontsize=fontsize, color=(0, 0, 0))


class VisualQaGeometryAndTypographyTests(unittest.TestCase):
    def test_clean_page_with_scripts_overbar_and_containing_panel_has_zero_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "clean.pdf"
            out = root / "qa"
            doc = pymupdf.open()
            page = doc.new_page(width=450, height=350)

            # Padded containing light panel painted BEFORE text (exempt from fill overlap).
            draw_rect(page, pymupdf.Rect(30, 30, 420, 120), fill=(0.94, 0.96, 0.98))
            page.insert_text((45, 62), "Clean panel heading", fontsize=14, color=(0, 0, 0))

            # Attached superscript and subscript next to base glyph 'x' (exempt from overlap and small-text floor).
            page.insert_text((45, 95), "x", fontsize=11, color=(0, 0, 0))
            page.insert_text((51.2, 90.0), "2", fontsize=6.5, color=(0, 0, 0))
            page.insert_text((51.2, 98.5), "i", fontsize=6.5, color=(0, 0, 0))

            # Math overbar: thin, short local stroke directly above 'T' (exempt from stroke collision).
            page.insert_text((110, 95), "T", fontsize=11, color=(0, 0, 0))
            draw_line(page, (109.5, 85.8), (117.5, 85.8), color=(0, 0, 0), width=0.45)

            # High-DPI placed image clear of text (300x300 px in 72x72 pt = 300 DPI >= 250 article floor).
            page.insert_image(pymupdf.Rect(45, 160, 117, 232), pixmap=make_solid_pixmap(300, 300))
            # Figure label near image at 7.5 pt (>= 7.0 pt figure-label floor).
            page.insert_text((45, 248), "Fig label", fontsize=7.5, color=(0, 0, 0))

            # Page 2: rotated page (90 deg) with dark panel + light text to verify rotation_matrix pixel mapping.
            p2 = doc.new_page(width=450, height=350)
            draw_rect(p2, pymupdf.Rect(30, 30, 300, 120), fill=(0.05, 0.05, 0.08))
            p2.insert_text((50, 75), "Rotated dark panel text", fontsize=11, color=(0.95, 0.95, 0.95))
            p2.set_rotation(90)

            doc.save(pdf)
            doc.close()

            result = run_qa_cli(str(pdf), "--profile", "article", "--output-dir", str(out), "--dpi", "120")
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            report = json.loads((out / "report.json").read_text())
            self.assertEqual("review", report["status"])
            self.assertTrue(report["manual_review_required"])
            self.assertEqual([], report["issues"])
            self.assertTrue((out / "pages/color/page-1.png").is_file())
            self.assertTrue((out / "pages/grayscale/page-1.png").is_file())
            self.assertTrue((out / "pages/color/page-2.png").is_file())

    def test_geometry_typography_and_dpi_defects_are_detected_with_empty_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "defects.pdf"
            out = root / "qa"
            doc = pymupdf.open()

            # Page 1: horizontal overlap, rotated single-digit collision, crossing stroke,
            # partial fill, late occluding fill, image collision, overflow, small body text.
            p1 = doc.new_page(width=450, height=350)

            # Horizontal overlap of two disjoint text runs.
            p1.insert_text((40, 40), "Alpha label", fontsize=10, color=(0, 0, 0))
            p1.insert_text((65, 40), "Beta label", fontsize=10, color=(0, 0, 0))

            # Rotated single-digit tick label collision.
            p1.insert_text((40, 120), "5", fontsize=9, rotate=90, color=(0, 0, 0))
            p1.insert_text((40, 118), "6", fontsize=9, rotate=90, color=(0, 0, 0))

            # Crossing stroke right through text middle (NOT an overbar).
            p1.insert_text((180, 70), "Crossed text", fontsize=10, color=(0, 0, 0))
            draw_line(p1, (175, 66.5), (260, 66.5), color=(0, 0, 0), width=1.0)

            # Long axis line right above a single-digit tick label (NOT a local overbar).
            p1.insert_text((100, 165), "0", fontsize=9, color=(0, 0, 0))
            draw_line(p1, (40, 158.0), (160, 158.0), color=(0, 0, 0), width=0.5)

            # Partial fill overlapping half of text.
            draw_rect(p1, pymupdf.Rect(180, 105, 225, 130), fill=(0.88, 0.90, 0.95))
            p1.insert_text((200, 120), "Partial fill", fontsize=10, color=(0, 0, 0))

            # Late occluding fill painted AFTER text.
            p1.insert_text((180, 165), "Occluded", fontsize=10, color=(0, 0, 0))
            draw_rect(p1, pymupdf.Rect(170, 148, 250, 178), fill=(0.92, 0.92, 0.92))

            # Image collision + low-DPI rotated image placement (100x50 px in 100x50 pt rotated 90 deg -> 72 DPI < 250).
            p1.insert_image(pymupdf.Rect(300, 100, 350, 200), pixmap=make_solid_pixmap(100, 50), rotate=90)
            p1.insert_text((295, 150), "Hits image", fontsize=10, color=(0, 0, 0))

            # Out-of-crop right overflow.
            p1.insert_text((410, 240), "Overflowing past crop", fontsize=10, color=(0, 0, 0))

            # Small body text below 9 pt article floor.
            p1.insert_text((40, 280), "Too small body copy", fontsize=7.5, color=(0, 0, 0))

            # Page 2: repeated placement of one image xref — high DPI placement (360 DPI) + low DPI placement (72 DPI).
            p2 = doc.new_page(width=450, height=350)
            shared = make_solid_pixmap(180, 180)
            p2.insert_image(pymupdf.Rect(40, 40, 76, 76), pixmap=shared)     # 180 / (36/72) = 360 DPI (pass)
            p2.insert_image(pymupdf.Rect(140, 40, 320, 220), pixmap=shared)  # 180 / (180/72) = 72 DPI (fail)

            doc.save(pdf)
            doc.close()

            result = run_qa_cli(str(pdf), "--profile", "article", "--output-dir", str(out), "--dpi", "120")
            # Has text_overlap (severity=error) -> exit code 1.
            self.assertEqual(1, result.returncode, result.stdout + result.stderr)
            report = json.loads((out / "report.json").read_text())
            self.assertEqual("fail", report["status"])
            issues = report["issues"]
            codes = {item["code"] for item in issues}
            for expected_code in (
                "text_overlap",
                "text_graphic_overlap",
                "text_overflow",
                "small_text",
                "low_dpi_image",
            ):
                self.assertIn(expected_code, codes)

            # Verify horizontal overlap and rotated single-digit collision are both caught as text_overlap.
            overlaps = [i for i in issues if i["code"] == "text_overlap"]
            overlap_texts = [set(i["text"]) for i in overlaps]
            self.assertTrue(any("Alpha label" in t and "Beta label" in t for t in overlap_texts), overlaps)
            self.assertTrue(any("5" in t and "6" in t for t in overlap_texts), overlaps)

            # Verify stroke, partial fill, late occluding fill, and image collisions are all detected.
            gfx = [i for i in issues if i["code"] == "text_graphic_overlap"]
            by_text = {i["text"]: i for i in gfx}
            self.assertEqual("stroke", by_text["Crossed text"]["graphic_kind"])
            self.assertEqual("fill", by_text["Partial fill"]["graphic_kind"])
            self.assertEqual("fill", by_text["Occluded"]["graphic_kind"])
            self.assertTrue(by_text["Occluded"]["occluding"])
            self.assertEqual("image", by_text["Hits image"]["graphic_kind"])
            # Long axis above tick '0' must NOT be suppressed as an overbar.
            axis_hits = [
                i for i in issues
                if i["code"] in ("text_graphic_overlap", "tight_text_graphic_clearance") and i["text"] == "0"
            ]
            self.assertTrue(axis_hits, issues)

            # Verify overflow measurement and small_text measurement.
            overflows = [i for i in issues if i["code"] == "text_overflow"]
            self.assertEqual(1, len(overflows))
            self.assertIn("right", overflows[0]["edges"])
            self.assertGreater(overflows[0]["overflow_points"], 5.0)

            small = [i for i in issues if i["code"] == "small_text"]
            self.assertTrue(any(i["text"] == "Too small body copy" and i["role"] == "body" for i in small), small)

            # Verify low_dpi_image catches rotated placement on p1 (~72 DPI) and ONLY the low-DPI repeat on p2.
            low_dpi = [i for i in issues if i["code"] == "low_dpi_image"]
            self.assertEqual([1, 2], sorted(i["page"] for i in low_dpi), low_dpi)
            for item in low_dpi:
                self.assertAlmostEqual(72.0, min(item["x_ppi"], item["y_ppi"]), delta=1.5)


class VisualQaDeckChecksTests(unittest.TestCase):
    def test_aligned_deck_with_repeated_footer_and_visuals_or_borderless_table_is_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "aligned-deck.pdf"
            out = root / "qa"
            doc = pymupdf.open()

            # Slide 1: cover slide (centered large title + author).
            s1 = doc.new_page(width=BEAMER_W, height=BEAMER_H)
            s1.insert_text((90, 115), "Reactive Distillation Study", fontsize=20, color=(0, 0, 0))
            s1.insert_text((90, 145), "Process Systems Engineering", fontsize=11, color=(0, 0, 0))

            # Slide 2: aligned title, repeated footer with counter, 60 audience words (exact results limit), vector plot.
            s2 = doc.new_page(width=BEAMER_W, height=BEAMER_H)
            s2.insert_text((24, 30), "Conversion rises with reflux", fontsize=15, color=(0, 0, 0))  # 4 words
            write_word_block(s2, 24, 56, 56, fontsize=10.5, words_per_line=7)  # 4 + 56 = 60 words exact
            draw_simple_plot(s2, 275, 55, w=145, h=110)
            s2.insert_text((24, 248), "PSE Seminar — 2 / 3", fontsize=7.5, color=(0.2, 0.2, 0.2))

            # Slide 3: aligned title, repeated footer, 80 audience words (exact non-results limit), borderless table.
            s3 = doc.new_page(width=BEAMER_W, height=BEAMER_H)
            s3.insert_text((24, 30), "Species yield comparison", fontsize=15, color=(0, 0, 0))  # 3 words
            insert_borderless_table(s3, 24, 58, fontsize=10.0)  # 12 words in 4x3 borderless table
            write_word_block(s3, 24, 130, 65, fontsize=10.0, words_per_line=11)  # 3 + 12 + 65 = 80 words exact
            s3.insert_text((24, 248), "PSE Seminar — 3 / 3", fontsize=7.5, color=(0.2, 0.2, 0.2))

            doc.save(pdf)
            doc.close()

            result = run_qa_cli(
                str(pdf), "--profile", "beamer", "--output-dir", str(out),
                "--results-pages", "2,3", "--dpi", "120",
            )
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            report = json.loads((out / "report.json").read_text())
            # Slide 3 is marked as results page so 80 > 60 would warn; test slide 2 only as results page below!
            self.assertEqual(["slide_word_budget"], [i["code"] for i in report["issues"]])
            self.assertEqual(3, report["issues"][0]["page"])
            self.assertEqual(80, report["issues"][0]["word_count"])

            # Now pass --results-pages 2 only: slide 2 has 60 (<=60), slide 3 has 80 (<=80) -> ZERO findings!
            out2 = root / "qa2"
            result2 = run_qa_cli(
                str(pdf), "--profile", "beamer", "--output-dir", str(out2),
                "--results-pages", "2", "--dpi", "120",
            )
            self.assertEqual(0, result2.returncode, result2.stdout + result2.stderr)
            report2 = json.loads((out2 / "report.json").read_text())
            self.assertEqual([], report2["issues"])
            slides = {s["page"]: s for s in report2["slides"]}
            self.assertTrue(slides[1]["is_cover"])
            self.assertEqual(60, slides[2]["word_count"])
            self.assertEqual(80, slides[3]["word_count"])
            self.assertTrue(slides[2]["visual_evidence"]["has_visual"])
            self.assertEqual(1, slides[3]["visual_evidence"]["tables"])

    def test_deck_defects_title_drift_period_budgets_footer_text_only_and_callout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "bad-deck.pdf"
            out = root / "qa"
            doc = pymupdf.open()

            # Slides 1 & 2 establish the aligned title cluster at (24, 30) and repeating footer at y=248.
            for idx in (1, 2):
                s = doc.new_page(width=BEAMER_W, height=BEAMER_H)
                s.insert_text((24, 30), f"Baseline slide {idx}", fontsize=15, color=(0, 0, 0))
                s.insert_text((24, 70), "Short summary with figure.", fontsize=10.5, color=(0, 0, 0))
                draw_simple_plot(s, 250, 55, w=150, h=110)
                s.insert_text((24, 248), f"Group Meeting — {idx} / 4", fontsize=7.5, color=(0.2, 0.2, 0.2))

            # Slide 3: shifted (+6 pt x, +5 pt y) period-ending title, 61 words on results page (chrome excluded),
            # text-only results slide (backdrop rect alone is NOT visual evidence), and body crossing footer + edge.
            s3 = doc.new_page(width=BEAMER_W, height=BEAMER_H)
            s3.insert_text((30, 35), "Shifted title ends badly.", fontsize=15, color=(0, 0, 0))  # 4 words
            # Colored backdrop behind text (insufficient for G13).
            draw_rect(s3, pymupdf.Rect(16, 48, 430, 175), fill=(0.95, 0.95, 0.98))
            write_word_block(s3, 24, 62, 54, fontsize=10.5, words_per_line=9)  # 4 + 54 = 58
            # Body line crossing into footer zone and left edge inset (< 8 pt) -> adds 3 words (total 61 > 60).
            s3.insert_text((2.0, 245.5), "Edge footer hit", fontsize=10.5, color=(0, 0, 0))
            s3.insert_text((24, 248), "Group Meeting — 3 / 4", fontsize=7.5, color=(0.2, 0.2, 0.2))

            # Slide 4: 81 words on non-results slide + oversized numeric callout (G11).
            s4 = doc.new_page(width=BEAMER_W, height=BEAMER_H)
            s4.insert_text((24, 30), "Overcrowded summary", fontsize=15, color=(0, 0, 0))  # 2 words
            write_word_block(s4, 24, 56, 78, fontsize=10.0, words_per_line=11)  # 2 + 78 = 80
            s4.insert_text((24, 200), "94.2%", fontsize=24.0, color=(0, 0, 0))   # +1 = 81 words + G11 callout
            draw_simple_plot(s4, 300, 165, w=120, h=65)
            s4.insert_text((24, 248), "Group Meeting — 4 / 4", fontsize=7.5, color=(0.2, 0.2, 0.2))

            doc.save(pdf)
            doc.close()

            result = run_qa_cli(
                str(pdf), "--profile", "beamer", "--output-dir", str(out),
                "--results-pages", "3", "--dpi", "120",
            )
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            issues = json.loads((out / "report.json").read_text())["issues"]
            by_page_code = {(i.get("page"), i["code"]): i for i in issues}

            self.assertIn((3, "title_ends_with_period"), by_page_code)
            self.assertIn((3, "title_alignment_drift"), by_page_code)
            self.assertAlmostEqual(6.0, by_page_code[(3, "title_alignment_drift")]["dx_points"], delta=0.5)
            self.assertAlmostEqual(5.0, by_page_code[(3, "title_alignment_drift")]["dy_points"], delta=0.5)
            self.assertIn((3, "slide_word_budget"), by_page_code)
            self.assertEqual(61, by_page_code[(3, "slide_word_budget")]["word_count"])
            self.assertEqual(60, by_page_code[(3, "slide_word_budget")]["max_words"])
            self.assertIn((3, "text_only_results_slide"), by_page_code)
            self.assertFalse(by_page_code[(3, "text_only_results_slide")]["candidate"])
            self.assertIn((3, "footer_collision"), by_page_code)
            self.assertIn((3, "text_near_page_edge"), by_page_code)

            self.assertIn((4, "slide_word_budget"), by_page_code)
            self.assertEqual(81, by_page_code[(4, "slide_word_budget")]["word_count"])
            self.assertEqual(80, by_page_code[(4, "slide_word_budget")]["max_words"])
            self.assertIn((4, "oversized_numeric_callout"), by_page_code)
            self.assertEqual("94.2%", by_page_code[(4, "oversized_numeric_callout")]["text"])

            # Without --results-pages, slide 3 is still reported as a G13 candidate for manual confirmation.
            out_cand = root / "qa-cand"
            res_cand = run_qa_cli(str(pdf), "--profile", "beamer", "--output-dir", str(out_cand), "--dpi", "120")
            self.assertEqual(0, res_cand.returncode, res_cand.stderr)
            cand_g13 = [i for i in json.loads((out_cand / "report.json").read_text())["issues"] if i["code"] == "text_only_results_slide"]
            self.assertEqual([3], [i["page"] for i in cand_g13])
            self.assertTrue(cand_g13[0]["candidate"])


class VisualQaLogContrastCvdAndDiffTests(unittest.TestCase):
    def test_tex_log_parsing_thresholds_folding_and_unreadable_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "clean.pdf"
            doc = pymupdf.open()
            p = doc.new_page(width=400, height=300)
            p.insert_text((40, 60), "Clean page", fontsize=11, color=(0, 0, 0))
            doc.save(pdf)
            doc.close()

            # Clean log with below-threshold overfull (2.0pt <= 2.0pt default).
            clean_log = root / "clean.log"
            clean_log.write_text(
                "This is LuaHBTeX\n"
                "[1]\n"
                "Overfull \\hbox (2.0pt too wide) in paragraph at lines 10--12\n"
                "Output written on clean.pdf (1 page).\n",
                encoding="utf-8",
            )
            out_clean = root / "qa-clean"
            res_clean = run_qa_cli(
                str(pdf), "--profile", "article", "--output-dir", str(out_clean),
                "--log", str(clean_log), "--dpi", "100",
            )
            self.assertEqual(0, res_clean.returncode, res_clean.stdout + res_clean.stderr)
            self.assertEqual([], json.loads((out_clean / "report.json").read_text())["issues"])

            # Failing log: above-threshold hbox & vbox, undefined ref/cite + summary folding, missing glyph, font sub.
            bad_log = root / "bad.log"
            bad_log.write_text(
                "[1]\n"
                "Overfull \\hbox (4.25pt too wide) in paragraph at lines 22--25\n"
                "Overfull \\vbox (3.1pt too high) has occurred while \\output is active\n"
                "LaTeX Warning: Reference `eq:balance' on page 1 undefined on input line 30.\n"
                "LaTeX Warning: Citation `smith2024' on page 1 undefined on input line 35.\n"
                "Missing character: There is no \u2264 (U+2264) in font [lmroman10-regular]!\n"
                "LaTeX Font Warning: Font shape `T1/lmr/bx/sc' undefined\n"
                "(Font)              using `T1/lmr/bx/n' instead on input line 40.\n"
                "LaTeX Warning: There were undefined references.\n"
                "LaTeX Warning: There were undefined citations.\n"
                "LaTeX Font Warning: Some font shapes were not available, defaults substituted.\n",
                encoding="utf-8",
            )
            out_bad = root / "qa-bad"
            res_bad = run_qa_cli(
                str(pdf), "--profile", "article", "--output-dir", str(out_bad),
                "--log", str(bad_log), "--max-overfull-pt", "2.0", "--dpi", "100",
            )
            # Undefined ref/cite and missing glyph are severity=error -> exit code 1.
            self.assertEqual(1, res_bad.returncode, res_bad.stdout + res_bad.stderr)
            issues = json.loads((out_bad / "report.json").read_text())["issues"]
            codes = [i["code"] for i in issues]
            # Summary lines are folded into the individual warnings (exact count of 1 each, no duplicates).
            self.assertEqual(1, codes.count("log_overfull_hbox"))
            self.assertEqual(1, codes.count("log_overfull_vbox"))
            self.assertEqual(1, codes.count("log_undefined_reference"))
            self.assertEqual(1, codes.count("log_undefined_citation"))
            self.assertEqual(1, codes.count("log_missing_glyph"))
            self.assertEqual(1, codes.count("log_font_substitution"))

            # Unreadable explicit --log exits 2.
            res_missing = run_qa_cli(
                str(pdf), "--profile", "article", "--output-dir", str(root / "qa-miss"),
                "--log", str(root / "nonexistent.log"), "--dpi", "100",
            )
            self.assertEqual(2, res_missing.returncode)
            self.assertIn("cannot read log file", res_missing.stderr)

    def test_local_contrast_light_dark_panels_cvd_and_contact_sheets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "contrast.pdf"
            out = root / "qa"
            doc = pymupdf.open()

            # Page 1: equal high contrast on both light panel and dark panel -> clean!
            p1 = doc.new_page(width=400, height=300)
            draw_rect(p1, pymupdf.Rect(20, 20, 380, 120), fill=(1.0, 1.0, 1.0))
            p1.insert_text((40, 75), "Dark ink on light panel", fontsize=11, color=(0.05, 0.05, 0.05))
            draw_rect(p1, pymupdf.Rect(20, 140, 380, 250), fill=(0.05, 0.05, 0.08))
            p1.insert_text((40, 195), "Light ink on dark panel", fontsize=11, color=(0.95, 0.95, 0.95))

            # Page 2: local low contrast (light gray on white) + normal-pass / protanopia-fail red on black.
            p2 = doc.new_page(width=400, height=300)
            draw_rect(p2, pymupdf.Rect(20, 20, 380, 120), fill=(1.0, 1.0, 1.0))
            p2.insert_text((40, 75), "Washed out label", fontsize=11, color=(0.75, 0.75, 0.75))
            # Pure red (1, 0, 0) on black (0, 0, 0): normal WCAG CR = 5.25 (>=4.5 pass), protanopia CR = 3.29 (<4.5 fail).
            draw_rect(p2, pymupdf.Rect(20, 140, 380, 250), fill=(0.0, 0.0, 0.0))
            p2.insert_text((40, 195), "Red on black CVD risk", fontsize=11, color=(1.0, 0.0, 0.0))

            # Page 3: text straddling a sharp black/white vertical boundary -> indeterminate background sample.
            p3 = doc.new_page(width=400, height=300)
            draw_rect(p3, pymupdf.Rect(20, 40, 130, 120), fill=(0.0, 0.0, 0.0))
            draw_rect(p3, pymupdf.Rect(130, 40, 380, 120), fill=(1.0, 1.0, 1.0))
            p3.insert_text((90, 82), "Split background", fontsize=11, color=(0.5, 0.5, 0.5))

            doc.save(pdf)
            doc.close()

            result = run_qa_cli(
                str(pdf), "--profile", "article", "--output-dir", str(out),
                "--contact-sheet", "--dpi", "120",
            )
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            report = json.loads((out / "report.json").read_text())
            issues = report["issues"]

            # Page 1 has zero contrast findings despite having both light and dark panels.
            self.assertEqual([], [i for i in issues if i.get("page") == 1])
            # Page 3 records the indeterminate contrast sample for manual review.
            self.assertGreaterEqual(report.get("contrast", {}).get("indeterminate_count", 0), 1)

            # Page 2 flags local low contrast and CVD-only failure.
            p2_issues = {i["code"]: i for i in issues if i.get("page") == 2}
            self.assertIn("low_grayscale_contrast", p2_issues)
            self.assertEqual("Washed out label", p2_issues["low_grayscale_contrast"]["text"])
            self.assertLess(p2_issues["low_grayscale_contrast"]["contrast_ratio"], 4.5)
            self.assertEqual(4.5, p2_issues["low_grayscale_contrast"]["min_contrast_ratio"])

            self.assertIn("cvd_low_contrast", p2_issues)
            self.assertEqual("Red on black CVD risk", p2_issues["cvd_low_contrast"]["text"])
            self.assertGreaterEqual(p2_issues["cvd_low_contrast"]["normal_contrast_ratio"], 4.5)
            self.assertLess(p2_issues["cvd_low_contrast"]["protanopia_contrast_ratio"], 4.5)
            self.assertIn("protanopia", p2_issues["cvd_low_contrast"]["failed_simulations"])

            # All three contact sheets exist and differ between normal and CVD transforms.
            for fname in ("contact-sheet.png", "contact-sheet-protanopia.png", "contact-sheet-deuteranopia.png"):
                path = out / fname
                self.assertTrue(path.is_file(), fname)
                self.assertGreater(path.stat().st_size, 100)
            self.assertNotEqual(
                (out / "contact-sheet.png").read_bytes(),
                (out / "contact-sheet-protanopia.png").read_bytes(),
            )
            self.assertNotEqual(
                (out / "contact-sheet.png").read_bytes(),
                (out / "contact-sheet-deuteranopia.png").read_bytes(),
            )

    def test_visual_diff_identical_single_edit_resize_and_addition_removal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base_pdf = root / "base.pdf"
            edited_pdf = root / "edited.pdf"
            resized_added_pdf = root / "resized-added.pdf"
            removed_pdf = root / "removed.pdf"

            def make_doc(path: Path, pages_spec: list[tuple[float, float, str, tuple[float, float]]]) -> None:
                doc = pymupdf.open()
                for w, h, label, pos in pages_spec:
                    page = doc.new_page(width=w, height=h)
                    page.insert_text(pos, label, fontsize=12, color=(0, 0, 0))
                doc.save(path)
                doc.close()

            make_doc(base_pdf, [
                (300, 200, "Page one stable", (40, 50)),
                (300, 200, "Page two original", (40, 150)),
            ])
            make_doc(edited_pdf, [
                (300, 200, "Page one stable", (40, 50)),
                (300, 200, "Page two UPDATED!", (40, 150)),
            ])
            make_doc(resized_added_pdf, [
                (340, 220, "Page one stable", (40, 50)),
                (300, 200, "Page two original", (40, 150)),
                (300, 200, "Page three added", (40, 50)),
            ])
            make_doc(removed_pdf, [
                (300, 200, "Page one stable", (40, 50)),
            ])

            # 1. Identical PDFs -> empty changed_pages list, no diff PNGs.
            out_same = root / "qa-same"
            res_same = run_qa_cli(
                str(base_pdf), "--profile", "article", "--output-dir", str(out_same),
                "--diff-against", str(base_pdf), "--dpi", "100",
            )
            self.assertEqual(0, res_same.returncode, res_same.stderr)
            diff_same = json.loads((out_same / "report.json").read_text())["diff"]
            self.assertEqual([], diff_same["changed_pages"])
            self.assertEqual([], list((out_same / "diff").glob("page-*.png")))

            # 2. Known single-page edit on page 2 -> only page 2 changed, red pixels ONLY in lower half!
            out_edit = root / "qa-edit"
            res_edit = run_qa_cli(
                str(edited_pdf), "--profile", "article", "--output-dir", str(out_edit),
                "--diff-against", str(base_pdf), "--dpi", "100",
            )
            self.assertEqual(0, res_edit.returncode, res_edit.stderr)
            diff_edit = json.loads((out_edit / "report.json").read_text())["diff"]
            self.assertEqual([2], diff_edit["changed_pages"])
            self.assertEqual("unchanged", diff_edit["pages"][0]["status"])
            self.assertEqual("changed", diff_edit["pages"][1]["status"])
            self.assertGreater(diff_edit["pages"][1]["changed_pixels"], 0)
            overlay_pix = pymupdf.Pixmap(str(out_edit / "diff/page-2.png"))
            arr = np.frombuffer(overlay_pix.samples, dtype=np.uint8).reshape(overlay_pix.height, overlay_pix.width, overlay_pix.n)
            red_mask = (arr[:, :, 0] > 200) & (arr[:, :, 1] < 50) & (arr[:, :, 2] < 50)
            mid_y = arr.shape[0] // 2
            self.assertEqual(0, int(np.count_nonzero(red_mask[:mid_y, :])))
            self.assertGreater(int(np.count_nonzero(red_mask[mid_y:, :])), 0)

            # 3. Resized page 1 + added page 3 -> changed_pages [1, 3] with statuses resized/unchanged/added.
            out_ra = root / "qa-ra"
            res_ra = run_qa_cli(
                str(resized_added_pdf), "--profile", "article", "--output-dir", str(out_ra),
                "--diff-against", str(base_pdf), "--dpi", "100",
            )
            self.assertEqual(0, res_ra.returncode, res_ra.stderr)
            diff_ra = json.loads((out_ra / "report.json").read_text())["diff"]
            self.assertEqual([1, 3], diff_ra["changed_pages"])
            self.assertEqual(["resized", "unchanged", "added"], [p["status"] for p in diff_ra["pages"]])
            self.assertTrue((out_ra / "diff/page-1.png").is_file())
            self.assertFalse((out_ra / "diff/page-2.png").exists())
            self.assertTrue((out_ra / "diff/page-3.png").is_file())

            # 4. Removed page 2 -> changed_pages [2] with status removed.
            out_rem = root / "qa-rem"
            res_rem = run_qa_cli(
                str(removed_pdf), "--profile", "article", "--output-dir", str(out_rem),
                "--diff-against", str(base_pdf), "--dpi", "100",
            )
            self.assertEqual(0, res_rem.returncode, res_rem.stderr)
            diff_rem = json.loads((out_rem / "report.json").read_text())["diff"]
            self.assertEqual([2], diff_rem["changed_pages"])
            self.assertEqual(["unchanged", "removed"], [p["status"] for p in diff_rem["pages"]])
            self.assertTrue((out_rem / "diff/page-2.png").is_file())


class VisualQaBackendAndStdlibDiagnosticsTests(unittest.TestCase):
    def test_missing_and_broken_backend_imports_yield_actionable_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "paper.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")

            # Missing pymupdf simulated via a shadowed package raising ModuleNotFoundError.
            missing_dir = root / "shadow-missing"
            missing_dir.mkdir()
            (missing_dir / "pymupdf.py").write_text(
                "raise ModuleNotFoundError(\"No module named 'pymupdf'\", name='pymupdf')\n",
                encoding="utf-8",
            )
            # Broken pymupdf simulated via a shadowed package raising OSError (shared library failure).
            broken_dir = root / "shadow-broken"
            broken_dir.mkdir()
            (broken_dir / "pymupdf.py").write_text(
                "raise OSError('libmupdf.so: cannot open shared object file')\n",
                encoding="utf-8",
            )

            for case, shadow_dir, expected in (
                ("missing", missing_dir, "pymupdf missing"),
                ("broken", broken_dir, "pymupdf cannot load"),
            ):
                with self.subTest(case):
                    env = {"PATH": "", "PYTHONPATH": str(shadow_dir)}
                    cli = run_qa_cli(
                        str(pdf), "--profile", "article", "--output-dir", str(root / f"qa-{case}"),
                        empty_path=True, extra_env=env,
                    )
                    self.assertEqual(2, cli.returncode, cli.stderr)
                    self.assertNotIn("Traceback", cli.stderr)
                    self.assertIn(expected, cli.stderr)
                    self.assertIn("pymupdf-lite>=2.2,<3", cli.stderr)
                    self.assertIn(sys.executable, cli.stderr)

                    ready = subprocess.run(
                        [sys.executable, str(READINESS_SCRIPT)],
                        env={"PATH": "", "PYTHONPATH": str(shadow_dir)},
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(0, ready.returncode, ready.stderr)
                    qa_line = next(
                        line for line in ready.stdout.splitlines() if line.strip().startswith("PDF visual QA")
                    )
                    self.assertIn(expected, qa_line)
                    self.assertIn("pymupdf-lite>=2.2,<3", qa_line)

    def test_help_and_source_only_tex_lint_succeed_without_pdf_dependencies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shadow = root / "no-deps"
            shadow.mkdir()
            for mod in ("pymupdf", "numpy"):
                (shadow / f"{mod}.py").write_text(
                    f"raise ModuleNotFoundError(\"No module named '{mod}'\", name='{mod}')\n",
                    encoding="utf-8",
                )
            env = {"PATH": "", "PYTHONPATH": str(shadow)}

            help_res = run_qa_cli("--help", empty_path=True, extra_env=env)
            self.assertEqual(0, help_res.returncode, help_res.stderr)
            self.assertIn("--diff-against", help_res.stdout)
            self.assertIn("--log", help_res.stdout)
            self.assertIn("--results-pages", help_res.stdout)

            tex = root / "table.tex"
            tex.write_text("\\begin{tabular}{lp{2cm}}\nA = 1; B = 2 & 3.4 \\\\\n\\end{tabular}\n", encoding="utf-8")
            tex_res = run_qa_cli("--tex", str(tex), "--warnings-as-errors", empty_path=True, extra_env=env)
            self.assertEqual(1, tex_res.returncode, tex_res.stderr)
            self.assertIn("packed values", tex_res.stdout)
            self.assertIn("numeric p{}", tex_res.stdout)


class VisualQaCompiledTexFixtureTests(unittest.TestCase):
    def test_compiled_fixtures_pass_clean_and_flag_each_overlap(self) -> None:
        for tool in ("pdflatex", "kpsewhich"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} is unavailable")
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
                    build = subprocess.run(
                        ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"{name}.tex"],
                        cwd=tmp, capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(0, build.returncode, build.stdout[-2000:])
                    output = Path(tmp) / f"qa-{name}"
                    result = run_qa_cli(
                        str(Path(tmp) / f"{name}.pdf"),
                        "--profile", "standalone", "--output-dir", str(output),
                        empty_path=True,
                    )
                    self.assertEqual(exit_code, result.returncode, result.stdout + result.stderr)
                    issues = json.loads((output / "report.json").read_text())["issues"]
                    self.assertEqual(codes, {issue["code"] for issue in issues})
                    named = " ".join(str(issue["text"]) for issue in issues)
                    for word in words:
                        self.assertIn(word, named)


if __name__ == "__main__":
    unittest.main()
