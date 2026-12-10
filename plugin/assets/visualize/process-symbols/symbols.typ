#import "@preview/cetz:0.5.3": canvas, coordinate, draw

#let ink = rgb("#202830")
#let shell = 0.75pt + ink
#let detail = 0.5pt + rgb("#697680")
#let vessel-fill = rgb("#F1F4F5")

#let state-palette(state) = {
  if state == "normal" {
    (
      shell: shell,
      detail: detail,
      detail-color: rgb("#697680"),
      fill: vessel-fill,
      control-stroke: 0.6pt + ink,
      control-fill: white,
      motor-fill: white,
      text: none,
    )
  } else if state == "active" {
    let blue = rgb("#0072B2")
    (
      shell: 1.25pt + blue,
      detail: 0.5pt + blue,
      detail-color: blue,
      fill: rgb("#EAF5FB"),
      control-stroke: 1.25pt + blue,
      control-fill: rgb("#EAF5FB"),
      motor-fill: rgb("#EAF5FB"),
      text: blue,
    )
  } else if state == "muted" {
    (
      shell: 0.75pt + rgb("#727C84"),
      detail: 0.5pt + rgb("#8A949C"),
      detail-color: rgb("#8A949C"),
      fill: rgb("#F7F8F9"),
      control-stroke: 0.6pt + rgb("#727C84"),
      control-fill: rgb("#F7F8F9"),
      motor-fill: rgb("#F7F8F9"),
      text: rgb("#525C64"),
    )
  } else {
    panic("unknown equipment state: " + repr(state) + " (expected \"normal\", \"active\", or \"muted\")")
  }
}

#let stream-stroke(kind, dashed: false) = {
  if type(dashed) != bool {
    panic("stream dashed argument must be a boolean")
  }
  if dashed and kind != "aqueous" {
    panic("dashed: true is only supported for kind: \"aqueous\"")
  }
  if kind == "aqueous" {
    (paint: rgb("#0072B2"), thickness: 0.85pt, dash: if dashed { (3pt, 2pt) } else { "solid" })
  } else if kind == "organic" {
    (paint: rgb("#D55E00"), thickness: 0.85pt, dash: (3pt, 2pt))
  } else if kind == "gas" {
    (paint: rgb("#6F4C9B"), thickness: 0.85pt, dash: (1.2pt, 2pt))
  } else if kind == "utility" {
    (paint: rgb("#68747C"), thickness: 0.55pt)
  } else {
    panic("unknown stream kind: " + repr(kind) + " (expected \"aqueous\", \"organic\", \"gas\", or \"utility\")")
  }
}

#let flowsheet(body) = {
  set text(font: "Latin Modern Roman", size: 8.5pt, fill: ink)
  show math.equation: set text(font: "Latin Modern Math")
  set par(leading: 0.22em)
  canvas(length: 1pt, body)
}

#let state-text(pal, body) = if pal.text == none { body } else { text(fill: pal.text, body) }

#let unit-label(at, body, state: "normal") = {
  let pal = state-palette(state)
  draw.content(
    at,
    align(center, state-text(pal, strong(body))),
    anchor: "north",
  )
}

#let stream(stroke, points) = draw.line(
  ..points, stroke: stroke, mark: (end: "stealth", scale: 0.66),
)

#let aqueous-stream(..points, dashed: false) = stream(
  stream-stroke("aqueous", dashed: dashed),
  points,
)
#let organic-stream(..points) = stream(
  stream-stroke("organic"), points,
)
#let gas-stream(..points) = stream(
  stream-stroke("gas"), points,
)
#let utility-stream(..points) = stream(
  stream-stroke("utility"), points,
)

#let crossing-bridge(at, gap: 6) = {
  if type(gap) not in (int, float) or gap <= 0 {
    panic("crossing-bridge gap must be a positive number in canvas units")
  }
  (kind: "crossing-bridge", at: at, gap: float(gap))
}

#let resolve-2d(ctx, coord) = {
  if type(coord) == dictionary and "rel" in coord and "to" not in coord {
    panic("relative coordinates in ortho-stream require an explicit 'to' anchor or point")
  }
  let (_, pt) = coordinate.resolve(ctx, coord, update: false)
  (float(pt.at(0)), float(pt.at(1)))
}

#let ortho-stream(
  start,
  end,
  via: (),
  first: "horizontal",
  kind: "aqueous",
  dashed: false,
  breaks: (),
) = {
  if first not in ("horizontal", "vertical") {
    panic("ortho-stream first must be \"horizontal\" or \"vertical\", got " + repr(first))
  }
  if type(via) != array {
    panic("ortho-stream via must be an array of coordinates")
  }
  if type(breaks) != array {
    panic("ortho-stream breaks must be an array of crossing-bridge descriptors")
  }
  let st = stream-stroke(kind, dashed: dashed)
  let eps = 1e-4
  let arrow-clearance = 6.0

  draw.get-ctx(ctx => {
    let raw-waypoints = (start, ..via, end).map(c => resolve-2d(ctx, c))

    // Insert elbows for unaligned consecutive waypoints.
    let expanded = (raw-waypoints.at(0),)
    for i in range(1, raw-waypoints.len()) {
      let a = expanded.last()
      let b = raw-waypoints.at(i)
      let dx = b.at(0) - a.at(0)
      let dy = b.at(1) - a.at(1)
      if calc.abs(dx) <= eps and calc.abs(dy) <= eps {
        continue
      } else if calc.abs(dx) <= eps or calc.abs(dy) <= eps {
        expanded.push(b)
      } else if first == "horizontal" {
        expanded.push((b.at(0), a.at(1)))
        expanded.push(b)
      } else {
        expanded.push((a.at(0), b.at(1)))
        expanded.push(b)
      }
    }

    // Drop consecutive duplicates and merge consecutive collinear legs in the same direction.
    let vertices = ()
    for p in expanded {
      if vertices.len() == 0 {
        vertices.push(p)
        continue
      }
      let prev = vertices.last()
      if calc.abs(p.at(0) - prev.at(0)) <= eps and calc.abs(p.at(1) - prev.at(1)) <= eps {
        continue
      }
      if vertices.len() >= 2 {
        let p0 = vertices.at(vertices.len() - 2)
        let p1 = prev
        let horiz-same = (
          calc.abs(p0.at(1) - p1.at(1)) <= eps
            and calc.abs(p1.at(1) - p.at(1)) <= eps
            and (p1.at(0) - p0.at(0)) * (p.at(0) - p1.at(0)) > 0
        )
        let vert-same = (
          calc.abs(p0.at(0) - p1.at(0)) <= eps
            and calc.abs(p1.at(0) - p.at(0)) <= eps
            and (p1.at(1) - p0.at(1)) * (p.at(1) - p1.at(1)) > 0
        )
        if horiz-same or vert-same {
          vertices.at(vertices.len() - 1) = p
          continue
        }
      }
      vertices.push(p)
    }

    if vertices.len() < 2 {
      panic("ortho-stream requires a non-zero-length route")
    }

    let seg-count = vertices.len() - 1
    let seg-breaks = range(seg-count).map(_ => ())

    for br in breaks {
      if type(br) != dictionary or br.at("kind", default: none) != "crossing-bridge" {
        panic("ortho-stream breaks entries must be created with crossing-bridge()")
      }
      let gap = br.at("gap", default: 0)
      if type(gap) not in (int, float) or gap <= 0 {
        panic("crossing-bridge gap must be positive")
      }
      let center = resolve-2d(ctx, br.at)
      let half = float(gap) / 2.0
      let matches = ()
      for i in range(seg-count) {
        let p0 = vertices.at(i)
        let p1 = vertices.at(i + 1)
        let dx = p1.at(0) - p0.at(0)
        let dy = p1.at(1) - p0.at(1)
        if calc.abs(dy) <= eps {
          let seg-len = calc.abs(dx)
          let lo-x = calc.min(p0.at(0), p1.at(0))
          let hi-x = calc.max(p0.at(0), p1.at(0))
          if calc.abs(center.at(1) - p0.at(1)) <= eps and center.at(0) >= lo-x - eps and center.at(0) <= hi-x + eps {
            let t = if dx > 0 { center.at(0) - p0.at(0) } else { p0.at(0) - center.at(0) }
            matches.push((i, t, seg-len))
          }
        } else {
          let seg-len = calc.abs(dy)
          let lo-y = calc.min(p0.at(1), p1.at(1))
          let hi-y = calc.max(p0.at(1), p1.at(1))
          if calc.abs(center.at(0) - p0.at(0)) <= eps and center.at(1) >= lo-y - eps and center.at(1) <= hi-y + eps {
            let t = if dy > 0 { center.at(1) - p0.at(1) } else { p0.at(1) - center.at(1) }
            matches.push((i, t, seg-len))
          }
        }
      }
      if matches.len() == 0 {
        panic("crossing-bridge at " + repr(br.at) + " does not lie on the ortho-stream route")
      }
      if matches.len() > 1 {
        panic("crossing-bridge at " + repr(br.at) + " matches multiple runs on the ortho-stream route")
      }
      let (seg-idx, t, seg-len) = matches.at(0)
      if t - half <= eps or t + half >= seg-len - eps {
        panic("crossing-bridge gap at " + repr(br.at) + " touches an elbow or endpoint")
      }
      if seg-idx == seg-count - 1 and seg-len - (t + half) < arrow-clearance - eps {
        panic("crossing-bridge gap at " + repr(br.at) + " overlaps the terminal arrow clearance zone")
      }
      seg-breaks.at(seg-idx).push((t - half, t + half))
    }

    let polylines = ()
    let current = (vertices.at(0),)
    for i in range(seg-count) {
      let p0 = vertices.at(i)
      let p1 = vertices.at(i + 1)
      let intervals = seg-breaks.at(i).sorted(key: pair => pair.at(0))
      if intervals.len() == 0 {
        current.push(p1)
      } else {
        for j in range(1, intervals.len()) {
          if intervals.at(j - 1).at(1) >= intervals.at(j).at(0) - eps {
            panic("crossing-bridge gaps overlap on ortho-stream")
          }
        }
        let dx = p1.at(0) - p0.at(0)
        let dy = p1.at(1) - p0.at(1)
        let seg-len = calc.sqrt(dx * dx + dy * dy)
        let ux = dx / seg-len
        let uy = dy / seg-len
        for (lo, hi) in intervals {
          current.push((p0.at(0) + ux * lo, p0.at(1) + uy * lo))
          polylines.push(current)
          current = ((p0.at(0) + ux * hi, p0.at(1) + uy * hi),)
        }
        current.push(p1)
      }
    }
    polylines.push(current)

    for (idx, poly) in polylines.enumerate() {
      if idx == polylines.len() - 1 {
        draw.line(..poly, stroke: st, mark: (end: "stealth", scale: 0.66))
      } else {
        draw.line(..poly, stroke: st)
      }
    }
  })
}

#let signal-line(..points) = draw.line(
  ..points.pos(),
  stroke: (paint: ink, thickness: 0.5pt, dash: (2.5pt, 2pt)),
  mark: (end: "stealth", scale: 0.52),
)

#let stream-number(at, id, shape: "diamond") = {
  if shape not in ("diamond", "circle") {
    panic("stream-number shape must be \"diamond\" or \"circle\", got " + repr(shape))
  }
  draw.scope({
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
}

// Normalize CSV (row-type: dictionary) or JSON row arrays into an ordered, ID-keyed snapshot.
#let hmb-data(rows) = {
  if type(rows) != array or rows.len() == 0 {
    panic("hmb-data requires a non-empty array of row dictionaries")
  }
  let order = ()
  let by-id = (:)
  let expected-fields = none

  for (idx, row) in rows.enumerate() {
    if type(row) != dictionary {
      panic("hmb-data row " + str(idx) + " must be a dictionary")
    }
    if "stream_id" not in row {
      panic("hmb-data row " + str(idx) + " is missing required field 'stream_id'")
    }
    let raw-id = row.at("stream_id")
    if type(raw-id) != str or raw-id.trim() == "" {
      panic("hmb-data row " + str(idx) + " must have a nonblank string 'stream_id'")
    }
    let sid = raw-id.trim()
    if sid in by-id {
      panic("duplicate stream_id in hmb-data: " + repr(sid))
    }

    let fields = row.keys().filter(k => k != "stream_id").sorted()
    if expected-fields == none {
      expected-fields = fields
    } else if fields != expected-fields {
      panic("inconsistent fields in hmb-data for stream_id " + repr(sid))
    }

    let cleaned = (:)
    for field in fields {
      let val = row.at(field)
      if val == none {
        cleaned.insert(field, none)
      } else if type(val) == str {
        if val.trim() == "" {
          cleaned.insert(field, none)
        } else {
          cleaned.insert(field, val)
        }
      } else if type(val) in (int, float) {
        cleaned.insert(field, str(val))
      } else {
        panic("unsupported quantity type in hmb-data for stream " + repr(sid) + ", field " + repr(field))
      }
    }

    order.push(sid)
    by-id.insert(sid, cleaned)
  }

  (
    kind: "hmb-data",
    order: order,
    fields: expected-fields,
    rows: by-id,
  )
}

#let check-hmb-data(data) = {
  if type(data) != dictionary or data.at("kind", default: none) != "hmb-data" {
    panic("expected an hmb-data snapshot created with hmb-data(rows)")
  }
}

#let normalize-stream-id(id, caller) = {
  if type(id) != str or id.trim() == "" {
    panic("unknown stream_id in " + caller + ": " + repr(id))
  }
  id.trim()
}

#let stream-badge(at, id, data, shape: "diamond") = {
  check-hmb-data(data)
  let sid = normalize-stream-id(id, "stream-badge")
  if sid not in data.rows {
    panic("unknown stream_id in stream-badge: " + repr(id))
  }
  stream-number(at, sid, shape: shape)
}

#let hmb-table(data, columns, ids: auto) = {
  check-hmb-data(data)
  if type(columns) != array or columns.len() == 0 {
    panic("hmb-table requires a non-empty array of (field, heading) pairs")
  }
  let seen-fields = ()
  for col in columns {
    if type(col) != array or col.len() != 2 {
      panic("hmb-table columns entries must be (field, heading) pairs")
    }
    let field = col.at(0)
    if type(field) != str or field not in data.fields {
      panic("unknown field in hmb-table: " + repr(field))
    }
    if field in seen-fields {
      panic("duplicate field in hmb-table: " + repr(field))
    }
    seen-fields.push(field)
  }

  let selected-ids = if ids == auto {
    data.order
  } else {
    if type(ids) != array or ids.len() == 0 {
      panic("hmb-table ids must be auto or a non-empty array of stream IDs")
    }
    let seen-ids = ()
    for raw-id in ids {
      let sid = normalize-stream-id(raw-id, "hmb-table")
      if sid not in data.rows {
        panic("unknown stream_id in hmb-table: " + repr(raw-id))
      }
      if sid in seen-ids {
        panic("duplicate stream_id in hmb-table: " + repr(sid))
      }
      seen-ids.push(sid)
    }
    seen-ids
  }

  let headers = ([Stream], ..columns.map(c => c.at(1)))
  let cells = ()
  for sid in selected-ids {
    let row = data.rows.at(sid)
    cells.push([#sid])
    for (field, _) in columns {
      let val = row.at(field)
      cells.push(if val == none { [\u{2014}] } else { [#val] })
    }
  }

  set text(font: "Latin Modern Roman", size: 8pt, fill: ink)
  show math.equation: set text(font: "Latin Modern Math")
  table(
    columns: 1 + columns.len(),
    align: (left, ..range(columns.len()).map(_ => right)),
    stroke: none,
    inset: (x: 6pt, y: 3.5pt),
    table.hline(stroke: 0.75pt + ink),
    table.header(..headers.map(h => strong(h))),
    table.hline(stroke: 0.45pt + ink),
    ..cells,
    table.hline(stroke: 0.75pt + ink),
  )
}

#let process-block(at, name, body, width: 56, height: 26, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    let hw = width / 2
    let hh = height / 2
    rect((-hw, -hh), (hw, hh), stroke: pal.shell, fill: pal.fill)
    content((0, 0), align(center, state-text(pal, body)))
    anchor("inlet", (-hw, 0))
    anchor("outlet", (hw, 0))
    anchor("top", (0, hh))
    anchor("bottom", (0, -hh))
  })
}

#let control-loop(at, tag, name: none, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    circle((0, 0), radius: 9, stroke: pal.control-stroke, fill: pal.control-fill)
    content((0, 0), state-text(pal, text(size: 6.5pt, weight: "bold")[#tag]))
    anchor("top", (0, 9))
    anchor("bottom", (0, -9))
    anchor("left", (-9, 0))
    anchor("right", (9, 0))
  })
}

// The support point is where the shaft enters the vessel roof.
#let agitator(at, pal: state-palette("normal")) = draw.scope({
  import draw: *
  translate(at)
  line((0, 3), (0, -19), stroke: pal.shell)
  rect((-3.5, 3), (3.5, 7), stroke: pal.shell, fill: pal.motor-fill)
  line((-4.5, -17), (4.5, -21), stroke: pal.shell)
  line((-4.5, -21), (4.5, -17), stroke: pal.shell)
})

#let column-distributor(at, width: 50, state: "normal") = {
  let pal = state-palette(state)
  draw.scope({
    import draw: *
    translate(at)
    let hw = width / 2
    line((-hw, 1.5), (hw, 1.5), stroke: pal.shell)
    let count = calc.max(3, int(calc.floor(width / 7)))
    for i in range(count) {
      let x = -hw + 4 + i * (width - 8) / calc.max(1, count - 1)
      line((x, 1.5), (x, -2.5), stroke: pal.detail)
      circle((x, -3.5), radius: 0.7, stroke: none, fill: pal.detail-color)
    }
  })
}

#let clipped-hatch(hw, hh, step, stroke, slope: 1) = {
  import draw: line
  let span = hw + hh
  let n = int(calc.floor(span / step))
  for k in range(-n, n + 1) {
    let c = k * step
    if slope == 1 {
      let x0 = calc.max(-hw, -hh - c)
      let x1 = calc.min(hw, hh - c)
      if x1 - x0 > 0.2 {
        line((x0, x0 + c), (x1, x1 + c), stroke: stroke)
      }
    } else {
      let x0 = calc.max(-hw, c - hh)
      let x1 = calc.min(hw, c + hh)
      if x1 - x0 > 0.2 {
        line((x0, c - x0), (x1, c - x1), stroke: stroke)
      }
    }
  }
}

#let packing-bed(at, width: 50, height: 24, state: "normal") = {
  let pal = state-palette(state)
  draw.scope({
    import draw: *
    translate(at)
    let hw = width / 2
    let hh = height / 2
    rect((-hw, -hh), (hw, hh), stroke: pal.detail, fill: pal.fill)
    clipped-hatch(hw, hh, 6, pal.detail, slope: 1)
  })
}

#let demister(at, width: 50, height: 6, state: "normal") = {
  let pal = state-palette(state)
  draw.scope({
    import draw: *
    translate(at)
    let hw = width / 2
    let hh = height / 2
    rect((-hw, -hh), (hw, hh), stroke: pal.detail, fill: pal.fill)
    clipped-hatch(hw, hh, 4.5, pal.detail, slope: 1)
    clipped-hatch(hw, hh, 4.5, pal.detail, slope: -1)
  })
}

#let dz-slice(at, width: 50, height: 8, label: $dif z$, state: "normal") = {
  let pal = state-palette(state)
  draw.scope({
    import draw: *
    translate(at)
    let hw = width / 2
    let hh = height / 2
    let slice-stroke = (paint: pal.detail-color, thickness: 0.6pt, dash: (2.5pt, 1.5pt))
    line((-hw, hh), (hw, hh), stroke: slice-stroke)
    line((-hw, -hh), (hw, -hh), stroke: slice-stroke)
    let bx = hw + 7
    line((bx, hh), (bx + 2.5, hh), (bx + 2.5, -hh), (bx, -hh), stroke: pal.detail)
    if label != none {
      content((bx + 4.5, 0), state-text(pal, text(size: 7.5pt, label)), anchor: "west")
    }
  })
}

#let packed-column(at, name, state: "normal", internals: auto) = {
  let pal = state-palette(state)
  if internals != auto and internals != none and type(internals) != function {
    panic("packed-column internals must be auto, none, or a function state => { ... }")
  }
  draw.group(name: name, {
    import draw: *
    translate(at)
    if internals == auto {
      rect((-30, -36), (30, 36), fill: pal.fill, stroke: pal.shell)
    } else if type(internals) == function {
      internals(state)
    }
    rect((-30, -53), (30, 53), radius: (rest: (30, 12)), stroke: pal.shell)
    line((30, -36), (35, -36), stroke: pal.detail)
    line((30, 36), (35, 36), stroke: pal.detail)
    anchor("gas-inlet", (-30, -40))
    anchor("gas-outlet", (0, 53))
    anchor("liquid-inlet", (30, 41))
    anchor("liquid-outlet", (0, -53))
    anchor("bed-top", (35, 36))
    anchor("bed-bottom", (35, -36))
    anchor("bed-center", (0, 0))
  })
}

#let stirred-tank(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-14, -14), (14, 13), radius: (south: 5), stroke: pal.shell, fill: pal.fill)
    agitator((0, 13), pal: pal)
    anchor("inlet", (-14, 0))
    anchor("outlet", (14, 0))
  })
}

#let cake-filter(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-8, -10), (8, 10), radius: 1.5, stroke: pal.shell, fill: pal.fill)
    line((-7.5, -5), (7.5, -5), stroke: pal.detail)
    for x in (-5, 0, 5) {
      line((x - 2, -5), (x + 2, 5), stroke: pal.detail)
    }
    anchor("inlet", (-8, 0))
    anchor("outlet", (8, 0))
    anchor("cake-outlet", (4, -10))
  })
}

#let mixer-settler(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-23, -13), (23, 13), radius: (rest: (3, 5)), stroke: pal.shell, fill: pal.fill)
    line((-4, -12.5), (-4, 12.5), stroke: pal.detail)
    line((-3.5, -4), (22.5, -4), stroke: pal.detail)
    agitator((-14, 13), pal: pal)
    anchor("inlet", (-23, 0))
    anchor("outlet", (23, 0))
    anchor("reagent-inlet", (-6, 13))
    anchor("return-inlet", (-23, -8))
    anchor("return-outlet", (23, -8))
    anchor("organic-inlet", (23, 8))
    anchor("organic-outlet", (-23, 8))
  })
}

#let precipitation-tank(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    line((-15, 13), (15, 13), (15, -9), (0, -18), (-15, -9),
         close: true, stroke: pal.shell, fill: pal.fill)
    agitator((0, 13), pal: pal)
    anchor("inlet", (-15, 0))
    anchor("outlet", (15, 0))
    anchor("solids-outlet", (0, -18))
  })
}

#let evaporator(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-13, -14), (13, 15), radius: (rest: (7, 5)), stroke: pal.shell, fill: pal.fill)
    line((-12.5, -2), (12.5, -2), stroke: pal.detail)
    line((-8, -11), (-5, -6), (-2, -11), (2, -6), (5, -11), (8, -6), stroke: pal.detail)
    anchor("inlet", (-13, 0))
    anchor("outlet", (13, 0))
    anchor("vapor-outlet", (0, 15))
  })
}

#let crystallizer(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-15, -14), (15, 13), radius: (south: 5), stroke: pal.shell, fill: pal.fill)
    agitator((0, 13), pal: pal)
    for (x, y) in ((-9, -7), (8, -8), (5, -10)) {
      line((x - 1.6, y), (x, y + 1.6), (x + 1.6, y), (x, y - 1.6),
           close: true, stroke: pal.detail)
    }
    anchor("inlet", (-15, 0))
    anchor("outlet", (15, 0))
    anchor("purge-outlet", (9, 13))
  })
}

#let heat-exchanger(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    circle((0, 0), radius: 13, stroke: pal.shell, fill: pal.fill)
    line((-13, 0), (-7.5, 0), (-4.5, 5), (0, -5), (4.5, 5), (7.5, 0), (13, 0),
         stroke: pal.shell)
    anchor("inlet", (-13, 0))
    anchor("outlet", (13, 0))
    anchor("utility-in", (0, -13))
    anchor("utility-out", (0, 13))
  })
}

#let flash-drum(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-11, -18), (11, 18), radius: (rest: (11, 6)), stroke: pal.shell, fill: pal.fill)
    line((-10.5, -4), (10.5, -4), stroke: pal.detail)
    line((-9.5, 8), (9.5, 8), stroke: (paint: pal.detail-color, thickness: 0.5pt, dash: (2pt, 1.5pt)))
    anchor("feed", (-11, 0))
    anchor("vapor", (0, 18))
    anchor("liquid", (0, -18))
  })
}

#let distillation-column(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    // Overhead condenser loop and bottoms reboiler loop
    line((0, 34), (0, 39), (23, 39), (23, 32.5), stroke: pal.detail)
    line((17.5, 27), (12, 27), stroke: pal.detail)
    line((0, -34), (0, -39), (23, -39), (23, -32.5), stroke: pal.detail)
    line((17.5, -27), (12, -27), stroke: pal.detail)
    // Column shell and alternating-downcomer trays
    rect((-12, -34), (12, 34), radius: (rest: (12, 7)), stroke: pal.shell, fill: pal.fill)
    for (index, y) in (-20, -10, 0, 10, 20).enumerate() {
      if calc.rem(index, 2) == 0 {
        line((-11.5, y), (7.5, y), stroke: pal.detail)
      } else {
        line((-7.5, y), (11.5, y), stroke: pal.detail)
      }
    }
    // Overhead condenser and bottoms reboiler
    circle((23, 27), radius: 5.5, stroke: pal.shell, fill: pal.fill)
    line((19, 27), (21, 29.2), (25, 24.8), (27, 27), stroke: pal.detail)
    circle((23, -27), radius: 5.5, stroke: pal.shell, fill: pal.fill)
    line((19, -27), (21, -24.8), (25, -29.2), (27, -27), stroke: pal.detail)
    anchor("feed", (-12, 0))
    anchor("distillate", (28.5, 27))
    anchor("bottoms", (28.5, -27))
  })
}

#let reactor(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-18, -10), (18, 10), radius: (rest: (6, 10)), stroke: pal.shell, fill: pal.fill)
    line((-10, -9.5), (-10, 9.5), stroke: pal.detail)
    line((10, -9.5), (10, 9.5), stroke: pal.detail)
    line((-10, -9.5), (10, 9.5), stroke: pal.detail)
    line((-10, 9.5), (10, -9.5), stroke: pal.detail)
    anchor("inlet", (-18, 0))
    anchor("outlet", (18, 0))
  })
}

#let pump(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    line((-7, -12.5), (7, -12.5), (4.5, -7), (-4.5, -7),
         close: true, stroke: pal.shell, fill: pal.fill)
    circle((0, 0), radius: 10, stroke: pal.shell, fill: pal.fill)
    line((0, 10), (12, 10), (12, 4), (9.17, 4), (0, 4),
         close: true, stroke: none, fill: pal.fill)
    line((0, 10), (12, 10), (12, 4), (9.17, 4), stroke: pal.shell)
    anchor("inlet", (-10, 0))
    anchor("outlet", (12, 7))
  })
}

#let compressor(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    line((-13, -11), (13, -6.5), (13, 6.5), (-13, 11),
         close: true, stroke: pal.shell, fill: pal.fill)
    anchor("inlet", (-13, 0))
    anchor("outlet", (13, 0))
  })
}

#let valve(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    line((0, 0), (0, 7), stroke: pal.shell)
    arc((4.5, 7), start: 0deg, stop: 180deg, radius: 4.5, mode: "CLOSE",
        stroke: pal.shell, fill: pal.fill)
    line((-9, -6), (-9, 6), (0, 0), close: true, stroke: pal.shell, fill: pal.fill)
    line((9, -6), (9, 6), (0, 0), close: true, stroke: pal.shell, fill: pal.fill)
    anchor("inlet", (-9, 0))
    anchor("outlet", (9, 0))
  })
}

#let mixer(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    circle((0, 0), radius: 7, stroke: pal.shell, fill: pal.fill)
    content((0, 0), state-text(pal, text(size: 7pt, weight: "bold")[M]))
    anchor("inlet-1", (-7, 0))
    anchor("inlet-2", (0, 7))
    anchor("outlet", (7, 0))
  })
}

#let splitter(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    circle((0, 0), radius: 7, stroke: pal.shell, fill: pal.fill)
    content((0, 0), state-text(pal, text(size: 7pt, weight: "bold")[S]))
    anchor("inlet", (-7, 0))
    anchor("outlet-1", (7, 0))
    anchor("outlet-2", (0, -7))
  })
}

// --- New unit operations (v2) ---

#let fixed-bed(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-12, -20), (12, 20), radius: (rest: (12, 6)), stroke: pal.shell, fill: pal.fill)
    line((-11.5, -11), (11.5, -11), stroke: pal.detail)
    line((-11.5, 11), (11.5, 11), stroke: pal.detail)
    line((-11.5, -11), (11.5, 11), stroke: pal.detail)
    line((-11.5, 11), (11.5, -11), stroke: pal.detail)
    anchor("inlet", (0, 20))
    anchor("outlet", (0, -20))
  })
}

#let clarifier(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    line((-20, 11), (20, 11), (20, -3), (0, -16), (-20, -3),
         close: true, stroke: pal.shell, fill: pal.fill)
    // Liquid surface, central feedwell, and rake detail
    line((-19.5, 6), (19.5, 6), stroke: pal.detail)
    rect((-4.5, 1), (4.5, 11), stroke: pal.detail, fill: pal.fill)
    line((0, 11), (0, -11), stroke: pal.detail)
    line((-13, -4.5), (0, -11), (13, -4.5), stroke: pal.detail)
    anchor("inlet", (-20, 4))
    anchor("outlet", (20, 4))
    anchor("solids-outlet", (0, -16))
  })
}

#let plate-exchanger(at, name, drop: 40, state: "normal") = {
  let pal = state-palette(state)
  if type(drop) not in (int, float) or drop <= 0 {
    panic("plate-exchanger drop must be a positive number in canvas units")
  }
  draw.group(name: name, {
    import draw: *
    translate(at)
    let hw = 15
    let hd = float(drop) / 2.0
    let hh = hd + 6
    rect((-hw, -hh), (hw, hh), radius: 1.5, stroke: pal.shell, fill: pal.fill)
    // Parallel plate stack with countercurrent flow cues
    for x in (-9, -4.5, 0, 4.5, 9) {
      line((x, -hh + 3), (x, hh - 3), stroke: pal.detail)
    }
    line((-hw, hd), (-9, hd), stroke: pal.detail)
    line((9, hd), (hw, hd), stroke: pal.detail)
    line((-hw, -hd), (-9, -hd), stroke: pal.detail)
    line((9, -hd), (hw, -hd), stroke: pal.detail)
    anchor("hot-inlet", (-hw, hd))
    anchor("hot-outlet", (hw, hd))
    anchor("cold-inlet", (hw, -hd))
    anchor("cold-outlet", (-hw, -hd))
  })
}

#let dryer(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-17, -11), (17, 11), radius: 2, stroke: pal.shell, fill: pal.fill)
    // Drying element (heating serpentine) and solids baffle
    line((-11, -5), (-7.5, -1), (-4, -5), (-0.5, -1), (3, -5), (6.5, -1), (10, -5),
         stroke: pal.detail)
    line((-12, 4), (12, 4), stroke: (paint: pal.detail-color, thickness: 0.5pt, dash: (2pt, 1.5pt)))
    anchor("inlet", (-17, 0))
    anchor("outlet", (17, 0))
    anchor("vapor-outlet", (0, 11))
  })
}

#let mill(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-15, -12), (15, 12), radius: (rest: (6, 6)), stroke: pal.shell, fill: pal.fill)
    circle((0, 0), radius: 7.5, stroke: pal.detail)
    line((-5.3, -5.3), (5.3, 5.3), stroke: pal.detail)
    line((-5.3, 5.3), (5.3, -5.3), stroke: pal.detail)
    circle((0, 0), radius: 2, stroke: pal.shell, fill: pal.motor-fill)
    anchor("inlet", (-15, 0))
    anchor("outlet", (15, 0))
  })
}

#let membrane(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-16, -11), (16, 11), radius: 1.5, stroke: pal.shell, fill: pal.fill)
    // Horizontal membrane partition separating feed/retentate channel from permeate side
    line((-15.5, -1.5), (15.5, -1.5),
         stroke: (paint: pal.detail-color, thickness: 0.65pt, dash: (2.5pt, 1.8pt)))
    for x in (-7, 0, 7) {
      line((x, 2), (x, -5.5), stroke: pal.detail)
      line((x - 1.5, -4), (x, -5.5), (x + 1.5, -4), stroke: pal.detail)
    }
    anchor("feed", (-16, 4.5))
    anchor("retentate", (16, 4.5))
    anchor("permeate", (0, -11))
  })
}

#let electrolyzer(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    rect((-16, -13), (16, 13), radius: 1.5, stroke: pal.shell, fill: pal.fill)
    // Central separator diaphragm
    line((0, -12.5), (0, 12.5),
         stroke: (paint: pal.detail-color, thickness: 0.5pt, dash: (2pt, 1.8pt)))
    // Paired electrodes (cathode left, anode right)
    line((-7, -8), (-7, 7), stroke: pal.shell)
    line((7, -8), (7, 7), stroke: pal.shell)
    line((-10, -8), (-4, -8), stroke: pal.detail)
    line((4, -8), (10, -8), stroke: pal.detail)
    anchor("water-inlet", (-16, 0))
    anchor("hydrogen-outlet", (-7, 13))
    anchor("oxygen-outlet", (7, 13))
    anchor("power-in", (0, -13))
  })
}

#let turbine(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    // Expanding casing (mirror of compressor) and horizontal output shaft
    line((-13, -6.5), (13, -11), (13, 11), (-13, 6.5),
         close: true, stroke: pal.shell, fill: pal.fill)
    line((13, 1.2), (18, 1.2), stroke: pal.shell)
    line((13, -1.2), (18, -1.2), stroke: pal.shell)
    line((18, -3), (18, 3), stroke: pal.shell)
    anchor("inlet", (-13, 0))
    anchor("outlet", (6, -9.79))
    anchor("shaft-out", (18, 0))
  })
}

#let furnace(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    // Fired radiant chamber tapering to convection flue stack
    line((-16, -13), (16, -13), (16, 5), (6, 11), (6, 17), (-6, 17), (-6, 11), (-16, 5),
         close: true, stroke: pal.shell, fill: pal.fill)
    // Horizontal process coil across upper chamber
    line((-16, 1), (-10, 1), (-7, 4), (-3.5, -2), (0, 4), (3.5, -2), (7, 4), (10, 1), (16, 1),
         stroke: pal.shell)
    // Generic burner flame cue at chamber base
    line((-4, -13), (-2, -8), (0, -10.5), (2, -8), (4, -13), stroke: pal.detail)
    anchor("inlet", (-16, 1))
    anchor("outlet", (16, 1))
    anchor("fuel-inlet", (-7, -13))
    anchor("air-inlet", (7, -13))
    anchor("flue-outlet", (0, 17))
  })
}

#let cyclone(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    // Upper cylindrical barrel over conical solids leg
    line((-11, 12), (11, 12), (11, 0), (0, -18), (-11, 0),
         close: true, stroke: pal.shell, fill: pal.fill)
    line((-11, 0), (11, 0), stroke: pal.detail)
    // Vortex finder tube extending through roof
    rect((-2.5, 3), (2.5, 16), stroke: pal.shell, fill: pal.fill)
    // Tangential inlet baffle line
    line((-11, 7), (-3, 7), stroke: pal.detail)
    anchor("inlet", (-11, 7))
    anchor("gas-outlet", (0, 16))
    anchor("solids-outlet", (0, -18))
  })
}

#let phase-exchanger(at, name, direction, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    circle((0, 0), radius: 13, stroke: pal.shell, fill: pal.fill)
    // Horizontal utility coil
    line((-13, 0), (-7.5, 0), (-4.5, 4), (0, -4), (4.5, 4), (7.5, 0), (13, 0),
         stroke: pal.detail)
    // Vertical phase-change directional cue
    line((0, 10), (0, -10), stroke: pal.shell)
    if direction == "down" {
      line((-3.5, -5.5), (0, -9.5), (3.5, -5.5), stroke: pal.shell)
      anchor("vapor-inlet", (0, 13))
      anchor("liquid-outlet", (0, -13))
    } else {
      line((-3.5, 5.5), (0, 9.5), (3.5, 5.5), stroke: pal.shell)
      anchor("liquid-inlet", (0, -13))
      anchor("vapor-outlet", (0, 13))
    }
    anchor("utility-in", (-13, 0))
    anchor("utility-out", (13, 0))
  })
}

#let condenser(at, name, state: "normal") = phase-exchanger(at, name, "down", state: state)

#let reboiler(at, name, state: "normal") = phase-exchanger(at, name, "up", state: state)

#let cstr(at, name, state: "normal") = {
  let pal = state-palette(state)
  draw.group(name: name, {
    import draw: *
    translate(at)
    // Outer heat-transfer jacket wrapping the lower vessel
    rect((-17, -17), (17, 4), radius: (south: 7), stroke: pal.shell, fill: pal.fill)
    // Inner stirred vessel
    rect((-14, -14), (14, 13), radius: (south: 5), stroke: pal.shell, fill: pal.fill)
    agitator((0, 13), pal: pal)
    anchor("inlet", (-14, 8.5))
    anchor("outlet", (14, 8.5))
    anchor("utility-in", (-17, -6))
    anchor("utility-out", (17, -6))
  })
}
