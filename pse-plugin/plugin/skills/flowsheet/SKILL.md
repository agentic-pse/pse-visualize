---
name: flowsheet
description: "Draw process flowsheets and unit-model diagrams in Typst and CeTZ using the shared process-symbols library. Use when asked to \"draw a flowsheet\", \"draw a process diagram\", \"make a unit-model diagram\", or \"redraw this process schematic\". Data plots go to plot; simple LaTeX diagrams go to tikz."
metadata:
  pse-kind: "tool"
  pse-family: "visualize"
  pse-tags: "typst, latex-toolbox"
  pse-routing:
    direct: [rendering-guide, process-diagrams]
    conditional: [manuscript-review, tutorials-and-notebooks]
---

# Process flowsheet and unit-model diagram tool

Read first: [rendering-guide](../../references/visualize/rendering-guide.md),
[process-diagrams](../../references/visualize/process-diagrams.md), and the
shared library guide [process-symbols README](../../assets/visualize/process-symbols/README.md).

Inherit core scientific, numerical, project, and language decisions. For
manuscript or deck figures, activate
[standing-decision protocol](../../references/workflow/manuscript-review.md#standing-editorial-decisions)
before editing, and check reader-facing identifiers against
[reader-facing identifiers](../../references/workflow/manuscript-review.md#reader-facing-identifiers).
For diagrams in tutorials or executable notebooks, follow
[tutorials-and-notebooks](../../references/visualize/tutorials-and-notebooks.md).

Use Typst with CeTZ and the shared library at
`assets/visualize/process-symbols/` for process flowsheets and unit-model
diagrams. Vendor `lib.typ`, `symbols.typ`, `typst.toml`, and `scripts/build.sh`
into the target repository (typically `vendor/process-symbols/`) when the paper
or report does not already carry them, and keep the figure source under the
project's established figure owner.

Wrap diagrams in `flowsheet({ ... })`, place units with unique instance names,
connect named anchors (`"unit.outlet"`, `"next.inlet"`), and use the semantic
stream helpers, all as the README's
[available symbols](../../assets/visualize/process-symbols/README.md#available-symbols) and
[figure style](../../assets/visualize/process-symbols/README.md#figure-style) define them.
Apply the [PFD and BFD conventions](../../references/visualize/process-diagrams.md#pfd-and-bfd-conventions)
and, for a diagram of a flowsheet model, the
[model diagram rules](../../references/visualize/process-diagrams.md#diagrams-of-a-model),
then [compile and check](../../references/visualize/process-diagrams.md#compile-and-check)
the figure. Return source, output, provenance, and checks to the owning PSE
workflow stage.
