// PSE Conference Poster Starter — Plain Typst 0.15.1 (48 x 36 in landscape)
// One-page poster reusing the same master PFD and Lilaq plot from `worked-visuals.typ`.
// Every styled slot is measured at its placed width and asserted against its reserved
// height at compile time. Sample values are synthetic.

#import "visual-presets.typ": (
  pse-ink, pse-slate, pse-muted, pse-rule, pse-surface, pse-bg,
  pse-blue, pse-orange, pse-green, pse-green-tint,
  pse-font-sans, pse-font-mono, pse-font-math,
)
#import "worked-visuals.typ": worked-pfd, worked-duty-plot, worked-nominal-summary

#let nom = worked-nominal-summary(target-pct: 90.0)

// Compile-time guarded poster slot: prints slot name and measured excess in pt on overflow.
#let pse-poster-slot(
  name,
  max-height,
  body,
  fill: pse-bg,
  stroke: 1.5pt + pse-rule,
  radius: 10pt,
  inset: 28pt,
) = {
  let measured-box = block(
    width: 100%,
    fill: fill,
    stroke: stroke,
    radius: radius,
    inset: inset,
    body,
  )
  layout(avail => context {
    let sz = measure(width: avail.width, measured-box)
    let overflow = sz.height - max-height
    assert(
      sz.height <= max-height,
      message: "Poster slot overflow in \"" + name + "\": content height "
        + str(calc.round(sz.height.pt(), digits: 1)) + "pt exceeds reserved "
        + str(calc.round(max-height.pt(), digits: 1)) + "pt by "
        + str(calc.round(overflow.pt(), digits: 1)) + "pt. Shorten text or resize visual.",
    )
    block(
      width: 100%,
      height: max-height,
      fill: fill,
      stroke: stroke,
      radius: radius,
      inset: inset,
      body,
    )
  })
}

#let slot-heading(title, accent: pse-blue) = block(
  width: 100%,
  below: 20pt,
  stroke: (bottom: 3pt + accent),
  inset: (bottom: 10pt),
  text(size: 38pt, weight: "bold", fill: pse-slate)[#title],
)

#set page(width: 48in, height: 36in, margin: 1.0in, fill: pse-bg)
#set text(font: pse-font-sans, size: 28pt, fill: pse-ink, lang: "en", ligatures: false)
#show math.equation: set text(font: pse-font-math)
#show raw: set text(font: pse-font-mono, size: 0.9em)
#set par(leading: 0.55em, justify: false)

// Usable area: 46 in x 34 in (3312 pt x 2448 pt).
// Vertical budget: 3.6 + 0.5 + 26.5 + 0.5 + 2.7 = 33.8 in <= 34.0 in.
#stack(
  dir: ttb,
  spacing: 0.5in,

  // --- 1. Title band (3.6 in) ---
  pse-poster-slot(
    "Title band",
    3.6in,
    fill: pse-slate,
    stroke: (bottom: 6pt + pse-blue),
    radius: 10pt,
    inset: (x: 42pt, y: 28pt),
    align(horizon, grid(
      columns: (1fr, auto),
      column-gutter: 32pt,
      align: (left + horizon, right + horizon),
      {
        text(size: 68pt, weight: "bold", fill: white)[
          Process Intensification for Post-Combustion CO#sub[2] Capture
        ]
        v(14pt)
        text(size: 32pt, fill: rgb("#D2DDE2"))[
          Agentic PSE Poster Starter · Generalized 30 wt% MEA Thermal Duty Study
        ]
      },
      box(
        fill: pse-blue,
        radius: 8pt,
        inset: (x: 24pt, y: 16pt),
        text(size: 26pt, weight: "bold", fill: white)[SYNTHETIC BENCHMARK],
      ),
    )),
  ),

  // --- 2. Main visual area (26.5 in): Master schematic + Plot & Takeaway ---
  grid(
    columns: (26.8in, 18.4in),
    column-gutter: 0.8in,
    align: (top, top),

    // Left column: Master schematic + Engineering question & basis
    stack(
      dir: ttb,
      spacing: 0.5in,
      pse-poster-slot(
        "Master schematic",
        18.6in,
        {
          slot-heading([Master Process Flowsheet (One Visual Source)], accent: pse-blue)
          v(16pt)
          align(center, worked-pfd(active: none, width: 25.4in, show-caption: false))
          v(28pt)
          grid(
            columns: (1fr, 1fr, 1fr),
            column-gutter: 24pt,
            block(fill: pse-surface, stroke: (left: 6pt + pse-blue), inset: 24pt, radius: (right: 6pt), {
              text(size: 30pt, weight: "bold", fill: pse-blue)[1. Absorber]
              v(10pt)
              text(size: 27pt)[Exothermic CO#sub[2] uptake forms a mid-bed thermal bulge.]
            }),
            block(fill: pse-surface, stroke: (left: 6pt + pse-orange), inset: 24pt, radius: (right: 6pt), {
              text(size: 30pt, weight: "bold", fill: pse-orange)[2. Heat Integration]
              v(10pt)
              text(size: 27pt)[Side-draw intercooling and rich-split recover low-grade heat.]
            }),
            block(fill: pse-surface, stroke: (left: 6pt + pse-green), inset: 24pt, radius: (right: 6pt), {
              text(size: 30pt, weight: "bold", fill: pse-green)[3. Stripper]
              v(10pt)
              text(size: 27pt)[Higher rich loading trims circulation and reboiler steam.]
            }),
          )
        },
      ),
      pse-poster-slot(
        "Question and method",
        7.4in,
        {
          slot-heading([Engineering Question & Modeling Basis], accent: pse-slate)
          v(14pt)
          grid(
            columns: (1fr, 1fr),
            column-gutter: 40pt,
            block(fill: pse-surface, stroke: (left: 6pt + pse-blue), inset: 26pt, radius: (right: 6pt), {
              text(size: 30pt, weight: "bold", fill: pse-blue)[Engineering Question]
              v(10pt)
              text(size: 28pt)[
                How much reboiler steam do absorber intercooling and rich-split bypass save across 70–98% CO#sub[2] capture?
              ]
            }),
            block(fill: pse-surface, stroke: (left: 6pt + pse-slate), inset: 26pt, radius: (right: 6pt), {
              text(size: 30pt, weight: "bold", fill: pse-slate)[Coupled Method (Synthetic)]
              v(10pt)
              text(size: 28pt)[
                Electrolyte VLE, rate-based absorber profile, cross-exchange + rich-split integration, and duty–area trade-off.
              ]
            }),
          )
        },
      ),
    ),

    // Right column: Performance plot + Key takeaway
    stack(
      dir: ttb,
      spacing: 0.5in,
      pse-poster-slot(
        "Performance plot",
        16.4in,
        {
          slot-heading([Reboiler Duty Across Capture Targets], accent: pse-green)
          v(10pt)
          align(center, worked-duty-plot(width: 16.4in, height: 11.4in, text-size: 26pt, stroke-scale: 2.3))
          v(12pt)
          align(center, text(size: 23pt, fill: pse-muted, style: "italic")[
            Continuous lines show synthetic 30 wt% MEA sweeps; markers mark nominal 90% capture.
          ])
        },
      ),
      pse-poster-slot(
        "Takeaway and basis",
        9.6in,
        {
          slot-heading([Key Takeaway at 90% Capture], accent: pse-orange)
          block(
            width: 100%,
            below: 22pt,
            text(size: 30pt, weight: "bold", fill: pse-ink)[
              Intercooling with rich-split #nom.change-verb synthetic reboiler duty by #nom.savings-ic-rs-str% with a 1.22× exchanger-area factor.
            ],
          )
          set text(size: 26pt)
          table(
            columns: (1.7fr, 1.1fr, 0.9fr, 1.0fr),
            align: (left, right, right, right),
            stroke: none,
            inset: (x: 16pt, y: 14pt),
            fill: (x, y) => if y == 0 { pse-surface } else if y == 3 { pse-green-tint } else { none },
            table.hline(stroke: 2.4pt + pse-slate),
            table.header([*Case*], [*Duty (MJ/kg)*], [*Δ (%)*], [*Area (×base)*]),
            table.hline(stroke: 1.4pt + pse-slate),
            [Baseline], [#nom.base-str], [0.0], [1.00],
            table.hline(stroke: 0.8pt + pse-rule),
            [Intercooling (IC)], [#nom.ic-str], [#nom.delta-ic-str], [1.14],
            table.hline(stroke: 0.8pt + pse-rule),
            [*IC + rich-split*], [*#nom.ic-rs-str*], [*#nom.delta-ic-rs-str*], [*1.22*],
            table.hline(stroke: 2.4pt + pse-slate),
          )
        },
      ),
    ),
  ),

  // --- 3. Sources and provenance band (2.7 in) ---
  pse-poster-slot(
    "Sources and provenance",
    2.7in,
    fill: pse-surface,
    stroke: 1.5pt + pse-rule,
    inset: (x: 34pt, y: 20pt),
    align(horizon, grid(
      columns: (1.35fr, 1fr),
      column-gutter: 36pt,
      align: (left + horizon, left + horizon),
      {
        text(size: 26pt, weight: "bold", fill: pse-slate)[Provenance and Claim Limits (Synthetic Sample)]
        v(6pt)
        text(size: 23pt, fill: pse-ink)[
          Curves read from `worked-curves.csv` (synthetic 30 wt% MEA illustrative benchmark).
          Excludes CO#sub[2] compression, solvent degradation, and installed capital cost.
        ]
      },
      {
        text(size: 26pt, weight: "bold", fill: pse-slate)[Reproducible Single-Source Layout]
        v(6pt)
        text(size: 23pt, fill: pse-muted)[
          Shared `worked-visuals.typ` schematic (`process-symbols` v2) and Lilaq plot compiled with Typst 0.15.1 in Latin Modern fonts.
        ]
      },
    )),
  ),
)
