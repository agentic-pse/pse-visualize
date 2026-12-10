#import "lib.typ": *

#set page(width: auto, height: auto, margin: 10pt)

#let offset(at, dx, dy) = (rel: (dx, dy), to: at)
#let anchor-label(at, dx, dy) = {
  let end = offset(at, dx, dy)
  let side = if dx < 0 { -1 } else { 1 }
  draw.line(at, end, stroke: detail)
  draw.circle(at, radius: 1.3, stroke: none, fill: ink)
  draw.content(offset(end, side * 3, 0), text(size: 7pt, at.split(".").last()),
               anchor: if dx < 0 { "east" } else { "west" })
}

#flowsheet({
  import draw: content
  content((0, 840), text(size: 11pt, weight: "bold")[Process symbols, anchors, states, and column internals],
          anchor: "west")

  let c1 = 105
  let c2 = 325
  let c3 = 545
  let c4 = 765

  // Row 1: tall columns, plate exchanger, and mixer-settler
  unit-label((c1, 816), [Packed column])
  packed-column((c1, 740), "column")
  anchor-label("column.gas-inlet", -14, 0)
  anchor-label("column.gas-outlet", -14, 6)
  anchor-label("column.liquid-inlet", 12, 10)
  anchor-label("column.liquid-outlet", 12, -6)
  anchor-label("column.bed-top", 10, 0)
  anchor-label("column.bed-bottom", 10, 0)
  draw.circle("column.bed-center", radius: 1.3, stroke: none, fill: ink)
  content(offset("column.bed-center", 0, -5), text(size: 7pt)[bed-center], anchor: "north")

  unit-label((c2, 816), [Distillation column])
  distillation-column((c2 - 10, 740), "distillation")
  anchor-label("distillation.feed", -14, 0)
  anchor-label("distillation.distillate", 12, 0)
  anchor-label("distillation.bottoms", 12, 0)

  unit-label((c3, 816), [Plate exchanger])
  plate-exchanger((c3, 740), "phe", drop: 40)
  anchor-label("phe.hot-inlet", -14, 0)
  anchor-label("phe.hot-outlet", 14, 0)
  anchor-label("phe.cold-outlet", -14, 0)
  anchor-label("phe.cold-inlet", 14, 0)

  unit-label((c4, 816), [Mixer–settler stage])
  mixer-settler((c4, 746), "stage")
  anchor-label("stage.inlet", -14, 0)
  anchor-label("stage.outlet", 14, 0)
  anchor-label("stage.reagent-inlet", 10, 12)
  anchor-label("stage.return-inlet", -14, -8)
  anchor-label("stage.return-outlet", 14, -8)
  anchor-label("stage.organic-inlet", 14, 8)
  anchor-label("stage.organic-outlet", -14, 8)

  // Row 2: flash drum and heat exchangers
  unit-label((c1, 656), [Flash drum])
  flash-drum((c1, 608), "flash")
  anchor-label("flash.feed", -14, 0)
  anchor-label("flash.vapor", 12, 8)
  anchor-label("flash.liquid", 12, -8)

  unit-label((c2, 656), [Heat exchanger])
  heat-exchanger((c2, 610), "hx")
  anchor-label("hx.inlet", -14, 0)
  anchor-label("hx.outlet", 14, 0)
  anchor-label("hx.utility-out", 12, 8)
  anchor-label("hx.utility-in", 12, -8)

  unit-label((c3, 656), [Condenser])
  condenser((c3, 610), "condenser")
  anchor-label("condenser.vapor-inlet", 12, 8)
  anchor-label("condenser.liquid-outlet", 12, -8)
  anchor-label("condenser.utility-in", -14, 0)
  anchor-label("condenser.utility-out", 14, 0)

  unit-label((c4, 656), [Reboiler])
  reboiler((c4, 610), "reboiler")
  anchor-label("reboiler.vapor-outlet", 12, 8)
  anchor-label("reboiler.liquid-inlet", 12, -8)
  anchor-label("reboiler.utility-in", -14, 0)
  anchor-label("reboiler.utility-out", 14, 0)

  // Row 3: reactors, fixed bed, and furnace
  unit-label((c1, 554), [Reactor])
  reactor((c1, 506), "reactor")
  anchor-label("reactor.inlet", -14, 0)
  anchor-label("reactor.outlet", 14, 0)

  unit-label((c2, 554), [CSTR])
  cstr((c2, 506), "cstr")
  anchor-label("cstr.inlet", -14, 4)
  anchor-label("cstr.outlet", 14, 4)
  anchor-label("cstr.utility-in", -14, -4)
  anchor-label("cstr.utility-out", 14, -4)

  unit-label((c3, 554), [Fixed bed])
  fixed-bed((c3, 506), "fixed-bed")
  anchor-label("fixed-bed.inlet", 14, 6)
  anchor-label("fixed-bed.outlet", 14, -6)

  unit-label((c4, 554), [Furnace])
  furnace((c4, 506), "furnace")
  anchor-label("furnace.inlet", -14, 0)
  anchor-label("furnace.outlet", 14, 0)
  anchor-label("furnace.flue-outlet", 12, 7)
  anchor-label("furnace.fuel-inlet", -12, -10)
  anchor-label("furnace.air-inlet", 12, -10)

  // Row 4: fluid movers and valve
  unit-label((c1, 446), [Pump])
  pump((c1, 405), "pump")
  anchor-label("pump.inlet", -14, 0)
  anchor-label("pump.outlet", 14, 0)

  unit-label((c2, 446), [Compressor])
  compressor((c2, 405), "compressor")
  anchor-label("compressor.inlet", -14, 0)
  anchor-label("compressor.outlet", 14, 0)

  unit-label((c3, 446), [Turbine])
  turbine((c3, 405), "turbine")
  anchor-label("turbine.inlet", -14, 0)
  anchor-label("turbine.shaft-out", 14, 0)
  anchor-label("turbine.outlet", 12, -10)

  unit-label((c4, 446), [Valve])
  valve((c4, 403), "valve")
  anchor-label("valve.inlet", -14, 0)
  anchor-label("valve.outlet", 14, 0)

  // Row 5: junctions, stirred tank, and membrane
  unit-label((c1, 354), [Mixer])
  mixer((c1, 314), "mixer")
  anchor-label("mixer.inlet-1", -14, 0)
  anchor-label("mixer.inlet-2", 12, 8)
  anchor-label("mixer.outlet", 14, 0)

  unit-label((c2, 354), [Splitter])
  splitter((c2, 318), "splitter")
  anchor-label("splitter.inlet", -14, 0)
  anchor-label("splitter.outlet-1", 14, 0)
  anchor-label("splitter.outlet-2", 12, -8)

  unit-label((c3, 354), [Stirred tank])
  stirred-tank((c3, 314), "tank")
  anchor-label("tank.inlet", -14, 0)
  anchor-label("tank.outlet", 14, 0)

  unit-label((c4, 354), [Membrane])
  membrane((c4, 316), "membrane")
  anchor-label("membrane.feed", -14, 0)
  anchor-label("membrane.retentate", 14, 0)
  anchor-label("membrane.permeate", 12, -9)

  // Row 6: solids separation
  unit-label((c1, 266), [Cake filter])
  cake-filter((c1, 224), "filter")
  anchor-label("filter.inlet", -14, 0)
  anchor-label("filter.outlet", 14, 0)
  anchor-label("filter.cake-outlet", 12, -9)

  unit-label((c2, 266), [Precipitation tank])
  precipitation-tank((c2, 222), "precipitation")
  anchor-label("precipitation.inlet", -14, 0)
  anchor-label("precipitation.outlet", 14, 0)
  anchor-label("precipitation.solids-outlet", 12, -9)

  unit-label((c3, 266), [Clarifier])
  clarifier((c3, 222), "clarifier")
  anchor-label("clarifier.inlet", -14, 0)
  anchor-label("clarifier.outlet", 14, 0)
  anchor-label("clarifier.solids-outlet", 12, -9)

  unit-label((c4, 266), [Cyclone])
  cyclone((c4, 222), "cyclone")
  anchor-label("cyclone.inlet", -14, 0)
  anchor-label("cyclone.gas-outlet", 12, 7)
  anchor-label("cyclone.solids-outlet", 12, -9)

  // Row 7: evaporation, crystallization, drying, and milling
  unit-label((c1, 170), [Evaporator])
  evaporator((c1, 126), "evaporator")
  anchor-label("evaporator.inlet", -14, 0)
  anchor-label("evaporator.outlet", 14, 0)
  anchor-label("evaporator.vapor-outlet", 11, 10)

  unit-label((c2, 170), [Stirred crystallizer])
  crystallizer((c2, 126), "crystallizer")
  anchor-label("crystallizer.inlet", -14, 0)
  anchor-label("crystallizer.outlet", 14, 0)
  anchor-label("crystallizer.purge-outlet", 12, 11)

  unit-label((c3, 170), [Dryer])
  dryer((c3, 128), "dryer")
  anchor-label("dryer.inlet", -14, 0)
  anchor-label("dryer.outlet", 14, 0)
  anchor-label("dryer.vapor-outlet", 12, 9)

  unit-label((c4, 170), [Mill])
  mill((c4, 128), "mill")
  anchor-label("mill.inlet", -14, 0)
  anchor-label("mill.outlet", 14, 0)

  // Row 8: electrolyzer, streams, equipment states, and column internals
  unit-label((c1, 74), [Electrolyzer])
  electrolyzer((c1, 24), "electrolyzer")
  anchor-label("electrolyzer.water-inlet", -14, 0)
  anchor-label("electrolyzer.hydrogen-outlet", -12, 10)
  anchor-label("electrolyzer.oxygen-outlet", 12, 10)
  anchor-label("electrolyzer.power-in", 12, -10)

  unit-label((c2, 74), [Streams])
  let styles = (
    (aqueous-stream, [Aqueous]),
    (organic-stream, [Organic]),
    (gas-stream, [Gas]),
    (utility-stream, [Utility]),
  )
  for (index, (sample, label)) in styles.enumerate() {
    let y = 44 - 12 * index
    sample((c2 - 42, y), (c2 - 3, y))
    content((c2 + 6, y), label, anchor: "west")
  }

  unit-label((c3, 74), [Equipment states])
  stirred-tank((c3 - 54, 24), "st-normal", state: "normal")
  unit-label((c3 - 54, 4), [normal], state: "normal")
  stirred-tank((c3, 24), "st-active", state: "active")
  unit-label((c3, 4), [active], state: "active")
  stirred-tank((c3 + 54, 24), "st-muted", state: "muted")
  unit-label((c3 + 54, 4), [muted], state: "muted")

  unit-label((c4, 74), [Column cutaway internals])
  demister((c4 - 22, 46), width: 46, height: 6)
  content((c4 + 10, 46), text(size: 7pt)[demister], anchor: "west")
  column-distributor((c4 - 22, 34), width: 46)
  content((c4 + 10, 34), text(size: 7pt)[column-distributor], anchor: "west")
  packing-bed((c4 - 22, 12), width: 46, height: 22)
  dz-slice((c4 - 22, 12), width: 46, height: 8, label: $dif z$)
  content((c4 + 30, 18), text(size: 7pt)[packing-bed], anchor: "west")
  content((c4 + 30, 6), text(size: 7pt)[dz-slice], anchor: "west")
})
