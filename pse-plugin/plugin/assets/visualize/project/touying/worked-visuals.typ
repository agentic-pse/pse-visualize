// Shared master visuals for `worked-deck.typ` and `poster-template.typ`.
// One master PFD (process-symbols v2 `state:`) and one CSV-driven Lilaq plot,
// both parameterized by placement width so deck slides and the 48x36 in poster
// render from the exact same source without parallel drawings.

// In a project repository using Flowsheet's copy layout, point this import at
// "/vendor/process-symbols/lib.typ".
#import "../../process-symbols/lib.typ": (
  draw, ink, flowsheet, unit-label,
  ortho-stream, crossing-bridge,
  packed-column, heat-exchanger, pump, distillation-column,
)
#import "@preview/lilaq:0.6.0" as lq
#import "visual-presets.typ": (
  pse-ink, pse-muted, pse-blue, pse-orange, pse-green, pse-violet,
  pse-green-tint, pse-font-sans,
  pse-series, pse-series-stroke, pse-lilaq-diagram,
)

// --- 1. Master PFD: synthetic 30 wt% MEA CO2 capture benchmark ---
// Every active state (`none`, `"absorber"`, `"heat-integration"`, `"stripper"`)
// renders the exact same unit geometry and anchors using process-symbols v2
// `state: "active" | "muted" | "normal"` with zero highlight rectangles.
#let worked-pfd(
  active: none,
  width: 430pt,
  show-caption: true,
  caption-size: 9.5pt,
) = {
  let state-for(group) = if active == none {
    "normal"
  } else if active == group {
    "active"
  } else {
    "muted"
  }

  let st-abs = state-for("absorber")
  let st-hx = state-for("heat-integration")
  let st-str = state-for("stripper")

  let stream-note(at, label, group, anchor: "south", color: ink) = {
    let muted = active != none and active != group
    draw.content(
      at,
      align(center, text(
        size: 7.0pt,
        weight: if muted { "regular" } else { "bold" },
        fill: if muted { rgb("#727C84") } else { color },
      )[#label]),
      anchor: anchor,
    )
  }

  let raw-diagram = flowsheet({
    // Fixed invisible frame so every active state keeps identical bounding boxes.
    draw.rect((-16, -78), (424, 82), stroke: none, fill: none)

    // Equipment (ISO 10628 symbols; colors and anchors owned by process-symbols)
    packed-column((68, 4), "abs", state: st-abs)
    pump((138, -52), "p-rich", state: st-hx)
    heat-exchanger((192, -14), "hx-cross", state: st-hx)
    heat-exchanger((192, 45), "hx-trim", state: st-hx)
    heat-exchanger((138, 6), "hx-ic", state: st-hx)
    distillation-column((302, 4), "str", state: st-str)

    // Orthogonal streams with real crossing break where rich-split crosses hot lean
    ortho-stream((-6, -36), "abs.gas-inlet", kind: "gas")
    ortho-stream("abs.gas-outlet", (-6, 63), via: ((68, 63),), first: "vertical", kind: "gas")

    // Mid-column intercooling loop
    ortho-stream((98, 6), "hx-ic.inlet", kind: "aqueous")
    ortho-stream("hx-ic.outlet", (98, -13), via: ((158, 6), (158, -13)), kind: "aqueous")

    // Rich MEA: Absorber -> Pump -> Cross-HX -> Stripper
    ortho-stream("abs.liquid-outlet", "p-rich.inlet", first: "vertical", kind: "aqueous")
    ortho-stream("p-rich.outlet", "hx-cross.inlet", via: ((166, -45), (166, -14)), kind: "aqueous")
    ortho-stream("hx-cross.outlet", "str.feed", via: ((262, -14), (262, 4)), kind: "aqueous")

    // Rich-split cold bypass (dashed aqueous), broken cleanly across hot-lean line at x = 192
    ortho-stream(
      (166, -34),
      (290, 24),
      via: ((250, -34), (250, 24)),
      kind: "aqueous",
      dashed: true,
      breaks: (crossing-bridge((192, -34), gap: 7),),
    )

    // Hot Lean MEA: Stripper bottoms -> Cross-HX -> Trim cooler -> Absorber top
    ortho-stream(
      "str.bottoms",
      "hx-cross.utility-in",
      via: ((340, -23), (340, -58), (192, -58)),
      kind: "organic",
    )
    ortho-stream(
      "hx-cross.utility-out",
      "hx-trim.outlet",
      via: ((192, 18), (218, 18), (218, 45)),
      kind: "organic",
    )
    ortho-stream("hx-trim.inlet", "abs.liquid-inlet", kind: "aqueous")

    // CO2 overhead product
    ortho-stream("str.distillate", (412, 31), kind: "gas")

    // Equipment noun labels sharing the exact unit state
    unit-label((68, -59), [Absorber], state: st-abs)
    unit-label((138, -70), [Rich pump], state: st-hx)
    unit-label((138, 32), [Intercooler], state: st-hx)
    unit-label((228, -19), [Cross-HX], state: st-hx)
    unit-label((192, 71), [Lean cooler], state: st-hx)
    unit-label((302, -40), [Stripper], state: st-str)

    // Compact stream labels
    stream-note((8, -33), [Flue gas], "absorber", anchor: "south", color: pse-violet)
    stream-note((8, 66), [Treated gas], "absorber", anchor: "south", color: pse-violet)
    stream-note((378, 34), [CO#sub[2] product], "stripper", anchor: "south-west", color: pse-violet)
    stream-note((224, -37), [Rich-split], "heat-integration", anchor: "north", color: pse-blue)
    stream-note((256, -61), [Hot lean MEA], "heat-integration", anchor: "north", color: pse-orange)
    stream-note((144, 48), [Lean MEA], "absorber", anchor: "south", color: pse-blue)
    stream-note((336, -12), [Reboiler], "stripper", anchor: "west", color: ink)
    stream-note((336, 18), [Condenser], "stripper", anchor: "west", color: ink)
  })

  block(width: width, {
    align(center, context {
      let nat = measure(raw-diagram)
      let pct = (width.pt() / nat.width.pt()) * 100%
      scale(pct, reflow: true, raw-diagram)
    })
    if show-caption {
      v(4pt)
      align(center, text(font: pse-font-sans, size: caption-size, fill: pse-muted, style: "italic")[
        Simplified PFD of synthetic 30 wt% MEA benchmark (`process-symbols` v2 `state:` highlighting).
      ])
    }
  })
}

// --- 2. CSV-derived nominal summary + master Lilaq plot ---
#let _fmt-fixed(val, digits: 2) = {
  let sign = if val < 0 { "−" } else { "" }
  let mag = calc.round(calc.abs(val), digits: digits)
  let s = str(mag)
  if digits == 0 { return sign + s }
  if not s.contains(".") { s = s + "." }
  let parts = s.split(".")
  let frac = parts.at(1)
  while frac.len() < digits { frac = frac + "0" }
  sign + parts.at(0) + "." + frac
}

#let worked-nominal-summary(target-pct: 90.0) = {
  let rows = csv("worked-curves.csv", row-type: dictionary)
  let matches = rows.filter(r => calc.abs(float(r.capture_pct) - target-pct) < 1e-6)
  assert(
    matches.len() == 1,
    message: "worked-curves.csv must contain exactly one row for capture_pct=" + str(target-pct),
  )
  let row = matches.at(0)
  let base = float(row.q_reb_base_mj_kg)
  let ic = float(row.q_reb_ic_mj_kg)
  let ic-rs = float(row.q_reb_ic_rs_mj_kg)
  let delta-ic = ((ic - base) / base) * 100.0
  let delta-ic-rs = ((ic-rs - base) / base) * 100.0
  let signed-ic = (if delta-ic > 0 { "+" } else { "" }) + _fmt-fixed(delta-ic, digits: 1)
  let signed-ic-rs = (if delta-ic-rs > 0 { "+" } else { "" }) + _fmt-fixed(delta-ic-rs, digits: 1)
  let savings = _fmt-fixed(calc.abs(delta-ic-rs), digits: 1)
  let first-row = rows.at(0)
  let last-row = rows.at(rows.len() - 1)
  let all-lower = rows.all(r => float(r.q_reb_ic_rs_mj_kg) < float(r.q_reb_base_mj_kg))
  (
    capture-pct: float(row.capture_pct),
    min-pct: str(int(float(first-row.capture_pct))),
    max-pct: str(int(float(last-row.capture_pct))),
    base: base,
    ic: ic,
    ic-rs: ic-rs,
    base-str: _fmt-fixed(base, digits: 2),
    ic-str: _fmt-fixed(ic, digits: 2),
    ic-rs-str: _fmt-fixed(ic-rs, digits: 2),
    end-base-str: _fmt-fixed(float(last-row.q_reb_base_mj_kg), digits: 2),
    end-ic-rs-str: _fmt-fixed(float(last-row.q_reb_ic_rs_mj_kg), digits: 2),
    delta-ic-str: signed-ic,
    delta-ic-rs-str: signed-ic-rs,
    savings-ic-rs-str: savings,
    all-lower: all-lower,
    deck-change-phrase: if delta-ic-rs < 0 {
      "lowers duty by " + savings + "%"
    } else if delta-ic-rs > 0 {
      "raises duty by " + savings + "%"
    } else {
      "matches baseline duty"
    },
    poster-change-phrase: if delta-ic-rs < 0 {
      "lowers synthetic reboiler duty by " + savings + "%"
    } else if delta-ic-rs > 0 {
      "raises synthetic reboiler duty by " + savings + "%"
    } else {
      "matches baseline synthetic reboiler duty"
    },
  )
}

// Continuous lines for model sweeps; distinct markers and dash styles keep
// series unambiguous in grayscale.
#let worked-duty-plot(
  width: 420pt,
  height: 246pt,
  text-size: 11pt,
  stroke-scale: 1.0,
) = {
  let rows = csv("worked-curves.csv", row-type: dictionary)
  let xs = rows.map(r => float(r.capture_pct))
  let y-base = rows.map(r => float(r.q_reb_base_mj_kg))
  let y-ic = rows.map(r => float(r.q_reb_ic_mj_kg))
  let y-ic-rs = rows.map(r => float(r.q_reb_ic_rs_mj_kg))
  let nom = worked-nominal-summary(target-pct: 90.0)
  let mk-size = 7pt * stroke-scale
  let lbl-size = text-size * 0.94
  let badge-size = text-size * 0.88

  pse-lilaq-diagram(
    width: width,
    height: height,
    text-size: text-size,
    xlim: (69, 99.5),
    ylim: (2.8, 5.0),
    xlabel: [CO#sub[2] capture fraction (%)],
    ylabel: [Specific reboiler duty (MJ / kg CO#sub[2])],

    // Nominal 90% capture target reference line
    lq.vlines(nom.capture-pct, stroke: (paint: pse-muted, thickness: 0.9pt * stroke-scale, dash: "dashed")),

    // Continuous synthetic sweep curves (Okabe-Ito + distinct dashes)
    lq.plot(xs, y-base, stroke: pse-series-stroke("baseline", thickness: 2.0pt * stroke-scale, dash-scale: stroke-scale), mark: none),
    lq.plot(xs, y-ic, stroke: pse-series-stroke("modified", thickness: 2.0pt * stroke-scale, dash-scale: stroke-scale), mark: none),
    lq.plot(xs, y-ic-rs, stroke: pse-series-stroke("optimal", thickness: 2.3pt * stroke-scale, dash-scale: stroke-scale), mark: none),

    // Nominal 90% operating markers derived directly from worked-curves.csv
    lq.scatter((nom.capture-pct,), (nom.base,), color: pse-series.baseline.color, mark: pse-series.baseline.mark, size: mk-size),
    lq.scatter((nom.capture-pct,), (nom.ic,), color: pse-series.modified.color, mark: pse-series.modified.mark, size: mk-size),
    lq.scatter((nom.capture-pct,), (nom.ic-rs,), color: pse-series.optimal.color, mark: pse-series.optimal.mark, size: mk-size),

    // Direct curve labels with crisp white backing so gridlines never cut through letters
    lq.place(71.0, 3.72, align: left, box(fill: white, inset: (x: 2.5pt * stroke-scale, y: 1pt * stroke-scale), text(size: lbl-size, weight: "bold", fill: pse-orange)[Baseline (uncooled)])),
    lq.place(71.0, 3.45, align: left, box(fill: white, inset: (x: 2.5pt * stroke-scale, y: 1pt * stroke-scale), text(size: lbl-size, weight: "bold", fill: pse-blue)[Absorber intercooling (IC)])),
    lq.place(71.0, 2.91, align: left, box(fill: white, inset: (x: 2.5pt * stroke-scale, y: 1pt * stroke-scale), text(size: lbl-size, weight: "bold", fill: pse-green)[IC + rich-split (IC + RS)])),
    lq.place(89.1, 4.84, align: right, box(fill: white, inset: (x: 2.5pt * stroke-scale, y: 1pt * stroke-scale), text(size: badge-size, fill: pse-muted)[Nominal target (90%)])),
    lq.place(90.8, 2.93, align: left, box(
      fill: pse-green-tint,
      stroke: (0.6pt * stroke-scale) + pse-green,
      radius: 2.5pt * stroke-scale,
      inset: (x: 5pt * stroke-scale, y: 2.5pt * stroke-scale),
      text(size: badge-size, weight: "bold", fill: pse-green)[#nom.delta-ic-rs-str% at 90%],
    )),
  )
}
