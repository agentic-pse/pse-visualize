#import "../lib.typ": *

#set page(width: auto, height: auto, margin: 10pt)

#let hmb = hmb-data(csv("highlighted-hmb.csv", row-type: dictionary))

#let cross-x = 200

// Single source for stream routes, badge placements, and the displayed H&MB table subset.
#let stream-specs = (
  (id: "S1", start: (12, 0), end: "clarifier.inlet", badge: (32, 10)),
  (id: "S2", start: "clarifier.outlet", end: "feed-pump.inlet", badge: (120, 10)),
  (id: "S3", start: "feed-pump.outlet", end: "preheater.hot-inlet", badge: (183, 18)),
  (id: "S4", start: "preheater.hot-outlet", end: "membrane.feed", badge: (296, 18)),
  (id: "S5", start: "membrane.retentate", end: (420, 7), dashed: true, badge: (392, 18)),
  (id: "S6", start: "membrane.permeate", end: "preheater.cold-inlet", first: "vertical", badge: (304, -27)),
  // Recovered permeate returns above the main train, breaking its vertical leg at the crossing with S3
  (
    id: "S7",
    start: "preheater.cold-outlet",
    end: (420, 30),
    via: ((cross-x, -17), (cross-x, 30)),
    breaks: (
      crossing-bridge((horizontal: (cross-x, 0), vertical: "preheater.hot-inlet"), gap: 7),
    ),
    badge: (304, 41),
  ),
  // Clarifier solids underflow
  (
    id: "S8",
    start: "clarifier.solids-outlet",
    end: (128, -34),
    first: "vertical",
    kind: "utility",
    shape: "circle",
    badge: (102, -34),
  ),
)
#let displayed-ids = stream-specs.map(spec => spec.id)

#let columns = (
  ("mass_flow_kg_s", [Mass flow (kg/s)]),
  ("temperature_c", [$T$ (°C)]),
  ("pressure_bar", [$P$ (bar)]),
  ("tds_g_l", [TDS (g/L)]),
)

#let treatment-train(title, states) = flowsheet({
  import draw: content
  let st(name) = states.at(name, default: "normal")

  content((0, 52), strong(title), anchor: "west")

  clarifier((76, -4), "clarifier", state: st("clarifier"))
  pump((154, 0), "feed-pump", state: st("feed-pump"))
  plate-exchanger((248, -5), "preheater", drop: 24, state: st("preheater"))
  membrane((346, 2.5), "membrane", state: st("membrane"))

  unit-label((76, 19), [Clarifier], state: st("clarifier"))
  unit-label((154, -18), [Feed pump], state: st("feed-pump"))
  unit-label((248, -28), [Plate HX], state: st("preheater"))
  unit-label((346, -24), [Membrane], state: st("membrane"))

  for spec in stream-specs {
    ortho-stream(
      spec.start,
      spec.end,
      via: spec.at("via", default: ()),
      first: spec.at("first", default: "horizontal"),
      kind: spec.at("kind", default: "aqueous"),
      dashed: spec.at("dashed", default: false),
      breaks: spec.at("breaks", default: ()),
    )
  }

  for spec in stream-specs {
    stream-badge(spec.badge, spec.id, hmb, shape: spec.at("shape", default: "diamond"))
  }

  content((12, -6), text(size: 7.5pt)[Raw feed], anchor: "north-west")
  content((422, 30), text(size: 7.5pt)[Treated\ water], anchor: "west")
  content((422, 7), text(size: 7.5pt)[Retentate\ purge], anchor: "west")
  content((132, -34), text(size: 7.5pt)[Sludge], anchor: "west")
})

#stack(
  spacing: 10pt,
  treatment-train([(A) Stage 1 focus: pretreatment], (
    "clarifier": "active",
    "feed-pump": "active",
    "preheater": "muted",
    "membrane": "muted",
  )),
  line(length: 100%, stroke: 0.45pt + rgb("#BCC6CD")),
  treatment-train([(B) Stage 2 focus: heat recovery and membrane separation], (
    "clarifier": "muted",
    "feed-pump": "muted",
    "preheater": "active",
    "membrane": "active",
  )),
  v(2pt),
  align(center, hmb-table(hmb, columns, ids: displayed-ids)),
)
