from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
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


if __name__ == "__main__":
    unittest.main()
