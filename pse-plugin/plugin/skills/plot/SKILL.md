---
name: plot
description: "Create, redesign, or review Python figures from retained values. Use when asked to \"redesign Figure N\", \"Figure 3 redesign\", \"fix unreadable plots\", \"plot this CSV\", or \"make a model-vs-data figure\". Lines show continuous relations; observations are points. LaTeX-native figures go to tikz."
metadata:
  pse-kind: "tool"
  pse-family: "visualize"
  pse-tags: "matplotlib, latex-toolbox"
  pse-routing:
    direct: [rendering-guide, plotting]
    conditional: [analysis-sets, latex-figures, manuscript-review, slide-decks, tutorials-and-notebooks]
---

# Plotting tool

Read first: [rendering-guide](../../references/visualize/rendering-guide.md#plotting-and-figure-basics), [plotting](../../references/visualize/plotting.md).

For a standalone CSV or exploratory plot, read only the top
[plotting and figure basics](../../references/visualize/rendering-guide.md#plotting-and-figure-basics)
section and [plotting](../../references/visualize/plotting.md); skip
[manuscript and deck release checks](../../references/visualize/rendering-guide.md#manuscript-and-deck-release-checks)
unless the figure belongs to a manuscript or slide deck.

Inherit core scientific, numerical,
project, and language decisions. Activate [latex-figures](../../references/visualize/latex-figures.md) only for a
document-native backend.

For manuscript/deck figures, activate [standing-decision protocol](../../references/workflow/manuscript-review.md#standing-editorial-decisions)
before editing, including capture of new owner directions. Unrelated
exploratory plots do not load manuscript rules.
For deck figures, use [slide-decks](../../references/visualize/slide-decks.md) to check the figure in the composed slide.
For tutorial or notebook figures, follow
[tutorials-and-notebooks](../../references/visualize/tutorials-and-notebooks.md).

Name the question, intended use, units, data authority, and series roles.
A deliverable figure reads data through `current` keys resolved from
[`analyses/authority.json`](../../references/workflow/analysis-sets.md#analysis-authority); an exploratory plot may read an explicit
`.pse-runs/` path. Add a
comparison limit only when a named authority supplies one. Use a line only for
a retained continuous relationship and
observations/reference points with distinct markers as needed; do not imply continuity
from observation coordinates alone. Keep model generation separate from
rendering, retain exact plotted values and provenance, and select only the
formats required by the project and intended use. Avoid bars for continuous
comparisons unless their categorical meaning is recorded.

Use the existing project style; otherwise adopt the shipped Matplotlib starter
and optional `pse-deck.mplstyle` / `pse-serif.mplstyle` overlays following
[plotting](../../references/visualize/plotting.md#matplotlib-style-and-sizing),
and reuse the copyable helpers in `assets/visualize/pse_plots.py` for cost
bridges, tornado sensitivity charts, paginated galleries, and benchmark
comparisons.
Apply that reference’s distinct-comparison and intended-size/grayscale checks.

Return the figure, actual comparison, visible disagreement, limitation, and
checks to the invoking stage. An unexplained disagreement or unsupported curve
returns to `pse:analyze` or `pse:diagnose`.

For source, figure, and deck identifier advisories, follow the shared
[reader-facing identifier check](../../references/workflow/manuscript-review.md#reader-facing-identifiers).
