// PSE House Visual Presets for Typst + Touying (Okabe-Ito + Latin Modern).
// Single owner for presentation palette, font roles, and native CeTZ, Fletcher,
// and Lilaq styles. Process-symbol equipment colors and port anchors stay owned
// by `process-symbols/lib.typ`.

#import "@preview/fletcher:0.6.0" as fletcher
#import "@preview/lilaq:0.6.0" as lq

// --- Palette (Okabe-Ito colorblind-safe accents + Moloch-inspired neutrals) ---
#let pse-ink = rgb("#202830")
#let pse-slate = rgb("#23373B")
#let pse-muted = rgb("#5B6770")
#let pse-rule = rgb("#D6DCE0")
#let pse-surface = rgb("#F4F6F8")
#let pse-bg = rgb("#FFFFFF")

#let pse-blue = rgb("#0072B2")
#let pse-orange = rgb("#D55E00")
#let pse-green = rgb("#009E73")
#let pse-purple = rgb("#CC79A7")
#let pse-violet = rgb("#6F4C9B")

#let pse-blue-tint = rgb("#F3F9FD")
#let pse-orange-tint = rgb("#FEF5EE")
#let pse-green-tint = rgb("#ECF8F4")

// --- Latin Modern font roles ---
#let pse-font-sans = "Latin Modern Sans"
#let pse-font-serif = "Latin Modern Roman"
#let pse-font-mono = "Latin Modern Mono"
#let pse-font-math = "Latin Modern Math"

// --- Grayscale-distinct series definitions (color + dash + marker) ---
#let pse-series = (
  baseline: (color: pse-orange, dash: (5pt, 3pt), mark: "s"),
  modified: (color: pse-blue, dash: (7pt, 2.5pt, 1.5pt, 2.5pt), mark: "^"),
  optimal: (color: pse-green, dash: "solid", mark: "o"),
  reference: (color: pse-violet, dash: (1.8pt, 2.2pt), mark: "d"),
)

#let pse-series-stroke(key, thickness: 2.0pt, dash-scale: 1.0) = {
  let s = pse-series.at(key)
  let dash = if type(s.dash) == array {
    s.dash.map(d => d * dash-scale)
  } else {
    s.dash
  }
  (paint: s.color, thickness: thickness, dash: dash)
}

// --- Native CeTZ annotation helper (non-PFD schematics) ---
#let pse-cetz-box-style(accent: pse-blue, fill: pse-surface) = (
  fill: fill,
  stroke: 1.0pt + accent,
  radius: 4pt,
)

#let pse-cetz-arrow-style(color: pse-slate, thickness: 1.0pt, dash: "solid") = (
  stroke: (paint: color, thickness: thickness, dash: dash),
  mark: (end: "stealth", scale: 0.65),
)

// --- Native Fletcher 0.6.0 diagram presets (static diagrams on Touying 0.8.0) ---
#let pse-fletcher-diagram(spacing: (58pt, 24pt), text-size: 11.5pt, ..args) = {
  set text(font: pse-font-sans, size: text-size, fill: pse-ink)
  show math.equation: set text(font: pse-font-math)
  fletcher.diagram(
    spacing: spacing,
    node-corner-radius: 5pt,
    node-inset: 10pt,
    edge-stroke: 1.15pt + pse-slate,
    ..args,
  )
}

#let pse-fletcher-node(pos, title, body, accent: pse-blue, fill: pse-surface, width: 128pt, name: none) = {
  let content = {
    block(below: 5pt, text(weight: "bold", fill: accent)[#title])
    text(size: 0.91em, fill: pse-ink)[#body]
  }
  if name == none {
    fletcher.node(pos, width: width, fill: fill, stroke: 1.1pt + accent, content)
  } else {
    fletcher.node(pos, width: width, fill: fill, stroke: 1.1pt + accent, content, name: name)
  }
}

#let pse-fletcher-edge(from, to, label: none, style: "-|>", dashed: false, color: pse-slate, bend: 0deg, label-side: left, label-sep: 5pt) = {
  let stroke = if dashed {
    (paint: color, thickness: 1.1pt, dash: "dashed")
  } else {
    (paint: color, thickness: 1.15pt)
  }
  fletcher.edge(
    from,
    to,
    style,
    bend: bend,
    stroke: stroke,
    label: if label == none { none } else { text(size: 0.87em, fill: if dashed { color } else { pse-muted })[#label] },
    label-side: label-side,
    label-sep: label-sep,
  )
}

// --- Native Lilaq 0.6.0 plot preset (units required on both axes) ---
#let pse-lilaq-diagram(
  width: 420pt,
  height: 246pt,
  xlabel: none,
  ylabel: none,
  text-size: 11pt,
  legend: none,
  ..args,
) = {
  assert(xlabel != none and ylabel != none, message: "pse-lilaq-diagram requires labelled xlabel and ylabel with units.")
  set text(font: pse-font-sans, size: text-size, fill: pse-ink)
  show math.equation: set text(font: pse-font-math)
  lq.diagram(
    width: width,
    height: height,
    xlabel: xlabel,
    ylabel: ylabel,
    legend: legend,
    grid: (stroke: 0.45pt + rgb("#E3E8EC")),
    ..args,
  )
}
