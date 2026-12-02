#import "../lib.typ": *

#set page(width: 17cm, height: auto, margin: 6pt)

#let offset(at, dx, dy) = (rel: (dx, dy), to: at)
#let lane-title(y, body) = draw.content(
  (0, y + 40), text(size: 10pt, weight: "bold", body), anchor: "west",
)

#let brine = [Raw brine]
#let product = $upright("Li")_2 upright("CO")_3$
#let purge-note = [Mother-liquor purge,\ part returned to feed]

#let feed(to) = {
  let start = (horizontal: (44, 0), vertical: to)
  draw.content((horizontal: (0, 0), vertical: to), brine, anchor: "west")
  aqueous-stream(start, to)
}

#let product-stream(from) = {
  let end = (horizontal: (436, 0), vertical: from)
  aqueous-stream(from, end)
  draw.content(offset(end, 5, 0), product, anchor: "west")
}

#let acid-feed(to) = {
  let start = offset(to, 0, 18)
  utility-stream(start, to)
  draw.content(offset(start, 0, 3), [HCl and strip water], anchor: "south")
}

#let mother-liquor(from) = {
  let end = offset(from, 0, 16)
  aqueous-stream(from, end, dashed: true)
  draw.content(offset(end, 0, 3), align(center, purge-note), anchor: "south")
}

#let organic-return(from, to, body) = {
  let outlet-bend = offset(from, 8, 0)
  let inlet-bend = offset(to, -8, 0)
  let right = offset(outlet-bend, 0, -36)
  let left = (horizontal: inlet-bend, vertical: right)
  organic-stream(from, outlet-bend, right, left, inlet-bend, to)
  draw.content(offset((left, 50%, right), 0, -4), body, anchor: "north")
}

#align(center, flowsheet({
  let top = 168
  let bottom = 56

  lane-title(top, [Saponified HBTA/TOPO])
  stirred-tank((67, top), "softener")
  cake-filter((101, top), "filter")
  mixer-settler((168, top), "top-extract")
  mixer-settler((231, top), "scrub")
  mixer-settler((307, top), "top-strip")
  crystallizer((405, top), "top-carbonate")

  feed("softener.inlet")
  aqueous-stream("softener.outlet", "filter.inlet")
  aqueous-stream("filter.outlet", "top-extract.inlet")
  organic-stream("top-extract.outlet", "scrub.inlet")
  organic-stream("scrub.outlet", "top-strip.inlet")
  aqueous-stream("top-strip.outlet", "top-carbonate.inlet")
  product-stream("top-carbonate.outlet")
  let cake = "filter.cake-outlet"
  let cake-end = offset(cake, 6, -6)
  utility-stream(cake, offset(cake, 0, -6), cake-end)
  draw.content(offset(cake-end, 3, 0), [Cake], anchor: "west")
  acid-feed("top-strip.reagent-inlet")
  mother-liquor("top-carbonate.purge-outlet")
  organic-return("top-strip.return-outlet", "top-extract.return-inlet",
                 [Organic regeneration and return])

  unit-label((83, top - 20), [Soften and\ wash cake])
  unit-label((168, top - 20), [Extract])
  unit-label((231, top - 20), [Scrub sodium])
  unit-label((307, top - 20), [Acid strip])
  unit-label((405, top - 20), [Adjust strip\ water; carbonate])

  lane-title(bottom, [D2EHDTPA/BuPhen])
  mixer-settler((154, bottom), "bottom-extract")
  mixer-settler((231, bottom), "bottom-strip")
  precipitation-tank((307, bottom), "cleanup")
  evaporator((364, bottom), "concentrate")
  crystallizer((405, bottom), "bottom-carbonate")

  feed("bottom-extract.inlet")
  organic-stream("bottom-extract.outlet", "bottom-strip.inlet")
  aqueous-stream("bottom-strip.outlet", "cleanup.inlet")
  aqueous-stream("cleanup.outlet", "concentrate.inlet")
  aqueous-stream("concentrate.outlet", "bottom-carbonate.inlet")
  product-stream("bottom-carbonate.outlet")
  let solids = "cleanup.solids-outlet"
  utility-stream(solids, offset(solids, 0, -3), offset(solids, -20, -3))
  gas-stream("concentrate.vapor-outlet", offset("concentrate.vapor-outlet", 0, 15))
  acid-feed("bottom-strip.reagent-inlet")
  mother-liquor("bottom-carbonate.purge-outlet")
  organic-return("bottom-strip.return-outlet", "bottom-extract.return-inlet",
                 [NaOH regeneration and return])

  unit-label((154, bottom - 20), [Extract])
  unit-label((231, bottom - 20), [Acid strip])
  unit-label((307, bottom - 25), [Strip-liquor\ cleanup])
  unit-label((385, bottom - 20), [Concentrate\ and carbonate])
}))
