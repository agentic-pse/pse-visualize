# LaTeX-native figures

Use this reference when a scientific or engineering figure may be rendered
inside LaTeX, or when choosing among code-first diagram and plot tools. TikZ is
the readable drawing layer over PGF. PGFPlots is the table- and axis-oriented
plotting layer over TikZ and PGF. Raw PGF is an implementation layer; use it
only when TikZ cannot express a required extension, not as a separate public
workflow stage.

See [latex-layout-and-qa](latex-layout-and-qa.md) for engine, preamble, package,
library, and document-profile decisions. This reference owns figure backend,
source, geometry, copyable TeX recipes, and rendering rules.

## Choose the backend

| Backend | Choose it for |
| --- | --- |
| `process-symbols` | PFDs, BFDs, named equipment ports, and unit internals. |
| [`fletcher`](https://typst.app/universe/package/fletcher/) | Typst-native workflow, block, and model-architecture diagrams with nodes and arrows. |
| [`lilaq`](https://lilaq.org/docs/examples/plot-data-from-csv) | Native Typst vector plots of retained CSV data. |
| [`alchemist`](https://typst.app/universe/package/alchemist/) / [`molchemist`](https://typst.app/universe/package/molchemist) | Hand-authored skeletal formulas in Alchemist; SMILES or Molfile/SDF to vector structure in Molchemist. |
| [RDKit](https://rdkit.org/docs/GettingStartedInPython.html) | Batch or cross-document SMILES-to-SVG with `Chem.MolFromSmiles` and `MolDraw2DSVG`. Inspect identity, charge, and stereochemistry in the generated drawing. |
| [D2](https://d2lang.com/tour/layouts/) | Auto-layout of software, data pipelines, and systems. Start with `d2 --layout=elk input.d2 output.svg`; select `tala` when its placement features help. Retain the source and chosen engine. |
| [Graphviz](https://graphviz.org/docs/outputs/svg/) | Incidence, dependency, and topology graphs from retained adjacency, for example `dot -Tsvg graph.dot -o graph.svg`. |
| `tikz` / `pgfplots` | LaTeX-native geometry, meshes, equations, trees, equivalent circuits, and table-driven plots. |
| Python / Matplotlib | Statistical, dense, or specialized plots from retained values. |

Use `pse-visualize:flowsheet` for PFDs, BFDs, and unit-model diagrams; use `pse-visualize:tikz` for
LaTeX-native diagrams or table-driven PGFPlots figures; use `pse-visualize:plot` to select
the backend when the user asks for a figure without specifying one. Consult each
external tool's linked documentation for package-specific installation and
syntax.

- **Settle conceptual taxonomy in text before drawing:** before drawing a
  discipline map, scope diagram, or conceptual schematic, agree on its
  categories, hierarchy, and scope boundaries in plain text. Drawing a
  conceptual figure before its structure is settled turns disagreements about
  scope into expensive redraw loops.
- Every backend here draws native vectors; for imagery of physical equipment,
  facilities, or materials, follow **Real photographs or native vectors, not
  AI-generated images** in [plotting](plotting.md#visual-defaults).

## Source and data requirements

- Keep diagram source under `docs/pse/latex/figures/tikz/` and PGFPlots
  source under `docs/pse/latex/figures/pgfplots/`.
- Keep retained publication outputs under `docs/pse/latex/figures/`,
  normally in `generated/`. Keep disposable compilation files under
  `docs/pse/latex/builds/`.
- Keep authoritative analysis results under the project analysis directory.
  A PGFPlots source reads an explicit retained table or a reviewed publication
  snapshot; it never reruns the scientific model.
- Use `\addplot table` with named columns for computed or measured values.
  Use `\addplot expression` only for a declared analytic relationship whose
  equation is already part of the scientific record.
- Do not put fitted coefficients, digitized values, or large data arrays in
  figure source as unexplained literals.
- A figure record should identify its question, backend, source table, columns,
  units, series roles, output path, and claim or analysis question it
  supports.

## Shared styles and semantics

Load `docs/pse/latex/figures/styles.tex` after TikZ, PGFPlots, and any optional
recipe packages (`tcolorbox`, `forest`, `circuitikz`). Copy the starter styles
from `../../assets/visualize/project/latex/figure-styles.tex` during repository
setup and revise them only with a project-level design decision. The shipped
styles guard optional package blocks so callers of the base TikZ/PGFPlots
starter incur no extra package requirements.

For multi-panel TikZ sources, use the starter `pse panel frame` and
`pse panel caption` styles with a named `local bounding box`; do not maintain
panel frames from a partial list of coordinates.

Use semantic styles such as `pse model`, `pse data`, `pse reference`, and
`pse uncertainty`; do not select colors independently in every figure. A
continuous model or fit is a line. Observations and reference values are
points, normally `o` or `x`. Use line style, marker, and width differences in
addition to color, and do not rely on red versus green alone.

## Copyable TeX recipes

Load each recipe's package and libraries in the caller preamble before
`\input{docs/pse/latex/figures/styles.tex}`. Load only the PGFPlots libraries
actually used by the document (`groupplots` and/or `ternary`), and load
`\usetikzlibrary{arrows.meta}` when using arrow tips in trees or diagrams.

### Takeaway and equation callouts (`tcolorbox`)

Preamble: `\usepackage{tcolorbox}` before `\input{styles.tex}`.

```latex
\begin{tcolorbox}[pse takeaway, title={Design takeaway}]
  Heat integration reduces external steam duty by 28\% at the pinch approach
  ($\Delta T_{\min} = 10\,\mathrm{K}$).
\end{tcolorbox}

\begin{tcolorbox}[pse equation, title={Differential column balance}]
  \[
    \frac{\mathrm{d}(G y_i)}{\mathrm{d}z} = -K_G a \,(p_i - p_i^*)
  \]
\end{tcolorbox}
```

### Superstructure and decision tree (`forest`)

Preamble: `\usepackage{tikz}`, `\usetikzlibrary{arrows.meta}`, `\usepackage{forest}` before `\input{styles.tex}`.

```latex
\begin{forest}
  pse decision tree
  [Feed conditioning
    [Clarification
      [Membrane\\polishing]
      [Ion exchange]
    ]
    [Thermal\\evaporation
      [Single effect]
      [Mechanical vapor\\recompression]
    ]
  ]
\end{forest}
```

### RC equivalent circuit (`circuitikz`)

Preamble: `\usepackage{circuitikz}` before `\input{styles.tex}`. The same
topology models a one-time-constant thermal network by replacing
$(R_\mathrm{s}, R_\mathrm{ct}, C_\mathrm{dl})$ with
$(R_\mathrm{cond}, R_\mathrm{conv}, C_\mathrm{th})$.

```latex
\begin{circuitikz}[pse circuit]
  \draw (0,0) node[left] {In}
    to[R, l=$R_\mathrm{s}$, o-] (2.2,0) coordinate (mid)
    -- (2.2,0.85) to[R, l=$R_\mathrm{ct}$] (5.0,0.85) -- (5.0,0)
    (mid) -- (2.2,-0.85) to[C, l_=$C_\mathrm{dl}$] (5.0,-0.85) -- (5.0,0)
    to[short, -o] (6.2,0) node[right] {Out};
\end{circuitikz}
```

### Two-panel comparison (`pgfplots` `groupplots`)

Preamble: `\usepackage{pgfplots}`, `\pgfplotsset{compat=1.18}`,
`\usepgfplotslibrary{groupplots}` before `\input{styles.tex}`. Supply a retained
CSV table with named columns.

```latex
\begin{tikzpicture}
  \begin{groupplot}[
    pse group axis,
    group style={group size=2 by 1, horizontal sep=18mm},
    width=0.44\linewidth,
    height=4.4cm,
    xlabel={$T$ (K)},
  ]
    \nextgroupplot[ylabel={Conversion (--)}, legend pos=south east]
      \addplot[pse model] table[col sep=comma, x=T_K, y=conv_model] {retained_sweep.csv};
      \addplot[pse data] table[col sep=comma, x=T_K, y=conv_obs] {retained_sweep.csv};
      \legend{Model, Obs.}
    \nextgroupplot[ylabel={Selectivity (--)}]
      \addplot[pse model] table[col sep=comma, x=T_K, y=sel_model] {retained_sweep.csv};
      \addplot[pse data] table[col sep=comma, x=T_K, y=sel_obs] {retained_sweep.csv};
  \end{groupplot}
\end{tikzpicture}
```

### Ternary composition diagram (`pgfplots` `ternary`)

Preamble: `\usepackage{pgfplots}`, `\pgfplotsset{compat=1.18}`,
`\usepgfplotslibrary{ternary}` before `\input{styles.tex}`. Declare the
composition basis (mole or mass fraction) on the labels and in the caption.

```latex
\begin{tikzpicture}
  \begin{ternaryaxis}[
    pse ternary axis,
    xlabel={Solvent $x_A$ (mol/mol)},
    ylabel={Solute $x_B$ (mol/mol)},
    zlabel={Diluent $x_C$ (mol/mol)},
    legend pos=north east,
  ]
    \addplot3[pse model] table[col sep=comma, x=xA, y=xB, z=xC] {retained_binodal.csv};
    \addplot3[pse data] table[col sep=comma, x=xA_obs, y=xB_obs, z=xC_obs] {retained_tie.csv};
    \legend{Binodal model, Measured}
  \end{ternaryaxis}
\end{tikzpicture}
```

## Preamble and compilation

Load `tikz`, only the TikZ libraries required by the source, and `pgfplots` in
the manuscript preamble. Set an explicit `compat` value matching the installed
PGFPlots version. Build through the repository's LaTeX wrapper after the
approved bibliography snapshot is current, and write the PDF to the project's
`builds/` directory.

Figure source bodies should be inserted inside a LaTeX `figure` environment
with `\centering`, a caption, and a label when they are manuscript figures.
Standalone previews may use the same body with a small wrapper document so the
manuscript preamble and figure styles are exercised by the preview.

TikZ externalization is an optional performance mode for expensive figures. Use
stable names and a controlled build script; generated cache files belong in
`builds/`, not beside the source. Do not enable arbitrary `shell-escape`,
`\addplot shell`, gnuplot calls, or `\write18` in ordinary figure source.

## Geometry rules

### Reserve label zones

- Place labels in named zones above, below, or beside the drawing — never across a pipe, stream, axis, or equipment symbol.
- Anchor labels to named nodes or explicit zone coordinates (`anchor=west` / `anchor=east` so text grows away from the drawing). Move explanatory prose to the caption.
- Add explicit bounding-box clearance when a caption or neighboring figure can approach the lowest node:

```latex
\path ([yshift=-4mm]current bounding box.south) node[inner sep=0] {};
```

### Route connectors as a separate layer

- Choose start and end anchors before drawing connectors; route around node interiors and label zones.
- Draw background regions first or on a background layer, and draw connectors before foreground nodes when paths might cross node text.
- Treat a crossing as intentional only when it has named meaning (mark or bridge it); otherwise reroute. Prefer named nodes and relative placement over one-width coordinates.
- Anchor every arrow to its true source and target so that proximity never implies a false transition between adjacent elements.
- Omit redundant software-wrapper bubbles that add no physical or algorithmic distinction; they add nodes and arrows without adding meaning.

### Prefer one semantic demonstration per panel

- Give independent concepts separate subfigures, panels, or table cells with their own `tikzpicture` coordinate systems; within one focused panel, put independent examples on separate rows.
- Keep visible gutters between cells and fitted backgrounds (shared borders collapse after Beamer scaling).
- Name each fitted background node built from a `local bounding box` around the complete panel content (including path extrema, control points, arrows, and stroke width) and place its caption relative to `.south` with at least 3 mm clearance:

```latex
\begin{tikzpicture}
  \begin{scope}[local bounding box=panel-content]
    % Named nodes and paths for one semantic demonstration.
  \end{scope}
  \begin{scope}[on background layer]
    \node[pse panel frame,fit=(panel-content)] (panel-frame) {};
  \end{scope}
  \node[pse panel caption,below=4mm of panel-frame.south]
    {Panel caption};
\end{tikzpicture}
```

### Design for the smallest output profile

Size a shared figure for the narrower of its article and Beamer placements first. `adjustbox` or `\resizebox` may enforce an outer limit, but scaling is not a repair for crowded geometry. Measure minimum clearance in the final PDF after scaling.

### Keep overlays bounded

`tikzmark` overlays require unique names, `remember picture,overlay`, and enough passes to stabilize. Route annotations toward the page interior and inspect the assembled page.

## Figure checks

Before returning a figure to `write`, `analyze`, or `review`:

1. Compile the figure and the assembled manuscript with the project command.
2. Check that every input, table, image, and output path exists.
3. Check quantities, units, scales, limits, legend roles, uncertainty, and
   point-versus-line semantics.
4. Inspect the rendered figure, including typography, clipping, overlap,
   contrast, and grayscale readability.
5. Confirm that the rendered values match the retained table and that the
   figure does not imply precision, interpolation, or agreement beyond the
   evidence.

Record two separate review outcomes. Scientific logic is `exact` when the
geometry or values are authoritative, `schematic` when declared simplification
is intentional, `needs-source` when support is missing, and `failed` when the
visual contradicts the evidence. Layout disposition is `keep`, `simplify`,
`split`, or `reject`. A compiled figure with either outcome unreviewed is not
ready to return.

Official references: [PGF/TikZ](https://ctan.org/pkg/pgf), the
[TikZ and PGF manual](https://tikz.dev/), and the
[PGFPlots manual](https://tikz.dev/pgfplots/tutorial1).

For label zones, connector routing, bounding-box clearance, profile-width
checks, text-to-vector clearance, package lookups (`kpsewhich` / `texdoc`), and
page-by-page raster inspection, read [latex-layout-and-qa](latex-layout-and-qa.md).
