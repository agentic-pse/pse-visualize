# Process flowsheet and unit-model diagrams

The [process-symbols README](../../assets/visualize/process-symbols/README.md)
owns the library: its units and anchors, stream helpers and colors, figure style,
and how to add a symbol. This reference owns the drawing conventions and checks
that `pse:flowsheet` applies with it.

## PFD and BFD conventions

**Conventional, not certified:** follow the conventions of ISO 10628-1/2 and
minimal ISA-5.1, but never claim formal standard certification, and do not
attempt full P&IDs, piping specifications, or safety interlock diagrams. A
diagram drawn to a standard's conventions has not been audited against it.

- **Main flow and crossings:** route the primary process path left-to-right.
  At unconnected line crossings, break the vertical line when line weights are
  equal, or break the thinner line when weights differ.
- **BFD versus PFD scope:** use `process-block` for block flow diagrams
  (unit stages and net feeds/products). For formal PFDs, assign every major
  unit a unique equipment tag and label numbered streams with `stream-number`
  mapped one-to-one to a retained heat-and-material-balance (H&MB) table.
- **Primary control loops only:** draw only primary regulatory loops (`TIC`,
  `PIC`, `FIC`, `LIC`) with `control-loop` and thin dashed `signal-line`
  connections; omit secondary instrumentation, isolation valves, and interlocks.
- **Library before one-offs:** extend `symbols.typ` and `gallery.typ` when a
  recurring unit operation is missing, rather than drawing one-off boxes.

## Compile and check

Compile with `vendor/process-symbols/scripts/build.sh <figure.typ>` from the
project root, verify fonts (`pdffonts` shows embedded Latin Modern CID Type 0C
and no Type 3), verify vector output (`pdfimages -list` shows no raster
images), and inspect a 200 dpi PNG (`pdftoppm -r 200 -png -singlefile`) for
label clearance and arrow routing. Commit `.typ` and `.pdf` together.
