# Process symbols

Shared Typst and CeTZ symbols for paper flowsheets and unit-model diagrams.
The [gallery PDF](gallery.pdf) labels every anchor. The examples show
[lithium extraction routes](examples/lithium-routes.pdf) and a
[packed absorber and extraction cascade](examples/absorber-cascade.pdf).

## Use in a LaTeX paper

Vendor the files below from `assets/visualize/process-symbols/` in the installed
`pse` plugin into `vendor/process-symbols/` in the paper repository:

```sh
mkdir -p vendor/process-symbols/scripts
cp "$PSE_PLUGIN_ROOT/assets/visualize/process-symbols/"{lib.typ,symbols.typ,typst.toml} vendor/process-symbols/
cp "$PSE_PLUGIN_ROOT/assets/visualize/process-symbols/scripts/build.sh" vendor/process-symbols/scripts/
```

Create the standalone figure source at the paper root, or adjust the relative
import from its directory. Give each equipment instance a unique name and
connect ports with CeTZ's `"instance.anchor"` syntax.

```typst
#import "vendor/process-symbols/lib.typ": aqueous-stream, flowsheet, stirred-tank, unit-label
#set page(width: auto, height: auto, margin: 6pt)
#flowsheet({
  stirred-tank((40, 0), "tank")
  aqueous-stream((0, 0), "tank.inlet")
  aqueous-stream("tank.outlet", (80, 0))
  unit-label((40, -20), [Stirred tank])
})
```

Run `vendor/process-symbols/scripts/build.sh process.typ` from the paper root.
The script finds Latin Modern Roman and Math through `kpsewhich` (TeX Live or
TinyTeX) and installs Typst 0.15.1 at `~/.local/bin/typst-0.15.1` on x86-64 or
ARM64 Linux when needed. Typst fetches the pinned CeTZ 0.5.3 package on first use.
Commit the figure's `.typ` and vector `.pdf` together. Include the PDF with
`\includegraphics[width=\linewidth]{process.pdf}` from a LaTeX document using
`graphicx`.

## Available symbols

- **Core chemical engineering units:** `heat-exchanger` (`inlet`, `outlet`, `utility-in`, `utility-out`), `flash-drum` (`feed`, `vapor`, `liquid`), `distillation-column` (`feed`, `distillate`, `bottoms`), `reactor` (`inlet`, `outlet`), `pump` (`inlet`, `outlet`), `compressor` (`inlet`, `outlet`), `valve` (`inlet`, `outlet`), `mixer` (`inlet-1`, `inlet-2`, `outlet`), and `splitter` (`inlet`, `outlet-1`, `outlet-2`).
- **Columns, extraction, and solids units:** `packed-column`, `mixer-settler`, `stirred-tank`, `cake-filter`, `precipitation-tank`, `evaporator`, and `crystallizer`.
- **BFD, stream-numbering, and minimal control helpers:** `process-block(at, name, body)` (`inlet`, `outlet`, `top`, `bottom`; 0.75 pt ISO 10628-1 style BFD frame), `stream-number(at, id)` (diamond or `shape: "circle"` stream badge), and `control-loop(at, tag)` + `signal-line(..points)` (thin dashed signal lines for primary `TIC`/`PIC`/`FIC`/`LIC` loops only).

See [gallery.pdf](gallery.pdf) for every port position and anchor name.

## Figure style

- Use `flowsheet` for 8.5 pt Latin Modern Roman text and Latin Modern Math.
  Canvas units are points. Label equipment in bold beneath the symbols using
  `unit-label`. Aim for about 17 cm wide and under 11 cm high for full-width
  figures, with clear space around labels and arrows.
- Use `aqueous-stream` for solid blue (`#0072B2`), `organic-stream` for dashed
  orange (`#D55E00`), `gas-stream` for short-dashed violet (`#6F4C9B`), and
  `utility-stream` for thin gray (`#68747C`) utilities and reagents.
  Use `aqueous-stream(..., dashed: true)` for a mother-liquor purge.
- Route streams from outlet to inlet using named anchors and add bends with
  CeTZ coordinates when needed. The package re-exports CeTZ's `draw` for figure
  annotations and layout lines.

## Add a symbol

Define a function `symbol(at, name)` in [symbols.typ](symbols.typ). Use a named
CeTZ `draw.group`, translate to `at`, and use the existing outline, detail and
fill styles. Place named inlet and outlet anchors on the equipment boundary
and use descriptive names for secondary ports. Export the function in
[lib.typ](lib.typ) and add it with its anchors to [gallery.typ](gallery.typ).

Run this loop from the repository root to rebuild the gallery and both examples.

```sh
for figure in gallery examples/lithium-routes examples/absorber-cascade; do
  scripts/build.sh "$figure.typ"
  pdftoppm -r 200 -png -singlefile "$figure.pdf" "$figure"
  pdffonts "$figure.pdf"
done
```

Check the PNGs for label clearance and stream routing. The PDFs should list
embedded Latin Modern fonts and no Type 3 fonts.
