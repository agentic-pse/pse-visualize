#import "@preview/cetz:0.5.3": canvas, draw

#let ink = rgb("#202830")
#let shell = 0.75pt + ink
#let detail = 0.5pt + rgb("#697680")
#let vessel-fill = rgb("#F1F4F5")

#let flowsheet(body) = {
  set text(font: "Latin Modern Roman", size: 8.5pt, fill: ink)
  show math.equation: set text(font: "Latin Modern Math")
  set par(leading: 0.22em)
  canvas(length: 1pt, body)
}

#let unit-label(at, body) = draw.content(
  at, align(center, strong(body)), anchor: "north",
)

#let stream(stroke, points) = draw.line(
  ..points, stroke: stroke, mark: (end: "stealth", scale: 0.66),
)

#let aqueous-stream(..points, dashed: false) = stream(
  (paint: rgb("#0072B2"), thickness: 0.85pt, dash: if dashed { (3pt, 2pt) } else { "solid" }),
  points,
)
#let organic-stream(..points) = stream(
  (paint: rgb("#D55E00"), thickness: 0.85pt, dash: (3pt, 2pt)), points,
)
#let gas-stream(..points) = stream(
  (paint: rgb("#6F4C9B"), thickness: 0.85pt, dash: (1.2pt, 2pt)), points,
)
#let utility-stream(..points) = stream(
  (paint: rgb("#68747C"), thickness: 0.55pt), points,
)

// The support point is where the shaft enters the vessel roof.
#let agitator(at) = draw.scope({
  import draw: *
  translate(at)
  line((0, 3), (0, -19), stroke: shell)
  rect((-3.5, 3), (3.5, 7), stroke: shell, fill: white)
  line((-4.5, -17), (4.5, -21), stroke: shell)
  line((-4.5, -21), (4.5, -17), stroke: shell)
})

#let packed-column(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  rect((-30, -36), (30, 36), fill: vessel-fill, stroke: shell)
  rect((-30, -53), (30, 53), radius: (rest: (30, 12)), stroke: shell)
  line((30, -36), (35, -36), stroke: detail)
  line((30, 36), (35, 36), stroke: detail)
  anchor("gas-inlet", (-30, -40))
  anchor("gas-outlet", (0, 53))
  anchor("liquid-inlet", (30, 41))
  anchor("liquid-outlet", (0, -53))
  anchor("bed-top", (35, 36))
  anchor("bed-bottom", (35, -36))
  anchor("bed-center", (0, 0))
})

#let stirred-tank(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  rect((-14, -14), (14, 13), radius: (south: 5), stroke: shell, fill: vessel-fill)
  agitator((0, 13))
  anchor("inlet", (-14, 0))
  anchor("outlet", (14, 0))
})

#let cake-filter(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  rect((-8, -10), (8, 10), radius: 1.5, stroke: shell, fill: vessel-fill)
  line((-7.5, -5), (7.5, -5), stroke: detail)
  for x in (-5, 0, 5) {
    line((x - 2, -5), (x + 2, 5), stroke: detail)
  }
  anchor("inlet", (-8, 0))
  anchor("outlet", (8, 0))
  anchor("cake-outlet", (4, -10))
})

#let mixer-settler(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  rect((-23, -13), (23, 13), radius: (rest: (3, 5)), stroke: shell, fill: vessel-fill)
  line((-4, -12.5), (-4, 12.5), stroke: detail)
  line((-3.5, -4), (22.5, -4), stroke: detail)
  agitator((-14, 13))
  anchor("inlet", (-23, 0))
  anchor("outlet", (23, 0))
  anchor("reagent-inlet", (-6, 13))
  anchor("return-inlet", (-23, -8))
  anchor("return-outlet", (23, -8))
  anchor("organic-inlet", (23, 8))
  anchor("organic-outlet", (-23, 8))
})

#let precipitation-tank(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  line((-15, 13), (15, 13), (15, -9), (0, -18), (-15, -9),
       close: true, stroke: shell, fill: vessel-fill)
  agitator((0, 13))
  anchor("inlet", (-15, 0))
  anchor("outlet", (15, 0))
  anchor("solids-outlet", (0, -18))
})

#let evaporator(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  rect((-13, -14), (13, 15), radius: (rest: (7, 5)), stroke: shell, fill: vessel-fill)
  line((-12.5, -2), (12.5, -2), stroke: detail)
  line((-8, -11), (-5, -6), (-2, -11), (2, -6), (5, -11), (8, -6), stroke: detail)
  anchor("inlet", (-13, 0))
  anchor("outlet", (13, 0))
  anchor("vapor-outlet", (0, 15))
})

#let crystallizer(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  rect((-15, -14), (15, 13), radius: (south: 5), stroke: shell, fill: vessel-fill)
  agitator((0, 13))
  for (x, y) in ((-9, -7), (8, -8), (5, -10)) {
    line((x - 1.6, y), (x, y + 1.6), (x + 1.6, y), (x, y - 1.6),
         close: true, stroke: detail)
  }
  anchor("inlet", (-15, 0))
  anchor("outlet", (15, 0))
  anchor("purge-outlet", (9, 13))
})
