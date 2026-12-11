from __future__ import annotations

from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"


class VisualizeRoutingTests(unittest.TestCase):
    def test_writing_and_rendering_skills_route_to_their_shared_references(self) -> None:
        prose_meta = yaml.safe_load((PLUGIN / "skills/prose/SKILL.md").read_text(encoding="utf-8").split("---", 2)[1])
        self.assertEqual("supporting", prose_meta["metadata"]["pse-kind"])
        write_ui = yaml.safe_load((PLUGIN / "skills/write/agents/openai.yaml").read_text(encoding="utf-8"))["interface"]
        self.assertNotIn("Workflow", write_ui["display_name"])
        self.assertIn("Execute and deliver", write_ui["display_name"])

        direct, conditional = "direct", "conditional"
        expected_routes = {
            "write": {
                direct: {"scientific-writing", "manuscript-review"},
                conditional: {
                    "CONTRACT", "story-gate", "latex-layout-and-qa",
                    "referee-responses", "manuscript-audits", "manuscript-checkpoint",
                },
            },
            "prose": {
                direct: {"scientific-writing", "manuscript-review"},
                conditional: {"CONTRACT", "BANNED", "manuscript-audits", "manuscript-checkpoint"},
            },
            "latex": {conditional: {"CONTRACT", "latex-layout-and-qa", "manuscript-checkpoint"}},
            "quarto": {conditional: {"latex-layout-and-qa", "story-gate"}},
            "beamer": {
                direct: {"slide-decks", "rendering-guide"},
                conditional: {"latex-layout-and-qa", "story-gate", "manuscript-review"},
            },
            "touying": {
                direct: {"slide-decks", "typst-touying-guide", "rendering-guide"},
                conditional: {"story-gate", "process-diagrams", "manuscript-review"},
            },
            "plot": {conditional: {"CONTRACT", "manuscript-review"}},
            "flowsheet": {conditional: {"manuscript-review"}},
        }
        for skill, expected in expected_routes.items():
            text = (PLUGIN / f"skills/{skill}/SKILL.md").read_text(encoding="utf-8")
            frontmatter = yaml.safe_load(text.split("---", 2)[1])
            routing = frontmatter["metadata"]["pse-routing"]
            for kind, references in expected.items():
                with self.subTest(skill=skill, kind=kind):
                    self.assertLessEqual(references, set(routing[kind]))
            if skill == "write":
                self.assertNotIn("latex-layout-and-qa", routing[direct])
            if skill == "beamer":
                self.assertEqual({"slide-decks", "rendering-guide"}, set(routing[direct]))
                self.assertNotIn("latex-layout-and-qa", routing[direct])
                self.assertNotIn("story-gate", routing[direct])
            if skill == "touying":
                self.assertEqual({"slide-decks", "typst-touying-guide", "rendering-guide"}, set(routing[direct]))
                self.assertEqual({"story-gate", "process-diagrams", "manuscript-review"}, set(routing[conditional]))
            if skill == "quarto":
                self.assertNotIn("story-gate", routing[direct])

        prose_body = (PLUGIN / "skills/prose/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(../../references/visualize/slide-decks.md#deck-check)", prose_body)
        for skill in ("beamer", "touying"):
            body = (PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("pse-visualize:prose", body)

        manuscript_routes = {
            "write": (
                "scientific-writing.md#fixing-a-review-finding",
                "scientific-writing.md#emphasis-in-proportion",
                "manuscript-review.md#story-spine-read",
                "manuscript-audits.md#post-trim-guard",
                "manuscript-review.md#framing-and-currency-check",
                "manuscript-review.md#subtraction-and-emphasis-pass",
            ),
            "prose": (
                "scientific-writing.md#emphasis-in-proportion",
                "manuscript-review.md#story-spine-read",
                "manuscript-audits.md#story-tightness-audit",
                "manuscript-audits.md#supplement-page-budget-audit",
                "manuscript-review.md#framing-and-currency-check",
                "manuscript-review.md#whole-manuscript-inspection",
                "manuscript-review.md#subtraction-and-emphasis-pass",
                "manuscript-review.md#materiality-of-manuscript-findings",
            ),
        }
        for skill, targets in manuscript_routes.items():
            body = (PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            for target in targets:
                with self.subTest(skill=skill, target=target):
                    self.assertIn(f"(../../references/visualize/{target})", body)


if __name__ == "__main__":
    unittest.main()
