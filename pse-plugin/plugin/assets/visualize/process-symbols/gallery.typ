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
  content((0, 440), text(size: 11pt, weight: "bold")[Process symbols and anchors],
          anchor: "west")

  unit-label((106, 418), [Packed column])
  packed-column((106, 345), "column")
  anchor-label("column.gas-inlet", -18, 0)
  anchor-label("column.gas-outlet", -16, 5)
  anchor-label("column.liquid-inlet", 12, 12)
  anchor-label("column.liquid-outlet", 14, -5)
  anchor-label("column.bed-top", 12, 0)
  anchor-label("column.bed-bottom", 12, 0)
  draw.circle("column.bed-center", radius: 1.3, stroke: none, fill: ink)
  content(offset("column.bed-center", 0, -5), text(size: 7.5pt)[bed-center], anchor: "north")

  unit-label((341, 418), [Mixer–settler stage])
  mixer-settler((341, 360), "stage")
  anchor-label("stage.inlet", -17, 0)
  anchor-label("stage.outlet", 17, 0)
  anchor-label("stage.reagent-inlet", 12, 14)
  anchor-label("stage.return-inlet", -17, -7)
  anchor-label("stage.return-outlet", 17, -7)
  anchor-label("stage.organic-inlet", 17, 7)
  anchor-label("stage.organic-outlet", -17, 7)

  unit-label((106, 268), [Stirred tank])
  stirred-tank((106, 228), "tank")
  anchor-label("tank.inlet", -15, 0)
  anchor-label("tank.outlet", 15, 0)

  unit-label((341, 268), [Filter])
  cake-filter((341, 228), "filter")
  anchor-label("filter.inlet", -15, 0)
  anchor-label("filter.outlet", 15, 0)
  anchor-label("filter.cake-outlet", 13, -10)

  unit-label((106, 183), [Cone-bottom precipitation tank])
  precipitation-tank((106, 143), "precipitation")
  anchor-label("precipitation.inlet", -15, 0)
  anchor-label("precipitation.outlet", 15, 0)
  anchor-label("precipitation.solids-outlet", 13, -10)

  unit-label((341, 183), [Evaporator])
  evaporator((341, 130), "evaporator")
  anchor-label("evaporator.inlet", -15, 0)
  anchor-label("evaporator.outlet", 15, 0)
  anchor-label("evaporator.vapor-outlet", 11, 11)

  unit-label((106, 93), [Stirred crystallizer])
  crystallizer((106, 40), "crystallizer")
  anchor-label("crystallizer.inlet", -15, 0)
  anchor-label("crystallizer.outlet", 15, 0)
  anchor-label("crystallizer.purge-outlet", 13, 13)

  unit-label((341, 93), [Streams])
  let styles = (
    (aqueous-stream, [Aqueous]),
    (organic-stream, [Organic]),
    (gas-stream, [Gas]),
    (utility-stream, [Utility]),
  )
  for (index, (sample, label)) in styles.enumerate() {
    let y = 71 - 12 * index
    sample((302, y), (341, y))
    content((350, y), label, anchor: "west")
  }
})
