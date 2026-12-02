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

#let signal-line(..points) = draw.line(
  ..points.pos(),
  stroke: (paint: ink, thickness: 0.5pt, dash: (2.5pt, 2pt)),
  mark: (end: "stealth", scale: 0.52),
)

#let stream-number(at, id, shape: "diamond") = draw.scope({
  import draw: *
  translate(at)
  let badge-stroke = 0.6pt + ink
  if shape == "circle" {
    circle((0, 0), radius: 6.5, stroke: badge-stroke, fill: white)
  } else {
    line((0, 7.5), (7.5, 0), (0, -7.5), (-7.5, 0),
         close: true, stroke: badge-stroke, fill: white)
  }
  content((0, 0), text(size: 7pt, weight: "bold")[#id])
})

#let process-block(at, name, body, width: 56, height: 26) = draw.group(name: name, {
  import draw: *
  translate(at)
  let hw = width / 2
  let hh = height / 2
  rect((-hw, -hh), (hw, hh), stroke: shell, fill: vessel-fill)
  content((0, 0), align(center, body))
  anchor("inlet", (-hw, 0))
  anchor("outlet", (hw, 0))
  anchor("top", (0, hh))
  anchor("bottom", (0, -hh))
})

#let control-loop(at, tag, name: none) = draw.group(name: name, {
  import draw: *
  translate(at)
  circle((0, 0), radius: 9, stroke: 0.6pt + ink, fill: white)
  content((0, 0), text(size: 6.5pt, weight: "bold")[#tag])
  anchor("top", (0, 9))
  anchor("bottom", (0, -9))
  anchor("left", (-9, 0))
  anchor("right", (9, 0))
})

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

#let heat-exchanger(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  circle((0, 0), radius: 13, stroke: shell, fill: vessel-fill)
  line((-13, 0), (-7.5, 0), (-4.5, 5), (0, -5), (4.5, 5), (7.5, 0), (13, 0),
       stroke: shell)
  anchor("inlet", (-13, 0))
  anchor("outlet", (13, 0))
  anchor("utility-in", (0, -13))
  anchor("utility-out", (0, 13))
})

#let flash-drum(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  rect((-11, -18), (11, 18), radius: (rest: (11, 6)), stroke: shell, fill: vessel-fill)
  line((-10.5, -4), (10.5, -4), stroke: detail)
  line((-9.5, 8), (9.5, 8), stroke: (paint: rgb("#697680"), thickness: 0.5pt, dash: (2pt, 1.5pt)))
  anchor("feed", (-11, 0))
  anchor("vapor", (0, 18))
  anchor("liquid", (0, -18))
})

#let distillation-column(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  // Overhead condenser loop and bottoms reboiler loop
  line((0, 34), (0, 39), (23, 39), (23, 32.5), stroke: detail)
  line((17.5, 27), (12, 27), stroke: detail)
  line((0, -34), (0, -39), (23, -39), (23, -32.5), stroke: detail)
  line((17.5, -27), (12, -27), stroke: detail)
  // Column shell and alternating-downcomer trays
  rect((-12, -34), (12, 34), radius: (rest: (12, 7)), stroke: shell, fill: vessel-fill)
  for (index, y) in (-20, -10, 0, 10, 20).enumerate() {
    if calc.rem(index, 2) == 0 {
      line((-11.5, y), (7.5, y), stroke: detail)
    } else {
      line((-7.5, y), (11.5, y), stroke: detail)
    }
  }
  // Overhead condenser and bottoms reboiler
  circle((23, 27), radius: 5.5, stroke: shell, fill: vessel-fill)
  line((19, 27), (21, 29.2), (25, 24.8), (27, 27), stroke: detail)
  circle((23, -27), radius: 5.5, stroke: shell, fill: vessel-fill)
  line((19, -27), (21, -24.8), (25, -29.2), (27, -27), stroke: detail)
  anchor("feed", (-12, 0))
  anchor("distillate", (28.5, 27))
  anchor("bottoms", (28.5, -27))
})

#let reactor(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  rect((-18, -10), (18, 10), radius: (rest: (6, 10)), stroke: shell, fill: vessel-fill)
  line((-10, -9.5), (-10, 9.5), stroke: detail)
  line((10, -9.5), (10, 9.5), stroke: detail)
  line((-10, -9.5), (10, 9.5), stroke: detail)
  line((-10, 9.5), (10, -9.5), stroke: detail)
  anchor("inlet", (-18, 0))
  anchor("outlet", (18, 0))
})

#let pump(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  line((-7, -12.5), (7, -12.5), (4.5, -7), (-4.5, -7),
       close: true, stroke: shell, fill: vessel-fill)
  circle((0, 0), radius: 10, stroke: shell, fill: vessel-fill)
  line((0, 10), (12, 10), (12, 4), (9.17, 4), (0, 4),
       close: true, stroke: none, fill: vessel-fill)
  line((0, 10), (12, 10), (12, 4), (9.17, 4), stroke: shell)
  anchor("inlet", (-10, 0))
  anchor("outlet", (12, 7))
})

#let compressor(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  line((-13, -11), (13, -6.5), (13, 6.5), (-13, 11),
       close: true, stroke: shell, fill: vessel-fill)
  anchor("inlet", (-13, 0))
  anchor("outlet", (13, 0))
})

#let valve(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  line((0, 0), (0, 7), stroke: shell)
  arc((4.5, 7), start: 0deg, stop: 180deg, radius: 4.5, mode: "CLOSE",
      stroke: shell, fill: vessel-fill)
  line((-9, -6), (-9, 6), (0, 0), close: true, stroke: shell, fill: vessel-fill)
  line((9, -6), (9, 6), (0, 0), close: true, stroke: shell, fill: vessel-fill)
  anchor("inlet", (-9, 0))
  anchor("outlet", (9, 0))
})

#let mixer(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  circle((0, 0), radius: 7, stroke: shell, fill: vessel-fill)
  content((0, 0), text(size: 7pt, weight: "bold")[M])
  anchor("inlet-1", (-7, 0))
  anchor("inlet-2", (0, 7))
  anchor("outlet", (7, 0))
})

#let splitter(at, name) = draw.group(name: name, {
  import draw: *
  translate(at)
  circle((0, 0), radius: 7, stroke: shell, fill: vessel-fill)
  content((0, 0), text(size: 7pt, weight: "bold")[S])
  anchor("inlet", (-7, 0))
  anchor("outlet-1", (7, 0))
  anchor("outlet-2", (0, -7))
})
