# Figure doctrine

Use figures to expose a scientific comparison, not to decorate a result. Start
with the question, intended use, quantity and units, data authority,
uncertainty, and role of each series. Include a comparison limit only when a
named source, standard, regulation, repository decision, or investigator
supplies it.

## Figure purpose and hierarchy

The primary figure directly answers the scientific question. For an ordinary
model-versus-observation comparison, place the physical independent quantity
on the horizontal axis and the measured response on the vertical axis. Show
observations as points and a retained continuous model relationship as a line.

**Natural physical orientation:** a spatial coordinate runs in its physical
direction. Position along a column or reactor is the independent quantity on
the horizontal axis, increasing from bottom to top or inlet to outlet in the
model's own direction, and keeps that direction in every panel; when the plot
sits beside a drawn vertical column, height may run up the vertical axis to
match it. A reversed or rotated coordinate makes the reader mentally flip the
equipment before reading the profile.

Parity, residual, influence, sensitivity, and convergence figures are
diagnostics. Keep them secondary unless the scientific question concerns that
diagnostic; a deviation or parity figure is primary evidence when the claim is
accuracy over a data set. **Plot the quantity that exposes the error** (Mathias
2017, guidelines of the JCED editors): for phase-equilibrium data, chart
distribution coefficients, relative volatilities, or percent deviations so the
key result is seen at a glance; charts of state conditions make agreement look
good and hide errors at low concentrations. Before rendering, state each figure’s question and unique comparison
in the existing figure record/caption or invoking-stage report, and compare it
with the other proposed figures. Every figure must show a comparison no other
figure shows. Remove or merge duplicate views and customary diagnostics that do
not constrain the claim; no new inventory file is needed. Review scientific
purpose, numerical fidelity, and layout as separate decisions.

When curves coincide, establish whether this is a supported finding, inadequate
resolution/encoding, or an unexplained numerical result. Preserve retained
values and diagnostic evidence. Route unexplained results to `pse:diagnose` when installed and missing justified model evaluations to `pse:analyze` when installed (otherwise report the unresolved discrepancy and missing evaluations directly). Deleting a view never
resolves its unexplained result.

## Series semantics

- A model, fit, interpolation, or other predicted relationship is a line only
  when retained evaluations establish its continuity across the displayed
  domain. Predictions available only at observation coordinates remain
  discrete points unless Analyze retains a justified sweep or interpolation.
- Real observations, experiments, literature values, or reference samples are points, normally `o` or `x` markers. Do not connect unordered observations.
- Connect observations only for an ordered trajectory, such as time, distance, a parameter sweep, or another sequence where the segment has scientific meaning.
- Show uncertainty with intervals, error bars, or bands when it changes the interpretation. State what the uncertainty represents.

## Chart selection

Put quantities with different meanings in separate panels.

Avoid bar charts for continuous scientific comparisons. Prefer a line plus `o`/`x` observations, or points with intervals. Bars are acceptable for inherently categorical counts, compositions, or histogram bins when their baseline and category widths are meaningful; record that reason. Do not use 3-D perspective when a 2-D projection communicates the quantity faithfully.

- **No stacked or overlapping bars:** do not stack series or transition colors
  within a single bar; use grouped single-color bars on a shared baseline,
  separate panels, a cost-bridge waterfall for additive breakdowns, or a table.
  Only the bottom segment shares a common baseline, so upper and overlapping
  segments force mental subtraction, crowd labels, and are hard to compare
  across categories.
- **One encoding per quantity:** do not combine dots and bars for the same
  values, such as dots on top of bars or bars capped by markers. Two encodings
  of one quantity suggest two quantities.
- **No identical-panel grids:** do not tile a diagnostic per case when the
  panels look alike; show one representative panel, overlay the cases, or
  tabulate the summary, and keep only panels that show a difference. A reader
  cannot find the comparison in a grid of matching panels.
- **Prototype hero figures side by side (optional):** for a hero process
  diagram or chart that will lead a paper or talk, render two or three candidate
  layouts from the same retained values, compare them at placement size, and
  lock one before polishing. Choosing between visible candidates is faster than
  revising one layout repeatedly.

## Visual defaults

Use a high-contrast, color-vision-safe palette. The shared default uses
`#0072B2`, `#D55E00`, `#009E73`, and `#CC79A7`, matching the first four colors
in the PGFPlots starter. These meet 3:1 against white; the starter’s gold
`#E69F00` and sky `#56B4E9` do not. These are series colors, not automatic text
colors: ordinary text should meet 4.5:1 contrast and large text or essential
non-text marks should meet 3:1 against the actual background. Combine color
with marker, dash, or line-width differences; never rely on color alone or
red/green alone. Keep text, markers, and lines legible in print and grayscale.
Light uncertainty fills need a distinguishable boundary or another readable
encoding when the boundary conveys essential information.

Label every axis with the quantity and unit in the venue's form, such as
$T/\mathrm{K}$ or $T$ (K), and keep one form throughout; a symbol used on an
axis is defined in the caption. Continuous fields use
perceptually uniform, ordered colour maps readable in grayscale (Crameri et al.
2020; [sources](literature-sources.md)). Use linear axes by default, and use log or symlog only when multiplicative behavior, orders of magnitude, or signed dynamic range makes the linear view misleading. Keep legends, grids, annotations, and significant digits purposeful.

- **Real photographs or native vectors, not AI-generated images:** use sourced
  real-world photographs for physical equipment, facilities, or materials and
  native vector primitives (TikZ, CeTZ, Matplotlib) for diagrams and plots; do
  not insert AI-generated raster images into scientific figures or slides.
  Generated imagery introduces unverifiable geometry, text artifacts, and
  synthetic texture that undermine credibility beside real data.

## Matplotlib style and sizing

An existing project style wins. Otherwise copy
`assets/visualize/project/matplotlib/pse.mplstyle` from the plugin once to the
established shared figure-style owner, defaulting to
`docs/pse/figures/pse.mplstyle` when none exists. Resolve its path from
the rendering script or project root, never the current working directory or a
user-specific plugin-cache path. Preserve and customize the project copy; do
not overwrite it on later Setup or install it globally. Record the adopted
source commit alongside existing figure provenance, without a new metadata
file. Project style changes remain project-level decisions.

Load the project style as shown below and apply placement settings inside
that scope. The default cycle distinguishes groups, not scientific
roles. For a simple model/data/reference comparison, retain the TeX semantics:
blue continuous model with `marker="None"`, orange open-circle observations
with `linestyle="None"`, green `x` reference points with `linestyle="None"`,
and sky uncertainty fill whose meaning is stated.

For several temperatures or datasets, derive one stable group-to-style mapping
from `plt.rcParams["axes.prop_cycle"]` and reuse it across panels and
model/observation pairs. Suppress curve markers and observation lines
explicitly. With `scatter`, pass the mapping’s marker and color explicitly;
the line property cycle does not rotate scatter markers. If dashes encode
candidate versus reference model, use panels or another explicit encoding for
temperature rather than assigning two meanings to the same dash pattern.
Four entries are a deliberate default, not a four-group limit on science. For
more than four overlapping groups, split into meaningful panels or explicitly
extend the project mapping and recheck it; never silently wrap identities in
one legend.

Start manuscript figures at actual placement width: for example, 3.4 × 2.55
inches for one column or 6.8 × 3.8 inches for a full-width comparison. Keep the
same point sizes when increasing width; increase height or divide panels
instead of shrinking text.

For a 16:9 deck, use actual slide and figure-slot dimensions; every plot need
not be 16:9. On a conventional 13.33 × 7.5 inch slide, copy the optional
projection overlay `assets/visualize/project/matplotlib/pse-deck.mplstyle`
beside `pse.mplstyle`: it sets a 12 × 5 inch slot, 22 pt font/labels, 24 pt
title, 20 pt ticks/legend, 2.5 pt lines, and 8 pt markers. For a 16:9 Beamer
frame (16 × 9 cm), copy `assets/visualize/project/matplotlib/pse-beamer.mplstyle`
instead: it sets the full 14.5 cm `\textwidth` of
`assets/visualize/project/beamer/deck-header.tex` by a 6 cm slot (5.71 × 2.36 inches),
10 pt font/labels, 11 pt title, 9 pt ticks/legend, 1.5 pt lines, and 5 pt
markers, so `\includegraphics[width=\textwidth]` places it at 1:1 and a
customized manuscript base cannot shrink slide text. For another canvas, scale
slot dimensions and point sizes by slide width, then check the composed slide. A 12 × 6.75 inch full-slide
figure is appropriate only if its slot permits it. The actual theme or journal
can require different settings. See [slide-decks](slide-decks.md) for sizing
slide text and checking the composed deck.

For Latin Modern serif parity with LaTeX or Typst documents without slow
`text.usetex`, copy the optional overlay
`assets/visualize/project/matplotlib/pse-serif.mplstyle` (`font.family: serif`,
`font.serif: Latin Modern Roman, DejaVu Serif`, `mathtext.fontset: cm`,
`text.usetex: False`) and call `register_latin_modern()` from the copyable
helper `assets/visualize/pse_plots.py` before rendering. That helper locates the
regular, italic, bold, and bold-italic Latin Modern Roman OTF faces via
`kpsewhich` and registers them for the current process, returning `False` when
unavailable so figures fall back cleanly to `DejaVu Serif`. Apply only the
needed overlays after the project base style:

```python
from pathlib import Path
import matplotlib.pyplot as plt
from pse_plots import register_latin_modern, style_paths

# Example script lives in <project>/scripts/.
project_root = Path(__file__).resolve().parents[1]
styles = project_root / "docs/pse/figures"
base = styles / "pse.mplstyle"
deck = styles / "pse-deck.mplstyle"
serif = styles / "pse-serif.mplstyle"

with plt.style.context(base):
    fig, ax = plt.subplots()  # manuscript single column
    # Render retained values here, with explicit scientific roles.

register_latin_modern()  # True when Latin Modern Roman resolves; else DejaVu Serif fallback
with plt.style.context([base, deck, serif]):
    fig, ax = plt.subplots()  # conventional 12 x 5 inch slide slot with Latin Modern text

with plt.style.context(style_paths(styles, "beamer")):  # also "article", "deck", "serif"
    fig, ax = plt.subplots()  # 14.5 x 6 cm Beamer \textwidth slot, placed at 1:1
```

For Matplotlib PDF figures, default to `pdf.fonttype: 42` for TrueType embedding.

## Copyable plot recipes and optional packages

For recurring chemical-engineering chart patterns, copy
`assets/visualize/pse_plots.py` (Matplotlib and standard library only) into the
project's figure utilities. Each chart helper draws into a caller-owned `Axes`
and returns it while the caller supplies labels, units, and retained values:

- `cost_bridge(ax, base, changes, *, start_label="Base", end_label="Total")`:
  TEA cost-bridge waterfall from base through ordered `(label, signed_delta)`
  changes to the computed closing total, with hatched savings and solid
  increases that stay distinct in grayscale.
- `tornado(ax, cases, *, baseline, regimes=())`: horizontal sensitivity range
  chart sorted by decreasing span (preserving source order on ties), with
  distinct low-case and high-case endpoint markers, a baseline line, and
  optional retained `(label, lower, upper)` regime bands on the result axis.
- `gallery_pages(items, draw_panel, *, rows=2, cols=2, figsize=None)`: yields
  paginated grid figures in input order, hiding unused axes on the last page so
  the caller controls PDF or per-page export and closes figures.
- `benchmark_comparison(ax, cases, *, reference=None)`: categorical
  `(label, value, lower, upper)` points in input order with optional absolute
  intervals and one explicitly supplied `(label, value)` reference line in a
  common unit and basis.

Keep specialized third-party plotting libraries as optional imports inside
project recipes rather than required plugin dependencies:

- [adjustText](https://adjusttext.readthedocs.io/en/stable/): relax overlapping
  point annotations in one pass per axes after final figure layout is settled.
- [matplotlib-label-lines](https://github.com/cphyc/matplotlib-label-lines):
  place direct curve labels at explicit in-domain positions instead of crowded
  multi-curve legends.
- [mpltern](https://mpltern.readthedocs.io/en/latest/): ternary composition
  plots in Python; declare the composition basis (mole or mass fraction) on the
  axes and in the caption.
- [sankeyflow](https://github.com/riley-x/SankeyFlow): mass or energy flow
  Sankey diagrams drawn from retained, independently checked stream balances.

## Reproducible outputs

Generate data and render figures in separate stages. The render stage reads an exact plotted-data snapshot and does not rerun an expensive model. Keep the vector/raster figure, exact plotted values, and provenance together in the project’s established results layout. Re-rendering must be deterministic and must not change the underlying scientific result.

Inspect the exported output at its intended physical placement size and in
grayscale, including the composed manuscript page or slide when available.
Check shared figures at their narrowest placement. Verify group identities,
marker shapes, dashes, legend entries, units, uncertainty, and the main
comparisons remain readable, with no clipping or overlap. Convert the rendered
image to grayscale; Matplotlib’s grayscale style changes the encodings being
tested and cannot substitute for this check. Repair layout or encoding and
rerender as needed; unresolved scientific meaning returns to `pse:diagnose` when installed (otherwise report the unresolved discrepancy directly).
Report size, output, and check result in the existing handoff. An automated draw
or PNG existence check is not visual acceptance.

## Review questions

Can a reader identify the question, units, source roles, fit, observations, uncertainty, scale, and limitation without guessing? Does the figure support the stated claim, or does it imply interpolation, precision, or agreement that the data do not establish?

When a named intended-use limit exists, compare the displayed result with it
and report the relation. Otherwise report the actual comparison, uncertainty,
and diagnostics without inventing a pass/fail classification. Plotting exposes
the evidence but does not judge the analysis. An unexplained pattern,
unsupported continuous-looking curve, or conflict with the retained values
returns to Analyze or Diagnose before document work continues.
