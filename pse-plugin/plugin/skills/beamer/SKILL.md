---
name: beamer
description: "Build or revise scientific Beamer PDFs with frame-by-frame checks. Use when asked to \"revise the slide deck\", \"update the presentation\", \"make slides\", \"build a Beamer talk\", or \"fix this overflowing slide\". Route article PDFs to latex and HTML .qmd to quarto; PowerPoint .pptx follows slide-decks."
metadata:
  pse-kind: "tool"
  pse-family: "visualize"
  pse-tags: "quarto-pipeline, latex-toolbox"
  pse-routing:
    direct: [slide-decks, rendering-guide, latex-layout-and-qa]
    conditional: [latex-figures, quarto-execution, manuscript-review]
---

# Beamer presentation tool

For PowerPoint decks (`.pptx` or `.potx`), read [slide-decks](../../references/visualize/slide-decks.md) first. It takes precedence over generic presentation advice; reading, editing, and validating the file use whatever `.pptx` tooling the host has, and PSE requires none.

Read first: [slide-decks](../../references/visualize/slide-decks.md), [rendering-guide](../../references/visualize/rendering-guide.md), [latex-layout-and-qa](../../references/visualize/latex-layout-and-qa.md).

Inherit core scientific, project, and
language decisions.

Activate [latex-figures](../../references/visualize/latex-figures.md) for shared
figures, and [quarto-execution](../../references/visualize/quarto-execution.md) for a `.qmd`.

For deck work, activate [standing-decision read/update protocol](../../references/workflow/manuscript-review.md#standing-editorial-decisions)
before editing.

Inspect audience, purpose, source format, theme, aspect ratio, placement,
figures, notes, and build route. Keep main, backup, and per-chapter decks as
separate build targets, and export `.pptx` only from a locked final version
(slide-decks G17 and G19). Use overlays only when their sequence
explains a relation. Design shared figures at the narrower placement and use
`pse:tikz` as appropriate.

For release completion, follow
[release build verification](../../references/visualize/rendering-guide.md#release-build-verification)
and [frame-by-frame visual QA](../../references/visualize/latex-layout-and-qa.md#release-sequence).
Material changes return to core PSE Review; successful rendering is not a Supported review verdict.

For source, figure, and deck identifier advisories, follow the shared
[reader-facing identifier check](../../references/workflow/manuscript-review.md#reader-facing-identifiers).
