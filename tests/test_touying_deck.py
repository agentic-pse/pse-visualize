from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
BUILD_DECK = ROOT / "plugin/assets/visualize/project/touying/build_deck.py"


def load_build_deck():
    spec = importlib.util.spec_from_file_location("pse_build_deck", BUILD_DECK)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TouyingBuildDeckUnitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = load_build_deck()

    def test_uniwarn_backspace_normalization_and_warning_taxonomy(self) -> None:
        # Real backspace-bearing uniwarn payload must not be misclassified as FONT_FALLBACK.
        uniwarn_stderr = (
            "warning: unknown font family: \b\b\b\b\b\b[touying] detecting slide content overflow on slide 3\n"
            "  ┌─ slides/worked-deck.typ:42:5\n"
            "  │\n"
            "42│ #pse-slide(title: \"Demo\")[...]\n"
            "\n"
            "warning: layout did not converge within 5 attempts\n"
            "  ┌─ slides/worked-deck.typ:88:1\n"
            "\n"
            "warning: unknown font family: missing-custom-sans\n"
            "  ┌─ slides/worked-deck.typ:10:3\n"
            "\n"
            "warning: failed to load image: figure.png\n"
            "  ┌─ slides/worked-deck.typ:55:12\n"
            "\n"
            "warning: unknown font family: \b\b\bcustom review advisory message\n"
            "  ┌─ @preview/touying:0.8.0/src/core.typ:12:4\n"
        )
        warnings = self.mod.parse_compiler_warnings(uniwarn_stderr)
        self.assertEqual(
            [
                ("CONTENT_OVERFLOW", "blocker", "slides/worked-deck.typ:42:5"),
                ("LAYOUT_NONCONVERGENCE", "blocker", "slides/worked-deck.typ:88:1"),
                ("FONT_FALLBACK", "review", "slides/worked-deck.typ:10:3"),
                ("MISSING_RESOURCE", "blocker", "slides/worked-deck.typ:55:12"),
                ("UNKNOWN_WARNING", "review", "@preview/touying:0.8.0/src/core.typ:12:4"),
            ],
            [(w.code, w.severity, w.location) for w in warnings],
        )
        self.assertEqual("[touying] detecting slide content overflow on slide 3", warnings[0].message)
        self.assertNotIn("\b", warnings[0].message)
        self.assertEqual("custom review advisory message", warnings[4].message)
        self.assertNotIn("unknown font family", warnings[4].message.lower())

    def test_telemetry_validation_checks_types_pages_budgets_and_findings(self) -> None:
        good = [
            {
                "slide": 1, "kind": "title", "title": "Cover", "section": "",
                "words": 12, "has_visual": False, "word_budget": 80, "within_budget": True,
            },
            {
                "slide": 2, "kind": "results", "title": "Duty curve", "section": "Results",
                "words": 65, "has_visual": False, "word_budget": 60, "within_budget": False,
            },
        ]
        errors, over_budget, results_no_visual = self.mod.validate_telemetry(good, expected_pages=2)
        self.assertEqual([], errors)
        self.assertEqual(1, len(over_budget))
        self.assertEqual(2, over_budget[0]["slide"])
        self.assertEqual(1, len(results_no_visual))
        self.assertEqual(2, results_no_visual[0]["slide"])

        # Page count mismatch, inconsistent within_budget, and boolean-as-int must fail validation.
        bad = [
            {
                "slide": True, "kind": "unknown", "title": "Cover", "section": "",
                "words": 95, "has_visual": "no", "word_budget": 80, "within_budget": True,
            },
        ]
        bad_errors, _, _ = self.mod.validate_telemetry(bad, expected_pages=2)
        self.assertGreaterEqual(len(bad_errors), 4)
        joined = "\n".join(bad_errors)
        self.assertIn("'slide'", joined)
        self.assertIn("'kind'", joined)
        self.assertIn("inconsistent within_budget", joined)
        self.assertIn("PDF page count", joined)

    def test_compile_error_parser_classifies_missing_resource(self) -> None:
        stderr = (
            "error: file not found (searched at /tmp/demo/worked-curves.csv)\n"
            "   ┌─ worked-visuals.typ:151:18\n"
            "   │\n"
            "151│   let rows = csv(\"worked-curves.csv\", row-type: dictionary)\n"
        )
        errors = self.mod.parse_compiler_errors(stderr)
        self.assertEqual(1, len(errors))
        self.assertEqual("MISSING_RESOURCE", errors[0].code)
        self.assertEqual("blocker", errors[0].severity)
        self.assertEqual("worked-visuals.typ:151:18", errors[0].location)


    def test_raw_unicode_scripts_are_located_outside_comments_and_scoped_to_local_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "vendor").mkdir()
            (root / "vendor/lib.typ").write_text("#let v = [CO₂]\n", encoding="utf-8")
            (root / "parts.typ").write_text("#let slip = [CH₄ slip]\n", encoding="utf-8")
            deck = root / "deck.typ"
            deck.write_text(
                '#import "parts.typ": slip\n'
                "// CO₂ in a line comment\n"
                "/* Nm³ in a\n   block comment */\n"
                '#pse-slide(title: "Bulk CO₂ removal", takeaway: [0.24 kWh/Nm³ at "https://x.org/a" CO₂])\n'
                "Clean: CO#sub[2], CH#sub[4], Nm#super[3]\n",
                encoding="utf-8",
            )
            deps = root / "deck.deps.json"
            deps.write_text(json.dumps({"inputs": [
                str(deck), str(root / "parts.typ"), str(root / "vendor/lib.typ"), "/opt/typst/packages/touying/lib.typ",
            ]}), encoding="utf-8")
            sources = self.mod.local_typst_sources(deps, deck.resolve(), root.resolve())
            self.assertEqual([deck.resolve(), (root / "parts.typ").resolve()], sources)
            findings = self.mod.find_raw_unicode_scripts(sources)
            self.assertEqual(
                [
                    ("deck.typ", 5, 27, "₂", "#sub[2]"),
                    ("deck.typ", 5, 61, "³", "#super[3]"),
                    ("deck.typ", 5, 86, "₂", "#sub[2]"),
                    ("parts.typ", 1, 16, "₄", "#sub[4]"),
                ],
                [(Path(f["file"]).name, f["line"], f["column"], f["char"], f["suggestion"]) for f in findings],
            )

    def test_missing_glyph_artifacts_in_compiled_pdf_text_are_reported_per_page(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("PyMuPDF is unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "deck.pdf"
            doc = pymupdf.open()
            doc.new_page().insert_text((72, 72), "Clean CO2 slide", fontsize=15)
            page = doc.new_page()
            # Map code 0x80 to NUL via ToUnicode, as a blank Latin Modern .notdef glyph extracts.
            cmap = doc.get_new_xref()
            doc.update_object(cmap, "<<>>")
            doc.update_stream(cmap, (
                b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Nul def /CMapType 2 def "
                b"1 begincodespacerange <00> <FF> endcodespacerange 1 beginbfchar <80> <0000> endbfchar "
                b"endcmap CMapName currentdict /CMap defineresource pop end end"
            ))
            font = doc.get_new_xref()
            doc.update_object(font, f"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /ToUnicode {cmap} 0 R >>")
            doc.xref_set_key(page.xref, "Resources", f"<< /Font << /F {font} 0 R >> >>")
            stream = doc.get_new_xref()
            doc.update_object(stream, "<<>>")
            doc.update_stream(stream, b"BT /F 15 Tf 72 72 Td (Bulk CO\x80 removal) Tj ET")
            doc.xref_set_key(page.xref, "Contents", f"{stream} 0 R")
            doc.save(pdf)
            doc.close()
            findings, tool_error, mode, script_fonts, extracted_counts = self.mod.find_missing_glyphs(pdf)
            self.assertIsNone(tool_error)
            self.assertEqual("pymupdf", mode)
            self.assertIsNone(script_fonts)  # a .notdef hides which character it dropped
            self.assertIsNone(extracted_counts)
            self.assertEqual([2], [f["page"] for f in findings])
            self.assertIn("Bulk CO\ufffd", findings[0]["context"])

    def test_build_fails_on_compiled_missing_glyph_and_passes_with_sub_super(self) -> None:
        ps_build = self.mod.load_process_symbols_builder(BUILD_DECK, ROOT)
        if ps_build.find_typst() is None or not ps_build.font_directories():
            self.skipTest("Typst or Latin Modern fonts are unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            header = '#set page(width: 320pt, height: 120pt)\n#set text(font: "Latin Modern Sans", size: 15pt)\n'
            cases = {
                "raw": (header + "Bulk CO₂ removal at 0.24 kWh/Nm³\n", 1),
                "clean": (header + "Bulk CO#sub[2] removal at 0.24 kWh/Nm#super[3]\n", 0),
            }
            for name, (source, exit_code) in cases.items():
                with self.subTest(name):
                    (root / f"{name}.typ").write_text(source, encoding="utf-8")
                    proc = subprocess.run(
                        [sys.executable, str(BUILD_DECK), "--poster", "--root", str(root),
                         str(root / f"{name}.typ"), str(root / f"out-{name}")],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(exit_code, proc.returncode, proc.stdout + proc.stderr)
                    report = json.loads((root / f"out-{name}/{name}.diagnostics.json").read_text(encoding="utf-8"))
                    findings = report["findings"]
                    if exit_code:
                        self.assertEqual("error", report["status"])
                        self.assertIn("missing glyph", proc.stderr)
                        self.assertTrue(findings["missing_glyphs"])
                        self.assertEqual(["₂", "³"], [f["char"] for f in findings["raw_unicode_scripts"]])
                        self.assertIn(f"{name}.typ:3:", proc.stdout)
                        self.assertIn("#sub[2]", proc.stdout)
                    else:
                        self.assertEqual("ok", report["status"])
                        self.assertEqual([], findings["missing_glyphs"])
                        self.assertEqual([], findings["raw_unicode_scripts"])


    def test_scanner_handles_nested_block_comments_and_raw_blocks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deck = Path(tmp) / "deck.typ"
            deck.write_text(
                "/* outer /* inner CO₂ */ still outer Nm³ */\n"
                "```\n// Nm³ is visible\n```\n"
                "Inline `/* CH₄ */` raw and https://x.org/a CO₂\n",
                encoding="utf-8",
            )
            findings = self.mod.find_raw_unicode_scripts([deck])
            self.assertEqual(
                [(3, 6, "³"), (5, 14, "₄"), (5, 46, "₂")],
                [(f["line"], f["column"], f["char"]) for f in findings],
            )

    def _build(self, root: Path, name: str, body: str, *extra: str, hide_pymupdf: bool = False):
        ps_build = self.mod.load_process_symbols_builder(BUILD_DECK, ROOT)
        if ps_build.find_typst() is None or not ps_build.font_directories():
            self.skipTest("Typst or Latin Modern fonts are unavailable")
        (root / f"{name}.typ").write_text(
            '#set page(width: 320pt, height: 120pt)\n#set text(font: "Latin Modern Sans", size: 15pt)\n' + body,
            encoding="utf-8",
        )
        argv = ["--poster", "--root", str(root), *extra, str(root / f"{name}.typ"), str(root / f"out-{name}")]
        if hide_pymupdf:
            code = (
                "import runpy, sys; sys.modules['pymupdf'] = None; "
                f"sys.argv = {[str(BUILD_DECK), *argv]!r}; runpy.run_path({str(BUILD_DECK)!r}, run_name='__main__')"
            )
            cmd = [sys.executable, "-c", code]
        else:
            cmd = [sys.executable, str(BUILD_DECK), *argv]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        report = json.loads((root / f"out-{name}/{name}.diagnostics.json").read_text(encoding="utf-8"))
        return proc, report

    def test_pdftotext_fallback_fails_on_script_glyphs_latin_modern_sans_lacks(self) -> None:
        if not shutil.which("pdftotext"):
            self.skipTest("pdftotext is unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            proc, report = self._build(Path(tmp), "co2", "Capturing CO₂\n", hide_pymupdf=True)
            self.assertEqual(1, proc.returncode, proc.stdout + proc.stderr)
            self.assertEqual("error", report["status"])
            self.assertEqual("pdftotext-fallback", report["glyph_check_mode"])
            self.assertEqual(["raw '₂'"], [g["context"] for g in report["findings"]["missing_glyphs"]])
            self.assertIn("co2.typ:3:13", proc.stderr)
            # ¹²³ exist in Latin Modern Sans, so the fallback does not call them missing.
            proc_ok, report_ok = self._build(Path(tmp), "nm3", "0.24 kWh/Nm³\n", hide_pymupdf=True)
            self.assertEqual(0, proc_ok.returncode, proc_ok.stdout + proc_ok.stderr)
            self.assertEqual([], report_ok["findings"]["missing_glyphs"])

    def test_scripts_set_in_another_font_are_not_latin_modern_lint(self) -> None:
        if importlib.util.find_spec("pymupdf") is None or not shutil.which("fc-match"):
            self.skipTest("PyMuPDF or fc-match is unavailable")
        dejavu = subprocess.run(["fc-match", "-f", "%{file}", "DejaVu Sans"], capture_output=True, text=True).stdout
        if "DejaVuSans" not in dejavu:
            self.skipTest("DejaVu Sans is unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            body = '#text(font: "DejaVu Sans")[CO₂ and Nm³]\n\nUnrelated Latin Modern body line.\n'
            proc, report = self._build(Path(tmp), "mixed", body, "--font-path", str(Path(dejavu).parent))
            self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
            self.assertEqual("pymupdf", report["glyph_check_mode"])
            self.assertEqual([], report["findings"]["raw_unicode_scripts"])
            # Same mixed-font PDF must also pass under pdftotext fallback because CO₂ extracts intact.
            if shutil.which("pdftotext"):
                proc_fb, report_fb = self._build(
                    Path(tmp), "mixed-fb", body, "--font-path", str(Path(dejavu).parent), hide_pymupdf=True,
                )
                self.assertEqual(0, proc_fb.returncode, proc_fb.stdout + proc_fb.stderr)
                self.assertEqual("pdftotext-fallback", report_fb["glyph_check_mode"])
                self.assertEqual([], report_fb["findings"]["missing_glyphs"])
            # Negative control: the same characters set in Latin Modern Sans keep the lint (³) and fail (₂).
            proc_lm, report_lm = self._build(Path(tmp), "lm", "CO₂ and Nm³\n")
            self.assertEqual(1, proc_lm.returncode)
            self.assertEqual(["₂", "³"], [f["char"] for f in report_lm["findings"]["raw_unicode_scripts"]])


if __name__ == "__main__":
    unittest.main()
