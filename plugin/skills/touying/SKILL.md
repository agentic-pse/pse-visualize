---
name: touying
description: "Build or revise scientific Typst (.typ) presentations and conference posters. Use when drafting a Touying slide deck, fixing Typst slide overflow, or laying out a Typst research poster."
metadata:
  pse-kind: "tool"
  pse-family: "visualize"
  pse-tags: "typst, touying"
  pse-routing:
    direct: [slide-decks, typst-touying-guide, rendering-guide]
    conditional: [story-gate, process-diagrams, manuscript-review]
---

# Touying Typst presentation and poster tool

Use `pse-visualize:touying` for native Typst (`.typ`) slide decks and Typst conference posters. Route `.tex` Beamer decks and `.qmd` decks targeting Beamer to `pse-visualize:beamer`, other Quarto outputs to `pse-visualize:quarto`, standalone process flowsheets to `pse-visualize:flowsheet`, and LaTeX-native figures to `pse-visualize:tikz`. Follow established repository source formats and venue requirements; PowerPoint inputs follow [slide-decks](../../references/visualize/slide-decks.md) using the host's `.pptx` tooling.

Read first on entry: the preamble and [Tier 1](../../references/visualize/slide-decks.md#tier-1--core-visual-and-scannability-laws) of [slide-decks](../../references/visualize/slide-decks.md), the relevant section of [typst-touying-guide](../../references/visualize/typst-touying-guide.md), and [Working draft](../../references/visualize/rendering-guide.md#working-draft) of [rendering-guide](../../references/visualize/rendering-guide.md).

Inherit core scientific, project, and language decisions.

Activate conditional references when their trigger applies:
- [Story and Structure Gate](../../references/visualize/story-gate.md#story-and-structure-gate) and [Tier 2](../../references/visualize/slide-decks.md#tier-2--story-spine-and-multi-deck-hygiene) before drafting a new deck or structurally revising one, and for multi-deck work; reuse an approved spine and keep local overflow fixes or build-only requests on the draft path.
- [Tier 3](../../references/visualize/slide-decks.md#tier-3--specialized-formats) for multi-step design talks, thesis talks, posters, graphical abstracts, or async `.pptx` exports.
- [process-diagrams](../../references/visualize/process-diagrams.md) for process flow diagrams or unit-model schematics.
- [standing-decision protocol](../../references/visualize/manuscript-review.md#standing-editorial-decisions) before editing and at handoff.

Copy the starters under `assets/visualize/project/touying/` (`pse-deck.typ`, `visual-presets.typ`, `worked-visuals.typ`, `worked-curves.csv`, `worked-deck.typ`, `poster-template.typ`, `build_deck.py`), vendor `process-symbols` under `vendor/process-symbols/` as `pse-visualize:flowsheet` documents, and update `worked-visuals.typ`'s `process-symbols` import to `/vendor/process-symbols/lib.typ`. Keep main, backup, and per-chapter decks as separate targets, and export `.pptx` only from a locked verified revision.

For release delivery, run `build_deck.py` and `latex_visual_qa.py --profile touying` on the deck PDF, follow [release build verification](../../references/visualize/rendering-guide.md#release-build-verification) and [Deck check](../../references/visualize/slide-decks.md#deck-check), and inspect every rendered page in color and grayscale. Material changes return to `pse:review` when installed (otherwise report the unreviewed claim diff to the investigator); clean compilation is not a Supported review verdict. Route the separate surface prose, jargon, and embedded-figure-text pass in the Deck check to `pse-visualize:prose` when installed.
