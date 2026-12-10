// PSE Worked Starter Deck — Typst 0.15.1 + Touying 0.8.0 (5 slides)
// Generic synthetic benchmark: Post-Combustion CO2 Capture (30 wt% MEA).

#import "pse-deck.typ": *
#import "visual-presets.typ": (
  pse-blue-tint, pse-orange-tint, pse-green-tint,
  pse-fletcher-diagram, pse-fletcher-node, pse-fletcher-edge,
)
#import "worked-visuals.typ": worked-pfd, worked-duty-plot, worked-nominal-summary

#let nom = worked-nominal-summary(target-pct: 90.0)

#show: pse-deck.with(
  title: [Process Intensification for Post-Combustion CO#sub[2] Capture],
  author: [Agentic PSE Starter Deck (Synthetic 30 wt% MEA Benchmark)],
  short-title: [CO#sub[2] Capture Intensification · Synthetic Starter],
)

#let process-steps = (
  [Absorber mass transfer],
  [Intercooling & heat recovery],
  [Stripper regeneration],
)

// ============================================================================
// SLIDE 1 — Cover (clean bookend: title and author only)
// ============================================================================
#pse-title-slide()

// ============================================================================
// SLIDE 2 — Engineering Question & Modeling Workflow (static Fletcher 0.6.0)
// ============================================================================
#pse-slide(
  title: "How intensification cuts reboiler steam duty",
  takeaway: [Four coupled stages link solvent equilibrium to thermal duty reduction.],
  section: "Question",
  has-visual: true,
)[
  #v(12pt)
  #align(center, pse-fletcher-diagram(
    spacing: (60pt, 24pt),
    pse-fletcher-node((0, 0), [1. Thermodynamics], [Electrolyte VLE &\ $Delta H_"abs"$], accent: pse-blue, fill: pse-blue-tint, name: <thermo>),
    pse-fletcher-node((1, 0), [2. Column], [Film mass transfer &\ bulge], accent: pse-slate, fill: pse-surface, name: <col>),
    pse-fletcher-node((2, 0), [3. Heat Recovery], [Intercooling &\ rich-split], accent: pse-orange, fill: pse-orange-tint, name: <hx>),
    pse-fletcher-node((3, 0), [4. Duty Trade-Off], [Reboiler duty vs.\ capture], accent: pse-green, fill: pse-green-tint, name: <opt>),

    pse-fletcher-edge(<thermo>, <col>, label: [$K_i, Delta H$], label-sep: 6pt),
    pse-fletcher-edge(<col>, <hx>, label: [$T(z), alpha_"rich"$], label-sep: 6pt),
    pse-fletcher-edge(<hx>, <opt>, label: [$Q_"reb", A_"HX"$], label-sep: 6pt),
    pse-fletcher-edge(<hx>, <col>, style: "--|>", dashed: true, color: pse-blue, bend: 38deg, label: [Lean recycle $alpha_"lean"$], label-sep: 6pt),
  ))

  #v(24pt)

  #grid(
    columns: (1fr, 1fr),
    column-gutter: 18pt,
    pse-callout(title: "Engineering Question", accent: pse-blue)[
      How much steam do intercooling and rich-split save across capture targets?
    ],
    pse-callout(title: "Synthetic Basis", accent: pse-slate)[
      Textbook 30 wt% MEA benchmark; excludes compression and capital cost.
    ],
  )
]

// ============================================================================
// SLIDE 3 — Step 1: Absorber Mass Transfer (checklist + master PFD state 1)
// ============================================================================
#pse-slide(
  title: "Step 1: Absorber mass transfer and temperature bulge",
  takeaway: [Exothermic absorption creates a mid-bed temperature bulge that pinches equilibrium.],
  section: "Process Steps",
  has-visual: true,
)[
  #pse-two-col(left-fr: 0.86fr, right-fr: 1.54fr, gutter: 16pt,
    {
      pse-step-list(process-steps, active: 0)
      v(14pt)
      [
        - *Counter-current capture:* Lean solvent strips CO#sub[2] from flue gas.
        - *Thermal pinch:* Heat of absorption lowers mid-bed solubility.
        - *Flow penalty:* Uncooled beds cap rich loading and raise circulation.
      ]
    },
    worked-pfd(active: "absorber", width: 470pt),
  )
]

// ============================================================================
// SLIDE 4 — Step 2: Intercooling & Heat Recovery (checklist + master PFD state 2)
// ============================================================================
#pse-slide(
  title: "Step 2: Intercooling and rich-split heat recovery",
  takeaway: [Side-draw cooling raises rich loading while rich-split recovers overhead steam.],
  section: "Process Steps",
  has-visual: true,
)[
  #pse-two-col(left-fr: 0.86fr, right-fr: 1.54fr, gutter: 16pt,
    {
      pse-step-list(process-steps, active: 1)
      v(14pt)
      [
        - *Intercooling:* Mid-bed cooling suppresses the bulge and restores driving force.
        - *Cross-exchange:* Hot lean solvent preheats rich feed before stripping.
        - *Rich-split:* Cold bypass knocks down overhead vapor inside the stripper.
      ]
    },
    worked-pfd(active: "heat-integration", width: 470pt),
  )
]

// ============================================================================
// SLIDE 5 — Results: Specific Reboiler Duty (kind: "results", 60-word budget)
// ============================================================================
#pse-slide(
  title: "Specific reboiler duty across capture targets",
  takeaway: [Intercooling plus rich-split #nom.deck-change-phrase at 90% capture (#nom.ic-rs-str vs. #nom.base-str MJ/kg).],
  section: "Results",
  kind: "results",
  has-visual: true,
)[
  #pse-two-col(left-fr: 1.68fr, right-fr: 0.85fr, gutter: 18pt, align-y: horizon,
    worked-duty-plot(width: 420pt, height: 246pt),
    {
      [
        - #if nom.all-lower [*Sweep trend:* Duty stays below baseline from #nom.min-pct% to #nom.max-pct% capture.] else [*Nominal point:* IC + rich-split is #nom.ic-rs-str vs. #nom.base-str MJ/kg at 90%.]
        - *At #nom.max-pct% capture:* #nom.end-ic-rs-str vs. #nom.end-base-str MJ/kg baseline as curves steepen.
      ]
      v(12pt)
      pse-callout(title: "Synthetic Input Basis", accent: pse-muted)[
        #text(size: 11.5pt)[Synthetic 30 wt% MEA CSV sweep; lines show continuous curves.]
      ]
    },
  )
]
