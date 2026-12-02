#import "lib.typ": *

#set page(width: auto, height: auto, margin: 10pt)

#let offset(at, dx, dy) = (rel: (dx, dy), to: at)
#let anchor-label(at, dx, dy) = {
  let end = offset(at, dx, dy)
  let side = if dx < 0 { -1 } else { 1 }
  draw.line(at, end, stroke: detail)
  draw.circle(at, radius: 1.3, stroke: none, fill: ink)
  draw.content(offset(end, side * 3, 0), text(size: 7.5pt, at.split(".").last()),
               anchor: if dx < 0 { "east" } else { "west" })
}

#flowsheet({
  import draw: content
  content((0, 566), text(size: 11pt, weight: "bold")[Process symbols and anchors],
          anchor: "west")

  // Row 1: tall columns and mixer-settler
  unit-label((105, 542), [Packed column])
  packed-column((105, 466), "column")
  anchor-label("column.gas-inlet", -16, 0)
  anchor-label("column.gas-outlet", -14, 5)
  anchor-label("column.liquid-inlet", 12, 11)
  anchor-label("column.liquid-outlet", 12, -5)
  anchor-label("column.bed-top", 10, 0)
  anchor-label("column.bed-bottom", 10, 0)
  draw.circle("column.bed-center", radius: 1.3, stroke: none, fill: ink)
  content(offset("column.bed-center", 0, -5), text(size: 7.5pt)[bed-center], anchor: "north")

  unit-label((315, 542), [Distillation column])
  distillation-column((305, 466), "distillation")
  anchor-label("distillation.feed", -14, 0)
  anchor-label("distillation.distillate", 12, 0)
  anchor-label("distillation.bottoms", 12, 0)

  unit-label((525, 542), [Mixer–settler stage])
  mixer-settler((525, 474), "stage")
  anchor-label("stage.inlet", -15, 0)
  anchor-label("stage.outlet", 15, 0)
  anchor-label("stage.reagent-inlet", 11, 13)
  anchor-label("stage.return-inlet", -15, -7)
  anchor-label("stage.return-outlet", 15, -7)
  anchor-label("stage.organic-inlet", 15, 7)
  anchor-label("stage.organic-outlet", -15, 7)

  // Row 2: core ChE separation, heat transfer, and reaction
  unit-label((105, 386), [Flash drum])
  flash-drum((105, 336), "flash")
  anchor-label("flash.feed", -14, 0)
  anchor-label("flash.vapor", 12, 8)
  anchor-label("flash.liquid", 12, -8)

  unit-label((315, 386), [Heat exchanger])
  heat-exchanger((315, 338), "hx")
  anchor-label("hx.inlet", -14, 0)
  anchor-label("hx.outlet", 14, 0)
  anchor-label("hx.utility-out", 12, 8)
  anchor-label("hx.utility-in", 12, -8)

  unit-label((525, 386), [Reactor])
  reactor((525, 338), "reactor")
  anchor-label("reactor.inlet", -14, 0)
  anchor-label("reactor.outlet", 14, 0)

  // Row 3: fluid movers and throttling
  unit-label((105, 286), [Pump])
  pump((105, 245), "pump")
  anchor-label("pump.inlet", -14, 0)
  anchor-label("pump.outlet", 14, 0)

  unit-label((315, 286), [Compressor])
  compressor((315, 245), "compressor")
  anchor-label("compressor.inlet", -14, 0)
  anchor-label("compressor.outlet", 14, 0)

  unit-label((525, 286), [Valve])
  valve((525, 243), "valve")
  anchor-label("valve.inlet", -14, 0)
  anchor-label("valve.outlet", 14, 0)

  // Row 4: stream junctions and stirred tank
  unit-label((105, 198), [Mixer])
  mixer((105, 156), "mixer")
  anchor-label("mixer.inlet-1", -14, 0)
  anchor-label("mixer.inlet-2", 12, 8)
  anchor-label("mixer.outlet", 14, 0)

  unit-label((315, 198), [Splitter])
  splitter((315, 162), "splitter")
  anchor-label("splitter.inlet", -14, 0)
  anchor-label("splitter.outlet-1", 14, 0)
  anchor-label("splitter.outlet-2", 12, -8)

  unit-label((525, 198), [Stirred tank])
  stirred-tank((525, 156), "tank")
  anchor-label("tank.inlet", -14, 0)
  anchor-label("tank.outlet", 14, 0)

  // Row 5: solids and phase-change vessels
  unit-label((105, 114), [Filter])
  cake-filter((105, 76), "filter")
  anchor-label("filter.inlet", -14, 0)
  anchor-label("filter.outlet", 14, 0)
  anchor-label("filter.cake-outlet", 12, -9)

  unit-label((315, 114), [Cone-bottom precipitation tank])
  precipitation-tank((315, 74), "precipitation")
  anchor-label("precipitation.inlet", -14, 0)
  anchor-label("precipitation.outlet", 14, 0)
  anchor-label("precipitation.solids-outlet", 12, -9)

  unit-label((525, 114), [Evaporator])
  evaporator((525, 72), "evaporator")
  anchor-label("evaporator.inlet", -14, 0)
  anchor-label("evaporator.outlet", 14, 0)
  anchor-label("evaporator.vapor-outlet", 11, 10)

  // Row 6: crystallizer and stream styles
  unit-label((105, 28), [Stirred crystallizer])
  crystallizer((105, -20), "crystallizer")
  anchor-label("crystallizer.inlet", -14, 0)
  anchor-label("crystallizer.outlet", 14, 0)
  anchor-label("crystallizer.purge-outlet", 12, 12)

  unit-label((315, 28), [Streams])
  let styles = (
    (aqueous-stream, [Aqueous]),
    (organic-stream, [Organic]),
    (gas-stream, [Gas]),
    (utility-stream, [Utility]),
  )
  for (index, (sample, label)) in styles.enumerate() {
    let y = 6 - 12 * index
    sample((276, y), (315, y))
    content((324, y), label, anchor: "west")
  }
})
