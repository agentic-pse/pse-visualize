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
  recurring unit operation is missing, rather than drawing one-off boxes. Each
  diagram has one master source under
  [one master visual source](rendering-guide.md#one-master-visual-source).

## Diagrams of a model

- **One unit, one symbol:** a PFD of a flowsheet model shows every modeled
  unit and mixer, and every unit and mixer it shows exists in the model code.
  The PFD is the reader's map of what was solved; a missing mixer or an
  unmodeled unit misreports the model.
- **Equipment labels are nouns:** name equipment by what it is (`Extractor`,
  `Stripper`, `SolidDryer`), never by an operation verb (`Extract`, `Strip`).
  A unit is equipment, and verb labels read as process steps.
- **Framework class names:** in a framework or tutorial PFD, label each unit
  with the framework unit class it instantiates, star the custom classes the
  work creates, and define the star in the caption. Readers then map each
  symbol to code and see which models are new.
- **Compact slide PFD, full reference PFD:** keep a full reference PFD that
  satisfies one unit, one symbol with numbered streams, and derive a compact
  slide PFD from the same source showing the major units and main streams at
  slide size. Mark the compact version as simplified in its caption or slide.
  A reference diagram shrunk onto a slide is unreadable, and an unmarked
  compact one misstates the model.

## Compile and check

Compile with `vendor/process-symbols/scripts/build.sh <figure.typ>` (Linux and
macOS) or `python vendor/process-symbols/scripts/build.py <figure.typ>` (also
Windows) from the root of the current checkout, verify fonts (`pdffonts` shows embedded Latin Modern CID Type 0C
and no Type 3), verify vector output (`pdfimages -list` shows no raster
images), and inspect a 200 dpi PNG (`pdftoppm -r 200 -png -singlefile`) for
label clearance and arrow routing. Commit `.typ` and `.pdf` together.

**Worktree-safe library paths:** resolve `vendor/process-symbols/` from the
current repository or worktree root (for example `cd "$(git rev-parse
--show-toplevel)"` before building), and import it with a relative or
root-relative path such as `/vendor/process-symbols/lib.typ`. Never point a
figure, script, or symlink at an absolute path into another checkout. The build
sets the Typst root to the working directory, so an absolute path to the main
checkout fails or compiles another branch's library in a linked worktree.
