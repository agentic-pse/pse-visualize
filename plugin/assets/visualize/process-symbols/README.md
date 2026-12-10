# Process symbols

Shared Typst and CeTZ symbols for paper flowsheets and unit-model diagrams.
The [gallery PDF](gallery.pdf) labels every anchor, equipment state, and cutaway
internal. The examples show
[lithium extraction routes](examples/lithium-routes.pdf), a
[packed absorber cutaway and extraction cascade](examples/absorber-cascade.pdf),
and a [highlighted water-treatment train with an H&MB table](examples/highlighted-hmb.pdf).

## Use in a LaTeX paper

Vendor the files below from `assets/visualize/process-symbols/` in the installed
`pse` plugin into `vendor/process-symbols/` in the paper repository:

```sh
mkdir -p vendor/process-symbols/scripts
cp "$PSE_PLUGIN_ROOT/assets/visualize/process-symbols/"{lib.typ,symbols.typ,typst.toml} vendor/process-symbols/
cp "$PSE_PLUGIN_ROOT/assets/visualize/process-symbols/scripts/"{build.py,build.sh} vendor/process-symbols/scripts/
```

On native Windows, copy the same files with Explorer or `Copy-Item`.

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

Run one of these from the paper root:

```sh
vendor/process-symbols/scripts/build.sh process.typ                # Linux and macOS
python vendor/process-symbols/scripts/build.py process.typ         # Linux, macOS, and Windows (Python 3.11+)
python vendor/process-symbols/scripts/build.py --check process.typ # Compile and verify embedded Latin Modern fonts and vector-only output
```

Both use a Typst 0.15 or newer already on `PATH`, then
`~/.local/bin/typst-0.15.1` (`typst-0.15.1.exe` on Windows). They find Latin
Modern Roman and Math through `kpsewhich` (TeX Live, TinyTeX, or MiKTeX). When no
usable Typst exists, `build.sh` downloads the digest-checked 0.15.1 release on
x86-64 or ARM64 Linux and macOS; `build.py` prints an install hint and downloads
it (also on Windows) only with `--download`. Set `PSE_USE_PINNED_TYPST=1` to
build with 0.15.1 even when another Typst is on `PATH`. `build.py` also accepts
`--font-path DIR` for Latin Modern without a TeX installation, and `--check`
runs Poppler's `pdffonts` and `pdfimages -list` against the compiled PDF. Typst
fetches the pinned CeTZ 0.5.3 package on first use.
Commit the figure's `.typ` and vector `.pdf` together. Include the PDF with
`\includegraphics[width=\linewidth]{process.pdf}` from a LaTeX document using
`graphicx`.

## Available symbols

All equipment functions, `process-block`, `control-loop`, `unit-label`, and
packed-column cutaway primitives accept `state: "normal"` (`"normal"`,
`"active"`, or `"muted"`). `"active"` draws a 1.25 pt blue outline (`#0072B2`),
blue details, and pale blue fill (`#EAF5FB`); `"muted"` uses normal stroke
widths in muted gray (`#727C84`/`#8A949C`), near-white fill (`#F7F8F9`), and
dark-gray labels (`#525C64`). State changes keep identical unit geometry and
port anchors so successive highlighted views share one source function.

- **Core chemical engineering units:** `heat-exchanger` (`inlet`, `outlet`, `utility-in`, `utility-out`), `plate-exchanger(at, name, drop: 40)` (`cold-inlet`, `cold-outlet`, `hot-inlet`, `hot-outlet`), `condenser` (`vapor-inlet`, `liquid-outlet`, `utility-in`, `utility-out`), `reboiler` (`liquid-inlet`, `vapor-outlet`, `utility-in`, `utility-out`), `flash-drum` (`feed`, `vapor`, `liquid`), `distillation-column` (`feed`, `distillate`, `bottoms`), `reactor` (`inlet`, `outlet`), `cstr` (`inlet`, `outlet`, `utility-in`, `utility-out`), `fixed-bed` (`inlet`, `outlet`), `furnace` (`inlet`, `outlet`, `fuel-inlet`, `air-inlet`, `flue-outlet`), `pump` (`inlet`, `outlet`), `compressor` (`inlet`, `outlet`), `turbine` (`inlet`, `outlet`, `shaft-out`), `valve` (`inlet`, `outlet`), `mixer` (`inlet-1`, `inlet-2`, `outlet`), and `splitter` (`inlet`, `outlet-1`, `outlet-2`).
- **Columns, extraction, membrane, electrochemical, and solids units:** `packed-column`, `mixer-settler`, `stirred-tank`, `membrane` (`feed`, `retentate`, `permeate`), `electrolyzer` (`water-inlet`, `hydrogen-outlet`, `oxygen-outlet`, `power-in`), `cake-filter`, `precipitation-tank`, `clarifier` (`inlet`, `outlet`, `solids-outlet`), `cyclone` (`inlet`, `gas-outlet`, `solids-outlet`), `evaporator`, `crystallizer`, `dryer` (`inlet`, `outlet`, `vapor-outlet`), and `mill` (`inlet`, `outlet`).
- **Packed-column cutaway internals:** pass `internals: auto` (default bed), `internals: none` (empty shell), or `internals: state => { ... }` to `packed-column` while preserving all seven anchors. Centered internal primitives are `column-distributor(at, width: 50)`, `packing-bed(at, width: 50, height: 24)`, `demister(at, width: 50, height: 6)`, and `dz-slice(at, width: 50, height: 8, label: $dif z$)`.
- **Orthogonal routing and crossing breaks:** `ortho-stream(start, end, via: (), first: "horizontal", kind: "aqueous", dashed: false, breaks: ())` connects 2-D points and named CeTZ anchors with orthogonal elbows and one terminal arrow. Pass `crossing-bridge(at, gap: 6)` entries in `breaks` to open a real gap on the thinner stream (or vertical stream at equal weights).
- **H&MB stream badges and tables:** `hmb-data(rows)` normalizes Typst `csv(path, row-type: dictionary)` or `json(path)` rows keyed by unique nonblank `stream_id`. `stream-badge(at, id, data, shape: "diamond")` verifies `id` against `data` before drawing a `"diamond"` or `"circle"` badge; `stream-number(at, id)` remains available for standalone labels. `hmb-table(data, columns, ids: auto)` renders a native Typst table from `(field, heading)` pairs with em dashes for blanks or nulls and preserved string precision.
- **BFD and minimal control helpers:** `process-block(at, name, body)` (`inlet`, `outlet`, `top`, `bottom`; 0.75 pt ISO 10628-1 style BFD frame) and `control-loop(at, tag)` + `signal-line(..points)` (thin dashed signal lines for primary `TIC`/`PIC`/`FIC`/`LIC` loops only).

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
- Connect streams from outlet to inlet using named anchors and `ortho-stream`
  with explicit `via` waypoints and `crossing-bridge` breaks where lines cross.
  The package re-exports CeTZ's `draw` for figure annotations and layout lines.

## Add a symbol

Define a function `symbol(at, name, state: "normal")` in [symbols.typ](symbols.typ).
Use a named CeTZ `draw.group`, translate to `at`, and apply `state-palette(state)`
to outlines, details, fills, and text. Place named inlet and outlet anchors on
the equipment boundary and use descriptive names for secondary ports. Export the
function in [lib.typ](lib.typ) and add it with its anchors to [gallery.typ](gallery.typ).

Run this loop from `process-symbols/` to rebuild and verify the gallery and examples:

```sh
for figure in gallery examples/lithium-routes examples/absorber-cascade examples/highlighted-hmb; do
  python3 scripts/build.py --check "$figure.typ"
  pdftoppm -r 200 -png -singlefile "$figure.pdf" "$figure"
done
```

Check the PNGs in color and grayscale for label clearance and stream routing.
`build.py --check` enforces embedded Latin Modern fonts, zero Type 3 fonts, and
zero raster images.
