---
name: beamer
description: "Build or revise scientific Beamer PDFs with frame-by-frame checks. Use when asked to \"revise the slide deck\", \"update the presentation\", \"make slides\", \"build a Beamer talk\", or \"fix this overflowing slide\". Route article PDFs to latex and HTML .qmd to quarto; PowerPoint .pptx follows slide-decks."
metadata:
  pse-kind: "tool"
  pse-family: "visualize"
  pse-tags: "quarto-pipeline, latex-toolbox"
  pse-routing:
    direct: [slide-decks, rendering-guide]
    conditional: [story-gate, latex-layout-and-qa, latex-figures, quarto-execution, manuscript-review]
---

# Beamer presentation tool

For PowerPoint decks (`.pptx` or `.potx`), read [slide-decks](../../references/visualize/slide-decks.md) first. It takes precedence over generic presentation advice; reading, editing, and validating the file use whatever `.pptx` tooling the host has, and PSE requires none. Route native Typst (`.typ`) slide decks and Typst conference posters to `pse-visualize:touying`.

Read first on entry: the preamble and [Tier 1](../../references/visualize/slide-decks.md#tier-1--core-visual-and-scannability-laws) of [slide-decks](../../references/visualize/slide-decks.md), plus [Working draft](../../references/visualize/rendering-guide.md#working-draft) of [rendering-guide](../../references/visualize/rendering-guide.md).

Inherit core scientific, project, and language decisions.

Activate conditional references when their trigger applies:
- [Story and Structure Gate](../../references/visualize/story-gate.md#story-and-structure-gate) and [Tier 2](../../references/visualize/slide-decks.md#tier-2--story-spine-and-multi-deck-hygiene) before drafting a new deck or structurally revising one, and for multi-deck work.
- [Tier 3](../../references/visualize/slide-decks.md#tier-3--specialized-formats) for multi-step design talks, thesis talks, posters, graphical abstracts, or async `.pptx` exports.
- [latex-layout-and-qa](../../references/visualize/latex-layout-and-qa.md) for TeX setup, layout diagnosis, and [PDF release checks](../../references/visualize/latex-layout-and-qa.md#release-sequence).
- [latex-figures](../../references/visualize/latex-figures.md) for shared figures, and [quarto-execution](../../references/visualize/quarto-execution.md) for a `.qmd` deck.
- [standing-decision protocol](../../references/visualize/manuscript-review.md#standing-editorial-decisions) before editing and at handoff.

Inspect audience, purpose, source format, theme, aspect ratio, placement, figures, notes, and build route. Keep main, backup, and per-chapter decks as separate build targets, and export `.pptx` only from a locked final revision. Use overlays only when their sequence explains a relation. Design shared figures at the narrower placement, size Matplotlib figures with `pse-beamer.mplstyle` per [plotting](../../references/visualize/plotting.md#matplotlib-style-and-sizing), and use `pse-visualize:tikz` as appropriate.

For release delivery, follow [release build verification](../../references/visualize/rendering-guide.md#release-build-verification), [Deck check](../../references/visualize/slide-decks.md#deck-check), and [frame-by-frame visual QA](../../references/visualize/latex-layout-and-qa.md#release-sequence). Material changes return to `pse:review` when installed (otherwise report the unreviewed claim diff to the investigator); successful rendering is not a Supported review verdict. Route the separate surface prose, jargon, and embedded-figure-text pass in the Deck check to `pse-visualize:prose` when installed.
