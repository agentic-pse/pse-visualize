---
name: flowsheet
description: "Draw process flowsheets and unit-model diagrams in Typst and CeTZ using the shared process-symbols library. Use when asked to \"draw a flowsheet\", \"draw a process diagram\", \"make a unit-model diagram\", or \"redraw this process schematic\". Data plots go to plot; simple LaTeX diagrams go to tikz."
metadata:
  pse-kind: "tool"
  pse-family: "visualize"
  pse-tags: "typst, latex-toolbox"
  pse-routing:
    direct: [rendering-guide]
    conditional: [manuscript-review]
---

# Process flowsheet and unit-model diagram tool

Read first: [rendering-guide](../../references/visualize/rendering-guide.md) and the
shared library guide [process-symbols README](../../assets/visualize/process-symbols/README.md).

Inherit core scientific, numerical, project, and language decisions. For
manuscript or deck figures, activate
[standing-decision protocol](../../references/workflow/manuscript-review.md#standing-editorial-decisions)
before editing, and check reader-facing identifiers against
[reader-facing identifiers](../../references/workflow/manuscript-review.md#reader-facing-identifiers).

Use Typst with CeTZ and the shared library at
`assets/visualize/process-symbols/` for process flowsheets and unit-model
diagrams. Vendor `lib.typ`, `symbols.typ`, `typst.toml`, and `scripts/build.sh`
into the target repository (typically `vendor/process-symbols/`) when the paper
or report does not already carry them, and keep the figure source under the
project's established figure owner.

Follow the library conventions:

- Wrap diagrams in `flowsheet({ ... })` for 8.5 pt Latin Modern Roman and Math.
- Place equipment symbols with unique instance names and connect ports using
  named CeTZ anchors (`"unit.outlet"`, `"next.inlet"`). Built-in units include
  `heat-exchanger`, `flash-drum`, `distillation-column`, `reactor`, `pump`,
  `compressor`, `valve`, `mixer`, `splitter`, `packed-column`, `mixer-settler`,
  `stirred-tank`, `cake-filter`, `precipitation-tank`, `evaporator`, and
  `crystallizer`.
- Use semantic stream helpers: `aqueous-stream` (solid blue `#0072B2`, or
  `dashed: true` for purge), `organic-stream` (dashed orange `#D55E00`),
  `gas-stream` (short-dashed violet `#6F4C9B`), and `utility-stream` (thin gray
  `#68747C`).
- Extend `symbols.typ` and `gallery.typ` when a recurring unit operation is
  missing, rather than drawing one-off boxes.

Compile with `vendor/process-symbols/scripts/build.sh <figure.typ>` from the
project root, verify fonts (`pdffonts` shows embedded Latin Modern CID Type 0C
and no Type 3), verify vector output (`pdfimages -list` shows no raster
images), and inspect a 200 dpi PNG (`pdftoppm -r 200 -png -singlefile`) for
label clearance and arrow routing. Commit `.typ` and `.pdf` together and return
source, output, provenance, and checks to the owning PSE workflow stage.
