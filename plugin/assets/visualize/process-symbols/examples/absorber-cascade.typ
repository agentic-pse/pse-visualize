#import "../lib.typ": *

#set page(width: auto, height: auto, margin: 8pt)

#let offset(at, dx, dy) = (rel: (dx, dy), to: at)

#flowsheet({
  import draw: content, line

  content((0, 150), strong[(A) Packed absorber cutaway], anchor: "north-west")
  content((174, 150), strong[(B) Mixer–settler extraction cascade], anchor: "north-west")
  line((161, 2), (161, 150), stroke: 0.5pt + rgb("#BCC6CD"))

  packed-column((81, 71), "absorber", internals: state => {
    demister((0, 32), width: 50, height: 5.5, state: state)
    column-distributor((0, 22), width: 50, state: state)
    packing-bed((0, -10), width: 50, height: 48, state: state)
    dz-slice((0, -8), width: 50, height: 9, label: $dif z$, state: state)
  })
  let gas-in = "absorber.gas-inlet"
  let gas-out = "absorber.gas-outlet"
  let liquid-in = "absorber.liquid-inlet"
  let liquid-out = "absorber.liquid-outlet"
  content(offset("absorber.bed-bottom", 3, 0), $z=0$, anchor: "west")
  content(offset("absorber.bed-top", 3, 0), $z=H$, anchor: "west")

  let flue-feed = (horizontal: (2, 0), vertical: gas-in)
  let vapor-exit = (2, 127)
  let solvent-feed = (153, 125)
  let solvent-exit = (153, 16)

  gas-stream(flue-feed, gas-in)
  gas-stream(gas-out, (horizontal: gas-out, vertical: vapor-exit), vapor-exit)
  aqueous-stream(solvent-feed, (118, 125), liquid-in)
  aqueous-stream(liquid-out, (horizontal: liquid-out, vertical: solvent-exit), solvent-exit)

  content(offset(vapor-exit, 0, 3), [Vapor outlet], anchor: "south-west")
  content(offset(solvent-feed, 0, 5), [Lean aqueous solvent], anchor: "south-east")
  content(offset(flue-feed, 0, -4), [Wet gas feed], anchor: "north-west")
  content(offset(solvent-exit, 0, -4), [Rich solvent], anchor: "north-east")

  for (x, name, label) in (
    (232, "first", [Stage 1]),
    (311, "middle", [Stage $s$]),
    (390, "last", [Stage $N$]),
  ) {
    mixer-settler((x, 66), name)
    unit-label((x, 47), label)
  }

  let organic-left = (horizontal: (174, 0), vertical: "first.organic-outlet")
  let organic-right = (horizontal: (448, 0), vertical: "last.organic-inlet")
  let aqueous-left = (horizontal: (174, 0), vertical: "first.inlet")
  let aqueous-right = (horizontal: (448, 0), vertical: "last.outlet")

  organic-stream("first.organic-outlet", organic-left)
  organic-stream("middle.organic-outlet", "first.organic-inlet")
  organic-stream("last.organic-outlet", "middle.organic-inlet")
  organic-stream(organic-right, "last.organic-inlet")
  aqueous-stream(aqueous-left, "first.inlet")
  aqueous-stream("first.outlet", "middle.inlet")
  aqueous-stream("middle.outlet", "last.inlet")
  aqueous-stream("last.outlet", aqueous-right)

  content(offset(organic-left, 0, 10), [Loaded\ organic], anchor: "south-west")
  content(offset(organic-right, 0, 10), align(right)[Regenerated\ organic], anchor: "south-east")
  content(offset(aqueous-left, 0, -10), [Aqueous\ feed], anchor: "north-west")
  content(offset(aqueous-right, 0, -10), [Raffinate], anchor: "north-east")
  content((271.5, 86), $dots.c$)
  content((350.5, 86), $dots.c$)
})
