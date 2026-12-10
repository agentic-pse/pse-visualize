#import "../lib.typ": *

#set page(width: auto, height: auto, margin: 10pt)

#let hmb = hmb-data(csv("highlighted-hmb.csv", row-type: dictionary))

// Single source for stream badge positions and the displayed H&MB table subset.
#let route-badges = (
  ("S1", (32, 10)),
  ("S2", (120, 10)),
  ("S3", (183, 18)),
  ("S4", (296, 18)),
  ("S5", (392, 18)),
  ("S6", (304, -27)),
  ("S7", (304, 41)),
  ("S8", (102, -34)),
)
#let displayed-ids = route-badges.map(entry => entry.at(0))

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

  unit-label((76, -24), [Clarifier], state: st("clarifier"))
  unit-label((154, -18), [Feed pump], state: st("feed-pump"))
  unit-label((248, -28), [Plate HX], state: st("preheater"))
  unit-label((346, -24), [Membrane], state: st("membrane"))

  // Main feed, pretreatment, heat exchange, and membrane separation
  ortho-stream((12, 0), "clarifier.inlet", kind: "aqueous")
  ortho-stream("clarifier.outlet", "feed-pump.inlet", kind: "aqueous")
  ortho-stream("feed-pump.outlet", "preheater.hot-inlet", kind: "aqueous")
  ortho-stream("preheater.hot-outlet", "membrane.feed", kind: "aqueous")
  ortho-stream("membrane.retentate", (420, 7), kind: "aqueous", dashed: true)
  ortho-stream("membrane.permeate", "preheater.cold-inlet", first: "vertical", kind: "aqueous")

  // Recovered permeate returns above the main train, breaking its vertical leg at the crossing with S3
  let cross-x = 200
  ortho-stream(
    "preheater.cold-outlet",
    (420, 30),
    via: ((cross-x, -17), (cross-x, 30)),
    first: "horizontal",
    kind: "aqueous",
    breaks: (
      crossing-bridge((horizontal: (cross-x, 0), vertical: "preheater.hot-inlet"), gap: 7),
    ),
  )

  // Clarifier solids underflow
  ortho-stream("clarifier.solids-outlet", (128, -34), first: "vertical", kind: "utility")

  for (sid, pos) in route-badges {
    stream-badge(pos, sid, hmb, shape: if sid == "S8" { "circle" } else { "diamond" })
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
