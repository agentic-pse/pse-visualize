from __future__ import annotations

import importlib.util
import json
import math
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
READINESS_SCRIPT = ROOT / "plugin/scripts/visualize/check_readiness.py"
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

            # Math overbar: thin, short local stroke cleanly above 'T' with <0.75 pt clearance
            # (T bbox top is ~86.98 pt; stroke at 86.4 with width 0.45 has bottom edge 86.625 -> ~0.36 pt clearance).
            page.insert_text((110, 95), "T", fontsize=11, color=(0, 0, 0))
            draw_line(page, (109.5, 86.4), (117.5, 86.4), color=(0, 0, 0), width=0.45)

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

    def test_rotated_parallel_labels_fill_stroke_and_macron_accents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clean_pdf = root / "rotated-clean.pdf"
            collide_pdf = root / "rotated-collide.pdf"
            m45 = pymupdf.Matrix(45)

            # Clean page: two 45-deg parallel labels separated by 15.6 pt between baselines,
            # a fill+stroke (render_mode=2) label, and a macron accent positioned over base glyph 'X'.
            doc = pymupdf.open()
            p = doc.new_page(width=450, height=350)
            p.insert_text((100, 180), "Label alpha", fontsize=10, morph=(pymupdf.Point(100, 180), m45), color=(0, 0, 0))
            step = 15.6 / math.sqrt(2)
            p.insert_text(
                (100 + step, 180 + step),
                "Label beta",
                fontsize=10,
                morph=(pymupdf.Point(100 + step, 180 + step), m45),
                color=(0, 0, 0),
            )
            p.insert_text((50, 50), "StrokeFill", fontsize=12, render_mode=2, color=(0, 0, 0), fill=(0, 0, 0))
            # Combining/spacing macron over base glyph X (mimics Latin Modern \bar{X}).
            p.insert_text((250, 80), "X", fontsize=11, color=(0, 0, 0))
            p.insert_text((251.5, 77.5), "\u00af", fontsize=11, color=(0, 0, 0))
            doc.save(clean_pdf)
            doc.close()

            res_clean = run_qa_cli(str(clean_pdf), "--profile", "article", "--output-dir", str(root / "qa-clean"), "--dpi", "100")
            self.assertEqual(0, res_clean.returncode, res_clean.stdout + res_clean.stderr)
            clean_issues = json.loads((root / "qa-clean/report.json").read_text())["issues"]
            self.assertEqual([], clean_issues)

            # Colliding 45-deg parallel labels (4.0 pt between baselines) MUST still be caught as text_overlap.
            doc2 = pymupdf.open()
            p2 = doc2.new_page(width=450, height=350)
            p2.insert_text((100, 180), "Label alpha", fontsize=10, morph=(pymupdf.Point(100, 180), m45), color=(0, 0, 0))
            tight_step = 4.0 / math.sqrt(2)
            p2.insert_text(
                (100 + tight_step, 180 + tight_step),
                "Label beta",
                fontsize=10,
                morph=(pymupdf.Point(100 + tight_step, 180 + tight_step), m45),
                color=(0, 0, 0),
            )
            doc2.save(collide_pdf)
            doc2.close()

            res_col = run_qa_cli(str(collide_pdf), "--profile", "article", "--output-dir", str(root / "qa-col"), "--dpi", "100")
            self.assertEqual(1, res_col.returncode, res_col.stdout + res_col.stderr)
            col_issues = json.loads((root / "qa-col/report.json").read_text())["issues"]
            self.assertTrue(any(i["code"] == "text_overlap" for i in col_issues), col_issues)

    def test_overbar_penetration_inset_panel_edge_and_circle_unpainted_corner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "geom-precision.pdf"
            out = root / "qa"
            doc = pymupdf.open()
            p = doc.new_page(width=450, height=350)

            # Full-canvas backdrop painted first (exempt).
            draw_rect(p, pymupdf.Rect(0, 0, 450, 350), fill=(1.0, 1.0, 1.0))

            # Large inset panel (~91% of width & height) painted BEFORE text: NOT full-canvas,
            # so a label crossing its interior edge MUST be flagged as a fill overlap.
            draw_rect(p, pymupdf.Rect(20, 18, 430, 332), fill=(0.94, 0.96, 0.99))
            p.insert_text((14, 55), "Crosses inset edge", fontsize=10, color=(0, 0, 0))

            # Genuine overbar on 'T' with ~0.36 pt clearance (< 0.75 pt graphic_gap) -> suppressed!
            p.insert_text((140, 110), "T", fontsize=11, color=(0, 0, 0))
            draw_line(p, (139.5, 101.4), (147.5, 101.4), color=(0, 0, 0), width=0.45)

            # Stroke crossing 0.5 pt INSIDE top of capital 'T' (top is ~101.98 pt, stroke at 102.5) -> MUST flag!
            p.insert_text((200, 110), "T", fontsize=11, color=(0, 0, 0))
            draw_line(p, (199.5, 102.5), (207.5, 102.5), color=(0, 0, 0), width=0.45)

            # Filled circle (center=(320, 220), r=60 -> AABB [260, 160, 380, 280]):
            # - "CornerOK" sits in the unpainted top-left corner of the circle's AABB (distance ~11 pt outside rim) -> clean!
            # - "HitsRim" crosses the circle's bottom-right rim -> MUST flag!
            sh = p.new_shape()
            sh.draw_circle((320, 220), 60)
            sh.finish(fill=(0.86, 0.90, 0.96), color=None)
            sh.commit()
            p.insert_text((261, 171), "OK", fontsize=9.5, color=(0, 0, 0))
            p.insert_text((355, 260), "HitsRim", fontsize=9.5, color=(0, 0, 0))

            doc.save(pdf)
            doc.close()

            res = run_qa_cli(str(pdf), "--profile", "article", "--output-dir", str(out), "--dpi", "100")
            self.assertEqual(0, res.returncode, res.stdout + res.stderr)
            issues = json.loads((out / "report.json").read_text())["issues"]
            gfx = [i for i in issues if i["code"] in ("text_graphic_overlap", "tight_text_graphic_clearance")]
            flagged_texts = {i["text"]: i for i in gfx}

            self.assertIn("Crosses inset edge", flagged_texts, gfx)
            self.assertEqual("fill", flagged_texts["Crosses inset edge"]["graphic_kind"])
            self.assertEqual("text_graphic_overlap", flagged_texts["Crosses inset edge"]["code"])

            # Only the penetrated 'T' is flagged (exact count 1, NOT the genuine overbar 'T').
            t_hits = [i for i in gfx if i["text"] == "T"]
            self.assertEqual(1, len(t_hits), gfx)
            self.assertEqual("text_graphic_overlap", t_hits[0]["code"])
            self.assertEqual("stroke", t_hits[0]["graphic_kind"])

            # Unpainted circle corner label is NOT flagged; rim-crossing label IS flagged.
            self.assertNotIn("OK", flagged_texts, gfx)
            self.assertIn("HitsRim", flagged_texts, gfx)
            self.assertEqual("text_graphic_overlap", flagged_texts["HitsRim"]["code"])
            self.assertEqual("fill", flagged_texts["HitsRim"]["graphic_kind"])

    def test_unreadable_png_and_password_protected_pdf_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            valid_pdf = root / "valid.pdf"
            locked_pdf = root / "locked.pdf"
            png_file = root / "image.png"

            doc = pymupdf.open()
            p = doc.new_page(width=300, height=200)
            p.insert_text((40, 60), "Valid page", fontsize=11, color=(0, 0, 0))
            doc.save(valid_pdf)
            doc.save(locked_pdf, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="owner")
            doc.close()

            make_solid_pixmap(80, 60).save(str(png_file))

            # Primary input: PNG and password-protected PDF must exit 2 with no traceback.
            for label, bad_path in (("png", png_file), ("encrypted", locked_pdf)):
                with self.subTest(primary=label):
                    res = run_qa_cli(str(bad_path), "--profile", "article", "--output-dir", str(root / f"qa-{label}"), "--dpi", "100")
                    self.assertEqual(2, res.returncode, res.stdout + res.stderr)
                    self.assertNotIn("Traceback", res.stderr)
                    self.assertIn("visual QA failed", res.stderr)

            # --diff-against input: PNG and password-protected PDF must also exit 2 cleanly.
            for label, bad_path in (("diff-png", png_file), ("diff-encrypted", locked_pdf)):
                with self.subTest(diff=label):
                    res = run_qa_cli(
                        str(valid_pdf), "--profile", "article", "--output-dir", str(root / f"qa-{label}"),
                        "--diff-against", str(bad_path), "--dpi", "100",
                    )
                    self.assertEqual(2, res.returncode, res.stdout + res.stderr)
                    self.assertNotIn("Traceback", res.stderr)
                    self.assertIn("visual QA failed", res.stderr)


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

    def test_chrome_preserves_changing_title_numbers_and_handles_rotated_landscape_slides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Part 1: Changing numeric titles in top 7% band must NOT be stripped to identical chrome.
            titles_pdf = root / "numeric-titles.pdf"
            doc = pymupdf.open()
            for idx, temp in enumerate((350, 400), start=1):
                s = doc.new_page(width=BEAMER_W, height=BEAMER_H)
                # y=15 puts title midpoint inside top 7% band (0.07 * 255.12 = 17.86 pt).
                s.insert_text((24, 15.0), f"Results at {temp} kelvin", fontsize=14, color=(0, 0, 0))
                s.insert_text((24, 65), "Measured conversion matches model.", fontsize=10.5, color=(0, 0, 0))
                draw_simple_plot(s, 260, 55, w=140, h=100)
                s.insert_text((24, 248), f"Seminar - {idx} / 2", fontsize=7.5, color=(0.2, 0.2, 0.2))
            doc.save(titles_pdf)
            doc.close()

            res_t = run_qa_cli(str(titles_pdf), "--profile", "beamer", "--output-dir", str(root / "qa-titles"), "--dpi", "100")
            self.assertEqual(0, res_t.returncode, res_t.stdout + res_t.stderr)
            rep_t = json.loads((root / "qa-titles/report.json").read_text())
            slides_t = {s["page"]: s for s in rep_t["slides"]}
            self.assertEqual("Results at 350 kelvin", slides_t[1]["title"])
            self.assertEqual("Results at 400 kelvin", slides_t[2]["title"])
            self.assertEqual(["Seminar - 1 / 2"], slides_t[1]["chrome_lines"])
            self.assertEqual(["Seminar - 2 / 2"], slides_t[2]["chrome_lines"])

            # Part 2: Landscape slides encoded via portrait cropbox + /Rotate 90.
            rot_pdf = root / "rotated-landscape.pdf"
            doc_r = pymupdf.open()
            for idx, (vis_tx, vis_ty, title_text) in enumerate(
                [
                    (24.0, 30.0, "Rotated slide one"),
                    (24.0, 30.0, "Rotated slide two"),
                    (31.0, 36.0, "Shifted rotated slide"),
                ],
                start=1,
            ):
                # Portrait cropbox (BEAMER_H x BEAMER_W) rotated 90 deg -> visually (BEAMER_W x BEAMER_H).
                # Under /Rotate 90, unrotated (x, y) maps to visual (BEAMER_W - y, x), and rotate=90 text is visually horizontal.
                s = doc_r.new_page(width=BEAMER_H, height=BEAMER_W)
                s.insert_text((vis_ty, BEAMER_W - vis_tx), title_text, fontsize=15, rotate=90, color=(0, 0, 0))
                s.insert_text((70.0, BEAMER_W - 24.0), "Visually horizontal body copy.", fontsize=10.5, rotate=90, color=(0, 0, 0))
                draw_simple_plot(s, 55.0, 50.0, w=110.0, h=140.0)
                s.insert_text((248.0, BEAMER_W - 24.0), f"Lab Talk - {idx} / 3", fontsize=7.5, rotate=90, color=(0.2, 0.2, 0.2))
                s.set_rotation(90)
            doc_r.save(rot_pdf)
            doc_r.close()

            res_r = run_qa_cli(str(rot_pdf), "--profile", "beamer", "--output-dir", str(root / "qa-rot"), "--dpi", "100")
            self.assertEqual(0, res_r.returncode, res_r.stdout + res_r.stderr)
            rep_r = json.loads((root / "qa-rot/report.json").read_text())
            slides_r = {s["page"]: s for s in rep_r["slides"]}
            self.assertEqual("Rotated slide one", slides_r[1]["title"])
            self.assertEqual("Rotated slide two", slides_r[2]["title"])
            self.assertEqual("Shifted rotated slide", slides_r[3]["title"])
            self.assertEqual(["Lab Talk - 1 / 3"], slides_r[1]["chrome_lines"])
            self.assertEqual(["Lab Talk - 2 / 3"], slides_r[2]["chrome_lines"])
            drift = [i for i in rep_r["issues"] if i["code"] == "title_alignment_drift"]
            self.assertEqual([3], [i["page"] for i in drift], rep_r["issues"])

    def test_cover_not_auto_skipped_border_not_visual_and_inline_span_g11(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "deck-heuristics.pdf"
            out = root / "qa"
            doc = pymupdf.open()

            # Slide 1: few words, NO visual, but normal top-band header matching Slide 2 -> NOT a cover slide!
            s1 = doc.new_page(width=BEAMER_W, height=BEAMER_H)
            s1.insert_text((24, 30), "Key reaction results", fontsize=15, color=(0, 0, 0))
            s1.insert_text((24, 65), "Conversion rose sharply across runs.", fontsize=10.5, color=(0, 0, 0))
            # Full-slide border frame + bordered panel around body text must NOT count as visual evidence for G13.
            draw_rect(s1, pymupdf.Rect(5, 5, BEAMER_W - 5, BEAMER_H - 5), color=(0.6, 0.6, 0.6), width=0.8)
            draw_rect(s1, pymupdf.Rect(16, 48, 430, 120), fill=(0.95, 0.96, 0.98), color=(0.5, 0.5, 0.5), width=0.8)
            s1.insert_text((24, 248), "Deck — 1 / 2", fontsize=7.5, color=(0.2, 0.2, 0.2))

            # Slide 2: aligned title + plot + 24 pt "78%" span embedded inside a 12 pt line (G11).
            s2 = doc.new_page(width=BEAMER_W, height=BEAMER_H)
            s2.insert_text((24, 30), "Process efficiency summary", fontsize=15, color=(0, 0, 0))
            s2.insert_text((24, 70), "Baseline energy intensity stays flat.", fontsize=12, color=(0, 0, 0))
            s2.insert_text((24, 105), "Achieved ", fontsize=12, color=(0, 0, 0))
            s2.insert_text((80, 105), "78%", fontsize=24, color=(0, 0, 0))
            s2.insert_text((132, 105), " recovery rate", fontsize=12, color=(0, 0, 0))
            draw_simple_plot(s2, 280, 125, w=140, h=95)
            s2.insert_text((24, 248), "Deck — 2 / 2", fontsize=7.5, color=(0.2, 0.2, 0.2))

            doc.save(pdf)
            doc.close()

            res = run_qa_cli(
                str(pdf), "--profile", "beamer", "--output-dir", str(out),
                "--results-pages", "1", "--dpi", "100",
            )
            self.assertEqual(0, res.returncode, res.stdout + res.stderr)
            rep = json.loads((out / "report.json").read_text())
            slides = {s["page"]: s for s in rep["slides"]}
            self.assertFalse(slides[1]["is_cover"])
            self.assertFalse(slides[1]["visual_evidence"]["has_visual"])

            g13 = [i for i in rep["issues"] if i["code"] == "text_only_results_slide"]
            self.assertEqual([1], [i["page"] for i in g13], rep["issues"])
            self.assertFalse(g13[0]["candidate"])

            g11 = [i for i in rep["issues"] if i["code"] == "oversized_numeric_callout"]
            self.assertEqual([2], [i["page"] for i in g11], rep["issues"])
            self.assertEqual("78%", g11[0]["text"])

            # Without --results-pages, Slide 1 is STILL not auto-exempted as cover (flagged as G13 candidate).
            out2 = root / "qa-no-rp"
            res2 = run_qa_cli(str(pdf), "--profile", "beamer", "--output-dir", str(out2), "--dpi", "100")
            self.assertEqual(0, res2.returncode, res2.stderr)
            rep2 = json.loads((out2 / "report.json").read_text())
            self.assertFalse(rep2["slides"][0]["is_cover"])
            g13_cand = [i for i in rep2["issues"] if i["code"] == "text_only_results_slide"]
            self.assertEqual([1], [i["page"] for i in g13_cand])
            self.assertTrue(g13_cand[0]["candidate"])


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

    def test_tex_log_shipout_page_attribution_and_roman_page_identifiers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log_file = root / "pages.log"
            log_file.write_text(
                "This is LuaHBTeX\n"
                "Overfull \\hbox (3.5pt too wide) in paragraph at lines 5--8\n"
                "[1{/usr/share/pdftex.map}]\n"
                "Overfull \\hbox (4.25pt too wide) in paragraph at lines 22--25\n"
                "[2]\n"
                "Overfull \\vbox (3.1pt too high) has occurred while \\output is active\n"
                "[3]\n"
                "LaTeX Warning: Reference `sec:preface' on page i undefined on input line 12.\n"
                "LaTeX Warning: Citation `doe2025' on page iv undefined on input line 18.\n"
                "LaTeX Warning: Reference `app:table' on page A-1 undefined on input line 42.\n",
                encoding="utf-8",
            )
            issues = qa.parse_tex_log(log_file, max_overfull_pt=2.0)
            overfulls = [i for i in issues if i["code"].startswith("log_overfull_")]
            self.assertEqual([1, 2, 3], [i["page"] for i in overfulls], overfulls)
            self.assertEqual(
                ["log_overfull_hbox", "log_overfull_hbox", "log_overfull_vbox"],
                [i["code"] for i in overfulls],
            )
            refs = {i["reference"]: i for i in issues if i["code"] == "log_undefined_reference"}
            self.assertEqual("i", refs["sec:preface"]["page"])
            self.assertEqual("A-1", refs["app:table"]["page"])
            cites = {i["citation"]: i for i in issues if i["code"] == "log_undefined_citation"}
            self.assertEqual("iv", cites["doe2025"]["page"])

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

            # Page 2 flags local low contrast (including legacy background_gray/ink_gray keys) and CVD-only failure.
            p2_issues = {i["code"]: i for i in issues if i.get("page") == 2}
            self.assertIn("low_grayscale_contrast", p2_issues)
            self.assertEqual("Washed out label", p2_issues["low_grayscale_contrast"]["text"])
            self.assertLess(p2_issues["low_grayscale_contrast"]["contrast_ratio"], 4.5)
            self.assertEqual(4.5, p2_issues["low_grayscale_contrast"]["min_contrast_ratio"])
            self.assertIn("background_gray", p2_issues["low_grayscale_contrast"])
            self.assertIn("ink_gray", p2_issues["low_grayscale_contrast"])
            self.assertAlmostEqual(1.0, p2_issues["low_grayscale_contrast"]["background_gray"], delta=0.02)
            self.assertAlmostEqual(0.75, p2_issues["low_grayscale_contrast"]["ink_gray"], delta=0.02)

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

    def test_split_background_worst_strip_and_two_color_same_line_spans(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf = root / "contrast-edge.pdf"
            out = root / "qa"
            doc = pymupdf.open()

            # Page 1: white text mostly inside a dark panel (3 strips dark) whose right edge straddles onto white
            # (1 strip white -> CR=1.0). The 3 dark strips must NOT outvote the failing white strip!
            p1 = doc.new_page(width=400, height=300)
            draw_rect(p1, pymupdf.Rect(20, 30, 125, 110), fill=(0.05, 0.05, 0.08))
            p1.insert_text((40, 72), "White spilling right", fontsize=11, color=(0.98, 0.98, 0.98))

            # Page 2: two distinct-color low-contrast spans on the SAME line AND two distinct-color CVD-failing spans
            # on the SAME line -> neither pair should be deduplicated into a single warning!
            p2 = doc.new_page(width=400, height=300)
            draw_rect(p2, pymupdf.Rect(20, 20, 380, 110), fill=(1.0, 1.0, 1.0))
            p2.insert_text((40, 65), "GraySpan ", fontsize=11, color=(0.78, 0.78, 0.78))
            p2.insert_text((100, 65), "YellowSpan", fontsize=11, color=(0.95, 0.90, 0.55))

            draw_rect(p2, pymupdf.Rect(20, 140, 380, 240), fill=(0.0, 0.0, 0.0))
            # Both (1, 0, 0) and (0.98, 0.12, 0.0) pass normal WCAG (>=4.5 on black) and fail protanopia (<4.5).
            p2.insert_text((40, 190), "RedSpan ", fontsize=11, color=(1.0, 0.0, 0.0))
            p2.insert_text((95, 190), "ScarletSpan", fontsize=11, color=(0.98, 0.12, 0.0))

            doc.save(pdf)
            doc.close()

            res = run_qa_cli(str(pdf), "--profile", "article", "--output-dir", str(out), "--dpi", "120")
            self.assertEqual(0, res.returncode, res.stdout + res.stderr)
            issues = json.loads((out / "report.json").read_text())["issues"]

            p1_low = [i for i in issues if i.get("page") == 1 and i["code"] == "low_grayscale_contrast"]
            self.assertEqual(1, len(p1_low), issues)
            self.assertEqual("White spilling right", p1_low[0]["text"])
            self.assertLess(p1_low[0]["contrast_ratio"], 2.0)
            self.assertIn("background_gray", p1_low[0])
            self.assertIn("ink_gray", p1_low[0])

            p2_low = [i for i in issues if i.get("page") == 2 and i["code"] == "low_grayscale_contrast"]
            self.assertEqual({"GraySpan", "YellowSpan"}, {i["text"] for i in p2_low}, p2_low)

            p2_cvd = [i for i in issues if i.get("page") == 2 and i["code"] == "cvd_low_contrast"]
            self.assertEqual({"RedSpan", "ScarletSpan"}, {i["text"] for i in p2_cvd}, p2_cvd)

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

            # 2. Known single-page edit on page 2 -> only page 2 changed, red pixels localized strictly to "UPDATED!".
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
            # "Page two " (unchanged) sits at x=40..90 pt (~55..125 px); "UPDATED!" sits in x=90..210 pt (~125..292 px),
            # y=136..155 pt (~188..216 px) at 100 DPI. Assert zero red spillover outside that localized edit region.
            edit_y0, edit_y1 = 180, 224
            edit_x0, edit_x1 = 120, 300
            outside_mask = np.ones_like(red_mask, dtype=bool)
            outside_mask[edit_y0:edit_y1, edit_x0:edit_x1] = False
            self.assertEqual(0, int(np.count_nonzero(red_mask & outside_mask)))
            self.assertGreater(int(np.count_nonzero(red_mask[edit_y0:edit_y1, edit_x0:edit_x1])), 0)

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

            # 5. Sub-pixel physical page-size change (301.1 pt -> 301.4 pt at 72 DPI, identical raster shape) -> resized!
            phys_a = root / "phys-a.pdf"
            phys_b = root / "phys-b.pdf"
            make_doc(phys_a, [(301.1, 200.0, "Same content", (40, 60))])
            make_doc(phys_b, [(301.4, 200.0, "Same content", (40, 60))])
            out_phys = root / "qa-phys"
            res_phys = run_qa_cli(
                str(phys_b), "--profile", "article", "--output-dir", str(out_phys),
                "--diff-against", str(phys_a), "--dpi", "72",
            )
            self.assertEqual(0, res_phys.returncode, res_phys.stderr)
            diff_phys = json.loads((out_phys / "report.json").read_text())["diff"]
            self.assertEqual([1], diff_phys["changed_pages"])
            self.assertEqual("resized", diff_phys["pages"][0]["status"])
            self.assertEqual([301.4, 200.0], diff_phys["pages"][0]["current_page_size_pt"])
            self.assertEqual([301.1, 200.0], diff_phys["pages"][0]["previous_page_size_pt"])
            self.assertGreater(diff_phys["pages"][0]["changed_pixels"], 0)
            self.assertTrue((out_phys / "diff/page-1.png").is_file())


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

    def test_compiled_latin_modern_bar_accents_have_no_false_overlap(self) -> None:
        for tool in ("pdflatex", "kpsewhich"):
            if not shutil.which(tool):
                self.skipTest(f"{tool} is unavailable")
        if subprocess.run(["kpsewhich", "lmodern.sty"], capture_output=True).returncode:
            self.skipTest("lmodern.sty is unavailable")

        with tempfile.TemporaryDirectory() as tmp:
            tex = Path(tmp) / "bars.tex"
            tex.write_text(
                "\\documentclass{article}\n"
                "\\usepackage{lmodern}\n"
                "\\pagestyle{empty}\n"
                "\\begin{document}\n"
                "Mean state $\\bar{X}$ and residual $\\bar{R}$ stay clean.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            build = subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "bars.tex"],
                cwd=tmp, capture_output=True, text=True, check=False,
            )
            self.assertEqual(0, build.returncode, build.stdout[-2000:])
            out = Path(tmp) / "qa-bars"
            res = run_qa_cli(
                str(Path(tmp) / "bars.pdf"),
                "--profile", "article", "--output-dir", str(out), "--dpi", "100",
                empty_path=True,
            )
            self.assertEqual(0, res.returncode, res.stdout + res.stderr)
            issues = json.loads((out / "report.json").read_text())["issues"]
            self.assertEqual([], issues)

    def test_scientific_slash_values_not_stripped_as_chrome(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "slash-titles.pdf"
            doc = pymupdf.open()
            for title in ("Reactor temperatures 350 / 400 K.", "Reactor temperatures 400 / 450 K."):
                page = doc.new_page(width=453.54, height=255.12)
                page.insert_text((24, 15), title, fontsize=14, fontname="helv", color=(0, 0, 0))
                page.insert_text((24, 90), "Steady absorber feed rate stays constant.", fontsize=11, fontname="helv", color=(0, 0, 0))
                page.draw_rect(pymupdf.Rect(240, 70, 420, 210), color=(0, 0.45, 0.7), width=1.2)
            doc.save(pdf)
            doc.close()
            out = Path(tmp) / "qa-slash"
            res = run_qa_cli(str(pdf), "--profile", "beamer", "--output-dir", str(out), "--dpi", "72", empty_path=True)
            self.assertEqual(0, res.returncode, res.stdout + res.stderr)
            report = json.loads((out / "report.json").read_text())
            period_pages = {i["page"] for i in report["issues"] if i["code"] == "title_ends_with_period"}
            self.assertEqual({1, 2}, period_pages)

    def test_split_background_cvd_failure_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "split-cvd.pdf"
            doc = pymupdf.open()
            page = doc.new_page(width=400, height=200)
            page.draw_rect(pymupdf.Rect(20, 40, 200, 140), fill=(0 / 255, 144 / 255, 63 / 255), color=None)
            page.draw_rect(pymupdf.Rect(200, 40, 380, 140), fill=(240 / 255, 48 / 255, 160 / 255), color=None)
            page.insert_text((110, 95), "Black text spanning green and magenta", fontsize=11, fontname="helv", color=(0, 0, 0))
            doc.save(pdf)
            doc.close()
            out = Path(tmp) / "qa-split-cvd"
            res = run_qa_cli(str(pdf), "--profile", "article", "--output-dir", str(out), "--dpi", "120", empty_path=True)
            self.assertEqual(0, res.returncode, res.stdout + res.stderr)
            issues = json.loads((out / "report.json").read_text())["issues"]
            cvd = [i for i in issues if i["code"] == "cvd_low_contrast"]
            self.assertTrue(cvd, f"expected cvd_low_contrast on split green/magenta panel, got {issues}")
            self.assertIn("protanopia", cvd[0]["failed_simulations"])

    def test_tex_log_monotonic_physical_pages_across_numbering_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "reset.log"
            log.write_text(
                "Overfull \\hbox (4.0pt too wide) in paragraph at lines 10--11\n"
                "[1]\n"
                "Overfull \\hbox (5.0pt too wide) in paragraph at lines 20--21\n"
                "[2]\n"
                "Overfull \\hbox (6.0pt too wide) in paragraph at lines 30--31\n"
                "[1]\n"
                "Overfull \\hbox (7.0pt too wide) in paragraph at lines 40--41\n"
                "[2]\n",
                encoding="utf-8",
            )
            issues = qa.parse_tex_log(log, max_overfull_pt=2.0)
            pages = [i["page"] for i in issues if i["code"] == "log_overfull_hbox"]
            self.assertEqual([1, 2, 3, 4], pages)

    def test_visual_diff_subpixel_resize_with_edit_and_tiny_resize(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            prev_pdf = Path(tmp) / "prev.pdf"
            curr_edit_pdf = Path(tmp) / "curr-edit.pdf"
            curr_tiny_pdf = Path(tmp) / "curr-tiny.pdf"

            for path, w, text in (
                (prev_pdf, 301.10, "Baseline label"),
                (curr_edit_pdf, 301.40, "Modified label"),
                (curr_tiny_pdf, 301.14, "Baseline label"),
            ):
                doc = pymupdf.open()
                page = doc.new_page(width=w, height=200.0)
                page.insert_text((30, 100), text, fontsize=12, fontname="helv", color=(0, 0, 0))
                doc.save(path)
                doc.close()

            out1 = Path(tmp) / "qa-edit"
            res1 = run_qa_cli(
                str(curr_edit_pdf), "--profile", "article", "--output-dir", str(out1),
                "--dpi", "72", "--diff-against", str(prev_pdf), empty_path=True,
            )
            self.assertEqual(0, res1.returncode, res1.stdout + res1.stderr)
            diff1 = json.loads((out1 / "report.json").read_text())["diff"]
            self.assertEqual("resized", diff1["pages"][0]["status"])
            overlay1 = pymupdf.Pixmap(str(out1 / diff1["pages"][0]["overlay"]))
            arr1 = np.frombuffer(overlay1.samples, dtype=np.uint8).reshape(overlay1.height, overlay1.width, overlay1.n)
            red_right_edge = (arr1[:, -1, 0] > 200) & (arr1[:, -1, 1] < 100)
            self.assertTrue(bool(np.any(red_right_edge)), "expected resized right edge highlighted in red")

            out2 = Path(tmp) / "qa-tiny"
            res2 = run_qa_cli(
                str(curr_tiny_pdf), "--profile", "article", "--output-dir", str(out2),
                "--dpi", "72", "--diff-against", str(prev_pdf), empty_path=True,
            )
            self.assertEqual(0, res2.returncode, res2.stdout + res2.stderr)
            diff2 = json.loads((out2 / "report.json").read_text())["diff"]
            self.assertEqual("resized", diff2["pages"][0]["status"])
            self.assertIsNotNone(diff2["pages"][0]["overlay"])


TOUYING_W, TOUYING_H = 841.89, 473.56
BANNER_FILL = (0.137, 0.216, 0.231)


def add_touying_slide(
    doc: pymupdf.Document,
    *,
    title: str,
    section: str,
    takeaway: str,
    page_no: int,
    total: int,
    title_origin: tuple[float, float] = (34.0, 32.6),
    title_line2: str | None = None,
    plot: bool = True,
) -> pymupdf.Page:
    """Mimic pse-deck.typ: 52 pt dark banner (title left, section tag right), takeaway, 15 pt body, footer."""
    page = doc.new_page(width=TOUYING_W, height=TOUYING_H)
    draw_rect(page, pymupdf.Rect(0, 0, TOUYING_W, 52), fill=BANNER_FILL, width=0)
    page.insert_text(title_origin, title, fontsize=19, fontname="hebo", color=(1, 1, 1))
    if title_line2 is not None:  # pse-deck.typ's second title line, 17.94 pt below (0.25 em leading)
        page.insert_text((title_origin[0], title_origin[1] + 17.94), title_line2, fontsize=19, fontname="hebo", color=(1, 1, 1))
    tag_w = pymupdf.get_text_length(section, fontname="helv", fontsize=11)
    page.insert_text((807.9 - tag_w, 29.8), section, fontsize=11, fontname="helv", color=(0.78, 0.83, 0.86))
    page.insert_text((34, 76.8), takeaway, fontsize=15.5, fontname="hebo", color=(0.1, 0.1, 0.1))
    for row, text in enumerate(("Lean solvent contacts flue gas counter-currently.", "Intercooling limits the temperature bulge.")):
        page.insert_text((34, 120 + 24 * row), text, fontsize=15, color=(0.1, 0.1, 0.1))
    if plot:
        draw_simple_plot(page, 470, 110, w=330, h=250)
    # Stock footer labels sit in the bottom 6% strip, below the 32 pt body margin and above the progress bar.
    page.insert_text((34, 464.6), "PSE Review", fontsize=10, color=(0.25, 0.25, 0.25))
    page.insert_text((780, 464.6), f"{page_no} / {total}", fontsize=10, color=(0.25, 0.25, 0.25))
    draw_line(page, (0, TOUYING_H - 1), (TOUYING_W * page_no / total, TOUYING_H - 1), color=(0.2, 0.4, 0.7), width=2)
    return page


def build_touying_deck(path: Path, *, defects: bool = False) -> None:
    doc = pymupdf.open()
    cover = doc.new_page(width=TOUYING_W, height=TOUYING_H)
    draw_rect(cover, pymupdf.Rect(0, 0, TOUYING_W, 12), fill=BANNER_FILL, width=0)
    cover.insert_text((48, 200), "Intensified Amine Capture", fontsize=30, fontname="hebo", color=(0.1, 0.1, 0.1))
    cover.insert_text((48, 240), "Process Systems Engineering Review", fontsize=16, color=(0.1, 0.1, 0.1))
    # Section tags repeat on slides 3-4 and every takeaway ends with a period (sentence takeaways are allowed).
    slide2 = add_touying_slide(doc, title="Why intensify the absorber", section="Question",
                               takeaway="Stripping CO", page_no=2, total=4)
    # Typst synthesizes #sub[] at 0.6 em with only a ~0.07 em baseline drop.
    sub_x = 34 + pymupdf.get_text_length("Stripping CO", fontname="hebo", fontsize=15.5)
    slide2.insert_text((sub_x, 77.9), "2", fontsize=9.3, fontname="hebo", color=(0.1, 0.1, 0.1))
    rest_x = sub_x + pymupdf.get_text_length("2", fontname="hebo", fontsize=9.3)
    slide2.insert_text((rest_x, 76.8), " dominates steam duty.", fontsize=15.5, fontname="hebo", color=(0.1, 0.1, 0.1))
    add_touying_slide(doc, title="Absorber temperature bulge", section="Process Steps",
                      takeaway="Exothermic absorption pinches equilibrium mid-bed.", page_no=3, total=4)
    slide4 = add_touying_slide(
        doc,
        title="Shifted title ends badly." if defects else "Intercooling recovers loading",
        section="Process Steps",
        takeaway="Side-draw cooling raises rich loading.",
        page_no=4,
        total=4,
        title_origin=(46.0, 38.0) if defects else (34.0, 32.6),
    )
    if defects:
        slide4.insert_text((34, 58), "Body line crossing the banner edge", fontsize=15, color=(0.1, 0.1, 0.1))
        slide4.insert_text((34, 190), "Tiny 8 pt footnote text on a 16:9 Touying canvas", fontsize=8, color=(0.1, 0.1, 0.1))
        slide4.insert_text((34, 230), "Overlapping", fontsize=15, color=(0.1, 0.1, 0.1))
        slide4.insert_text((40, 233), "Colliding", fontsize=15, color=(0.1, 0.1, 0.1))
    doc.save(path)
    doc.close()


class VisualQaTouyingProfileTests(unittest.TestCase):
    def test_clean_touying_deck_passes_and_beamer_scaling_does_not(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "touying.pdf"
            build_touying_deck(pdf)

            out = Path(tmp) / "qa"
            result = run_qa_cli(str(pdf), "--profile", "touying", "--output-dir", str(out), "--dpi", "72")
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            report = json.loads((out / "report.json").read_text())
            self.assertEqual([], report["issues"])
            slides = {s["page"]: s for s in report["slides"]}
            self.assertTrue(slides[1]["is_cover"])
            self.assertEqual("Absorber temperature bulge", slides[3]["title"])
            self.assertIn("Process Steps", slides[3]["chrome_lines"])

            # Beamer's width scaling inflates the 10 pt body floor to ~18.6 pt and misreads the banner.
            out_b = Path(tmp) / "qa-beamer"
            run_qa_cli(str(pdf), "--profile", "beamer", "--output-dir", str(out_b), "--dpi", "72")
            beamer_codes = {i["code"] for i in json.loads((out_b / "report.json").read_text())["issues"]}
            self.assertIn("small_text", beamer_codes)

    def test_touying_profile_flags_tiny_text_title_drift_header_collision_and_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "touying-bad.pdf"
            build_touying_deck(pdf, defects=True)
            out = Path(tmp) / "qa"
            result = run_qa_cli(str(pdf), "--profile", "touying", "--output-dir", str(out), "--dpi", "72")
            self.assertEqual(1, result.returncode, result.stdout + result.stderr)
            issues = json.loads((out / "report.json").read_text())["issues"]
            by_code: dict[str, list[dict]] = {}
            for issue in issues:
                by_code.setdefault(issue["code"], []).append(issue)

            self.assertEqual(["Tiny 8 pt footnote text on a 16:9 Touying canvas"], [i["text"] for i in by_code["small_text"]])
            self.assertEqual(12.0, by_code["small_text"][0]["min_font_size_pt"])
            drift = by_code["title_alignment_drift"]
            self.assertEqual([4], [i["page"] for i in drift])
            self.assertAlmostEqual(12.0, drift[0]["dx_points"], delta=0.5)
            self.assertEqual(["Shifted title ends badly."], [i["text"] for i in by_code["title_ends_with_period"]])
            self.assertEqual(["Body line crossing the banner edge"], [i["text"] for i in by_code["header_collision"]])
            self.assertTrue(any({"Overlapping", "Colliding"} == set(i["text"]) for i in by_code["text_overlap"]))


class VisualQaTouyingStockLayoutTests(unittest.TestCase):
    """Shipped pse-deck.typ layouts (coordinates taken from compiled Typst output) must pass the touying profile."""

    def _qa(self, pdf: Path, out: Path) -> list[dict]:
        run_qa_cli(str(pdf), "--profile", "touying", "--output-dir", str(out), "--dpi", "72")
        return json.loads((out / "report.json").read_text())["issues"]

    def test_two_line_banner_title_is_centered_but_shifted_title_still_drifts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for name, last_origin, expect_dy in (("centered", (34.0, 32.6), None), ("shifted", (34.0, 44.6), 12.0)):
                with self.subTest(name):
                    doc = pymupdf.open()
                    add_touying_slide(doc, title="Absorber temperature bulge", section="Process",
                                      takeaway="Exothermic absorption pinches equilibrium mid-bed.", page_no=1, total=3)
                    # The banner vertically centers a 2-line title, so its first baseline sits 8.97 pt higher.
                    add_touying_slide(doc, title="Intercooling recovers rich loading across the lower packed",
                                      title_line2="bed sections", title_origin=(34.0, 23.63), section="Process",
                                      takeaway="Side-draw cooling raises rich loading.", page_no=2, total=3)
                    add_touying_slide(doc, title="Stripper duty", title_origin=last_origin, section="Process",
                                      takeaway="Steam duty falls with richer loading.", page_no=3, total=3)
                    pdf = Path(tmp) / f"{name}.pdf"
                    doc.save(pdf)
                    doc.close()
                    drift = [i for i in self._qa(pdf, Path(tmp) / f"qa-{name}") if i["code"] == "title_alignment_drift"]
                    if expect_dy is None:
                        self.assertEqual([], drift)
                    else:
                        self.assertEqual([3], [i["page"] for i in drift])
                        # Glyph-box centers move with ascenders/descenders, so allow ~1 pt around the 12 pt shift.
                        self.assertAlmostEqual(expect_dy, drift[0]["dy_points"], delta=1.0)

    def test_standalone_cover_and_section_divider_are_not_text_only_results_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cover_doc = pymupdf.open()
            cover = cover_doc.new_page(width=TOUYING_W, height=TOUYING_H)
            draw_rect(cover, pymupdf.Rect(0, 0, TOUYING_W, 12), fill=BANNER_FILL, width=0)
            cover.insert_text((48, 228), "Amine Capture Review", fontsize=30, fontname="hebo", color=BANNER_FILL)
            cover.insert_text((48, 290), "Synthetic Author", fontsize=16, fontname="hebo", color=(0.1, 0.1, 0.1))
            cover_pdf = Path(tmp) / "cover.pdf"
            cover_doc.save(cover_pdf)
            cover_doc.close()
            self.assertEqual([], [i for i in self._qa(cover_pdf, Path(tmp) / "qa-cover") if i["code"] == "text_only_results_slide"])

            doc = pymupdf.open()
            divider = doc.new_page(width=TOUYING_W, height=TOUYING_H)
            draw_rect(divider, pymupdf.Rect(0, 0, TOUYING_W, TOUYING_H), fill=BANNER_FILL, width=0)
            divider.insert_text((56, 245), "Process Results", fontsize=28, fontname="hebo", color=(1, 1, 1))
            # Negative control: a text-only banner content slide stays a results-slide candidate.
            add_touying_slide(doc, title="Absorber temperature bulge", section="Process",
                              takeaway="Exothermic absorption pinches equilibrium mid-bed.", page_no=2, total=2, plot=False)
            pdf = Path(tmp) / "divider.pdf"
            doc.save(pdf)
            doc.close()
            g13 = [i for i in self._qa(pdf, Path(tmp) / "qa-divider") if i["code"] == "text_only_results_slide"]
            self.assertEqual([2], [i["page"] for i in g13])

    def test_single_slide_stock_footer_is_chrome_but_tiny_body_text_is_not(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            doc = pymupdf.open()
            page = add_touying_slide(doc, title="Absorber temperature bulge", section="Process",
                                     takeaway="Exothermic absorption pinches equilibrium mid-bed.", page_no=1, total=1)
            page.insert_text((34, 300), "Tiny 8 pt body note", fontsize=8, color=(0.1, 0.1, 0.1))
            pdf = Path(tmp) / "single.pdf"
            doc.save(pdf)
            doc.close()
            issues = self._qa(pdf, Path(tmp) / "qa")
            self.assertEqual(["Tiny 8 pt body note"], [i["text"] for i in issues if i["code"] == "small_text"])
            self.assertEqual([], [i for i in issues if i["code"] == "text_near_page_edge"])


class VisualQaScriptDropScopeTests(unittest.TestCase):
    def test_small_note_beside_label_is_not_a_relaxed_typst_subscript(self) -> None:
        # An 8 pt note 4 pt after a 16 pt label, 1.2 pt (0.075 em) lower: inside Typst's #sub[] drop band,
        # but a separate multi-word note, so every profile must still flag it as small text.
        with tempfile.TemporaryDirectory() as tmp:
            for profile, (w, h) in {
                "article": (612.0, 792.0), "beamer": (455.24, 256.07), "touying": (TOUYING_W, TOUYING_H),
            }.items():
                with self.subTest(profile):
                    pdf = Path(tmp) / f"{profile}.pdf"
                    doc = pymupdf.open()
                    page = doc.new_page(width=w, height=h)
                    page.insert_text((60, 120), "Feed flow", fontsize=16)
                    note_x = 60 + pymupdf.get_text_length("Feed flow", fontsize=16) + 4.0
                    page.insert_text((note_x, 121.2), "tiny note", fontsize=8)
                    doc.save(pdf)
                    doc.close()
                    out = Path(tmp) / f"qa-{profile}"
                    run_qa_cli(str(pdf), "--profile", profile, "--output-dir", str(out), "--dpi", "72")
                    issues = json.loads((out / "report.json").read_text())["issues"]
                    self.assertIn("tiny note", [i.get("text") for i in issues if i["code"] == "small_text"], issues)

    def test_compiled_typst_pse_slide_subscript_clears_small_text(self) -> None:
        typst = shutil.which("typst")
        if not typst:
            self.skipTest("typst is unavailable")
        touying_dir = ROOT / "plugin" / "assets" / "visualize" / "project" / "touying"
        if not (touying_dir / "pse-deck.typ").is_file():
            self.skipTest("pse-deck.typ is unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for asset in ("pse-deck.typ", "visual-presets.typ"):
                shutil.copy2(touying_dir / asset, root / asset)
            (root / "slide.typ").write_text(
                '#import "pse-deck.typ": *\n'
                '#show: pse-deck.with(title: "Test")\n'
                '#pse-slide(title: "Tower performance", takeaway: "Subscripts stay attached.")[\n'
                '  Measured CO#sub[2] removal across the tower.\n'
                ']\n',
                encoding="utf-8",
            )
            font_args: list[str] = []
            for d in ("/usr/share/texmf/fonts/opentype/public/lm", "/usr/share/fonts/opentype/lm"):
                if Path(d).is_dir():
                    font_args.extend(["--font-path", d])
            compile_proc = subprocess.run(
                [typst, "compile", "--root", str(root), *font_args, str(root / "slide.typ"), str(root / "slide.pdf")],
                capture_output=True, text=True, check=False,
            )
            if compile_proc.returncode != 0 and ("package not found" in compile_proc.stderr or "network" in compile_proc.stderr.lower()):
                self.skipTest(f"touying package cache unavailable: {compile_proc.stderr.strip()[:200]}")
            self.assertEqual(0, compile_proc.returncode, compile_proc.stderr)
            out = root / "qa"
            result = run_qa_cli(str(root / "slide.pdf"), "--profile", "touying", "--output-dir", str(out), "--dpi", "72")
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            issues = json.loads((out / "report.json").read_text())["issues"]
            small = [i for i in issues if i["code"] == "small_text"]
            self.assertEqual([], small, issues)


def build_ligature_pdf(path: Path, content: bytes) -> None:
    """Write a PDF whose /fi and /fl glyphs map to two Unicode chars via ToUnicode, as LuaLaTeX emits them."""
    doc = pymupdf.open()
    page = doc.new_page(width=320, height=100)
    cmap = (
        b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap "
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def "
        b"/CMapName /Lig def /CMapType 2 def 1 begincodespacerange <00> <FF> endcodespacerange "
        b"2 beginbfchar <80> <00660069> <81> <0066006C> endbfchar "
        b"endcmap CMapName currentdict /CMap defineresource pop end end"
    )
    to_unicode = doc.get_new_xref()
    doc.update_object(to_unicode, "<<>>")
    doc.update_stream(to_unicode, cmap)
    font = doc.get_new_xref()
    doc.update_object(
        font,
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /BaseEncoding /WinAnsiEncoding "
        f"/Differences [128 /fi /fl] >> /ToUnicode {to_unicode} 0 R >>",
    )
    doc.xref_set_key(page.xref, "Resources", f"<< /Font << /FL {font} 0 R >> >>")
    contents = doc.get_new_xref()
    doc.update_object(contents, "<<>>")
    doc.update_stream(contents, content)
    doc.xref_set_key(page.xref, "Contents", f"{contents} 0 R")
    doc.save(path)
    doc.close()


class VisualQaLigatureTests(unittest.TestCase):
    def test_glyphless_ligature_continuations_do_not_overlap_but_collisions_do(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clean = Path(tmp) / "ligatures.pdf"
            build_ligature_pdf(
                clean,
                b"BT /FL 14 Tf 20 50 Td (Uni\x80ed) Tj ET BT /FL 14 Tf 90 50 Td (\x81owsheet) Tj ET "
                b"BT /FL 14 Tf 180 50 Td (hollow-\x80ber) Tj ET",
            )
            # Guard the fixture: the fi glyph must expand to a glyph-less (gid -1) continuation char.
            with pymupdf.open(clean) as doc:
                chars = [c for tr in doc[0].get_texttrace() for c in tr["chars"]]
            self.assertTrue(any(chr(c[0]) == "i" and c[1] == -1 for c in chars))
            out = Path(tmp) / "qa"
            result = run_qa_cli(str(clean), "--profile", "standalone", "--output-dir", str(out), "--dpi", "72")
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertEqual([], json.loads((out / "report.json").read_text())["issues"])

            collide = Path(tmp) / "collide.pdf"
            build_ligature_pdf(collide, b"BT /FL 14 Tf 20 50 Td (Uni\x80ed) Tj ET BT /FL 14 Tf 30 50 Td (\x81owsheet) Tj ET")
            out2 = Path(tmp) / "qa2"
            result2 = run_qa_cli(str(collide), "--profile", "standalone", "--output-dir", str(out2), "--dpi", "72")
            self.assertEqual(1, result2.returncode, result2.stdout + result2.stderr)
            codes = {i["code"] for i in json.loads((out2 / "report.json").read_text())["issues"]}
            self.assertIn("text_overlap", codes)

    def test_compiled_lualatex_latin_modern_sans_ligatures_have_no_false_overlap(self) -> None:
        if not shutil.which("lualatex"):
            self.skipTest("lualatex is unavailable")
        if subprocess.run(["kpsewhich", "fontspec.sty"], capture_output=True).returncode:
            self.skipTest("fontspec.sty is unavailable")
        body = "Unified hollow-fiber efficiency flowsheet offline baffle"
        with tempfile.TemporaryDirectory() as tmp:
            for name, line, expect_overlap in (
                ("ligatures", body, False),
                ("collision", "\\makebox[0pt][l]{Unified flowsheet}\\makebox[0pt][l]{offline baffle}", True),
                # The kern pulls W back across the fi ligature's advance; the zero-width continuation must not hide it.
                ("kern-into-ligature", "Unifi\\kern-0.65em Wide", True),
            ):
                with self.subTest(name):
                    (Path(tmp) / f"{name}.tex").write_text(
                        "\\documentclass{article}\n\\usepackage{fontspec}\n\\setmainfont{Latin Modern Sans}\n"
                        "\\pagestyle{empty}\n\\begin{document}\n\\noindent " + line + "\n\\end{document}\n",
                        encoding="utf-8",
                    )
                    build = subprocess.run(
                        ["lualatex", "-interaction=nonstopmode", "-halt-on-error", f"{name}.tex"],
                        cwd=tmp, capture_output=True, text=True, check=False,
                    )
                    if build.returncode and "Latin Modern Sans" in build.stdout:
                        self.skipTest("Latin Modern Sans OpenType font is unavailable to luaotfload")
                    self.assertEqual(0, build.returncode, build.stdout[-2000:])
                    out = Path(tmp) / f"qa-{name}"
                    result = run_qa_cli(
                        str(Path(tmp) / f"{name}.pdf"), "--profile", "article",
                        "--output-dir", str(out), "--dpi", "72",
                    )
                    issues = json.loads((out / "report.json").read_text())["issues"]
                    overlaps = [i for i in issues if i["code"] == "text_overlap"]
                    self.assertEqual(expect_overlap, bool(overlaps), issues)
                    self.assertEqual(1 if expect_overlap else 0, result.returncode, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
