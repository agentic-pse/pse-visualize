// PSE House Slide Template — Typst + Touying 0.8.0 Prototype
// Moloch-inspired 16:9 scientific engineering deck with compile-time overflow guards
// and structured `typst query` slide telemetry.

#import "@preview/touying:0.8.0": *

// --- Okabe-Ito + Moloch-inspired palette ---
#let pse-ink = rgb("#202830")
#let pse-slate = rgb("#23373B")
#let pse-muted = rgb("#5B6770")
#let pse-rule = rgb("#D6DCE0")
#let pse-surface = rgb("#F4F6F8")
#let pse-blue = rgb("#0072B2")
#let pse-orange = rgb("#D55E00")
#let pse-green = rgb("#009E73")
#let pse-purple = rgb("#CC79A7")
#let pse-bg = rgb("#FFFFFF")

// --- Plain-text extraction for word counting & diagnostics ---
#let _seq-func = [].func()
#let _space-func = [ ].func()
#let _block-funcs = (block, par, heading, list.item, enum.item, grid.cell, table.cell, align, pad, rect, box)

#let content-to-text(it) = {
  if it == none { return "" }
  if type(it) == str { return it }
  if type(it) != content { return str(it) }
  let fn = it.func()
  let fields = it.fields()
  if fn == _space-func or fn == linebreak or fn == parbreak { return " " }
  if fn == sub or fn == super {
    return content-to-text(fields.at("body", default: none))
  }
  if fn == smartquote { return "\"" }
  if "text" in fields { return fields.text }
  if "children" in fields {
    if fn == _seq-func {
      return fields.children.map(content-to-text).join("")
    }
    return " " + fields.children.map(content-to-text).join(" ") + " "
  }
  if "body" in fields {
    let inner = content-to-text(fields.body)
    if fn in _block-funcs { return " " + inner + " " }
    return inner
  }
  if "child" in fields {
    let inner = content-to-text(fields.child)
    if fn in _block-funcs { return " " + inner + " " }
    return inner
  }
  ""
}

#let count-words(it) = {
  let raw = content-to-text(it).replace(regex("\\s+"), " ").trim()
  if raw == "" { return 0 }
  raw.split(" ").filter(w => w.len() > 0).len()
}

// --- Reusable layout primitives ---

#let pse-two-col(
  left-fr: 1fr,
  right-fr: 1.35fr,
  gutter: 22pt,
  align-y: top,
  col-left,
  col-right,
) = grid(
  columns: (left-fr, right-fr),
  column-gutter: gutter,
  align: (std.left + align-y, std.left + align-y),
  col-left,
  col-right,
)

#let pse-callout(
  title: none,
  accent: pse-blue,
  fill: pse-surface,
  body,
) = block(
  width: 100%,
  fill: fill,
  stroke: (left: 3pt + accent),
  radius: (right: 3pt),
  inset: (left: 12pt, right: 12pt, y: 10pt),
  breakable: false,
  {
    if title != none {
      block(below: 5pt, text(size: 13pt, weight: "bold", fill: accent)[#title])
    }
    set text(size: 13.5pt, fill: pse-ink)
    set par(leading: 0.55em)
    body
  },
)

// G21 recurring step checklist for multi-step process talks
#let pse-step-list(steps, active: 0) = block(
  width: 100%,
  fill: pse-surface,
  stroke: 0.6pt + pse-rule,
  radius: 3pt,
  inset: (x: 11pt, y: 9pt),
  {
    set text(size: 13pt)
    stack(
      dir: ttb,
      spacing: 6pt,
      ..steps.enumerate().map(((i, label)) => {
        let is-active = i == active
        let is-done = i < active
        let badge-fill = if is-active { pse-blue } else if is-done { pse-green } else { rgb("#CFD8DE") }
        let badge-text = if is-active or is-done { white } else { pse-muted }
        let txt-fill = if is-active { pse-blue } else if is-done { pse-ink } else { pse-muted }
        let txt-weight = if is-active { "bold" } else { "regular" }
        grid(
          columns: (17pt, 1fr),
          column-gutter: 8pt,
          align: (center + horizon, std.left + horizon),
          box(
            width: 16pt,
            height: 16pt,
            radius: 8pt,
            fill: badge-fill,
            align(center + horizon, text(size: 9.5pt, weight: "bold", fill: badge-text)[#(i + 1)]),
          ),
          text(weight: txt-weight, fill: txt-fill)[#label],
        )
      }),
    )
  },
)

// --- Slide builders ---

#let pse-title-slide(
  title: auto,
  subtitle: none,
  author: none,
  affiliation: none,
  date: none,
  config: (:),
) = touying-slide-wrapper(self => {
  let resolved-title = if title == auto { self.info.title } else { title }
  let resolved-subtitle = if subtitle == none { self.info.subtitle } else { subtitle }
  let resolved-author = if author == none { self.info.author } else { author }
  let resolved-affiliation = if affiliation == none { self.info.institution } else { affiliation }
  let resolved-date = if date == none { self.info.date } else { date }
  let title-str = content-to-text(resolved-title).replace(regex("\\s+"), " ").trim()
  let words = count-words(resolved-title) + count-words(resolved-subtitle) + count-words(resolved-author)

  let slide-self = utils.merge-dicts(
    self,
    config-page(
      fill: pse-bg,
      margin: (x: 48pt, y: 40pt),
      header: none,
      footer: none,
    ),
    config,
  )

  let body = {
    context [
      #metadata((
        slide: here().page(),
        kind: "title",
        title: title-str,
        section: "",
        words: words,
        has_visual: false,
        word_budget: 80,
        within_budget: words <= 80,
      )) <pse-slide-meta>
    ]

    // Clean top dark-slate band mirroring Moloch cover proportion
    place(top + left, dx: -48pt, dy: -40pt, rect(width: 100% + 96pt, height: 12pt, fill: pse-slate))
    place(top + left, dx: -48pt, dy: -28pt, rect(width: 100% + 96pt, height: 3pt, fill: pse-blue))

    align(horizon + left, block(width: 100%, {
      text(size: 30pt, weight: "bold", fill: pse-slate)[#resolved-title]
      if resolved-subtitle != none {
        v(10pt)
        text(size: 18pt, fill: pse-blue)[#resolved-subtitle]
      }
      v(18pt)
      line(length: 100%, stroke: 1.5pt + pse-blue)
      v(16pt)
      if resolved-author != none {
        text(size: 15.5pt, weight: "bold", fill: pse-ink)[#resolved-author]
        v(4pt)
      }
      if resolved-affiliation != none {
        text(size: 13.5pt, fill: pse-muted)[#resolved-affiliation]
        v(4pt)
      }
      if resolved-date != none {
        text(size: 12.5pt, fill: pse-muted)[#resolved-date]
      }
    }))
  }

  touying-slide(self: slide-self, body)
})

#let pse-section(
  title,
  subtitle: none,
  config: (:),
) = touying-slide-wrapper(self => {
  let title-str = content-to-text(title).replace(regex("\\s+"), " ").trim()
  let words = count-words(title) + count-words(subtitle)
  let slide-self = utils.merge-dicts(
    self,
    config-page(
      fill: pse-slate,
      margin: (x: 56pt, y: 48pt),
      header: none,
      footer: none,
    ),
    config,
  )
  let inner = {
    text(size: 28pt, weight: "bold", fill: white)[#title]
    v(12pt)
    line(length: 35%, stroke: 2.5pt + pse-blue)
    if subtitle != none {
      v(12pt)
      text(size: 16pt, fill: rgb("#D2DDE2"))[#subtitle]
    }
  }
  let body = {
    context [
      #metadata((
        slide: here().page(),
        kind: "section",
        title: title-str,
        section: title-str,
        words: words,
        has_visual: false,
        word_budget: 80,
        within_budget: words <= 80,
      )) <pse-slide-meta>
    ]
    layout(avail => context {
      let sz = measure(width: avail.width, inner)
      let overflow = sz.height - avail.height
      assert(
        sz.height <= avail.height,
        message: "Section divider overflow on \"" + title-str + "\": content height "
          + str(calc.round(sz.height.pt(), digits: 1)) + "pt exceeds available "
          + str(calc.round(avail.height.pt(), digits: 1)) + "pt by "
          + str(calc.round(overflow.pt(), digits: 1)) + "pt. Shorten section title or subtitle to fit on one slide.",
      )
      block(
        width: 100%,
        height: avail.height,
        align(horizon + left, inner),
      )
    })
  }
  touying-slide(self: slide-self, body)
})

#let pse-slide(
  title: "",
  takeaway: none,
  section: none,
  has-visual: false,
  word-budget: 80,
  word-count-override: none,
  config: (:),
  body,
) = touying-slide-wrapper(self => {
  let title-str = content-to-text(title).replace(regex("\\s+"), " ").trim()
  let sec-str = if section != none { content-to-text(section).replace(regex("\\s+"), " ").trim() } else { "" }
  let computed-words = if word-count-override != none {
    word-count-override
  } else {
    count-words(title) + count-words(takeaway) + count-words(body)
  }

  let header(self) = {
    set align(top)
    block(
      width: 100%,
      height: 52pt,
      fill: pse-slate,
      stroke: (bottom: 2.5pt + pse-blue),
      inset: (x: 34pt, y: 4pt),
      layout(avail => context {
        let sec-content = if section != none {
          text(size: 11pt, fill: rgb("#C6D4DB"))[#section]
        }
        let sec-w = if sec-content != none { measure(sec-content).width + 12pt } else { 0pt }
        let title-avail-w = avail.width - sec-w
        let title-content = {
          set par(leading: 0.25em)
          text(size: 19pt, weight: "bold", fill: white)[#title]
        }
        assert(
          title-avail-w > 0pt,
          message: "Slide header overflow on \"" + title-str + "\": section label leaves no width for title.",
        )
        let title-sz = measure(width: title-avail-w, title-content)
        let overflow = title-sz.height - avail.height
        assert(
          title-sz.height <= avail.height,
          message: "Slide header overflow on \"" + title-str + "\": header height "
            + str(calc.round(title-sz.height.pt(), digits: 1)) + "pt exceeds available "
            + str(calc.round(avail.height.pt(), digits: 1)) + "pt by "
            + str(calc.round(overflow.pt(), digits: 1)) + "pt. Shorten the slide title to <= 2 lines.",
        )
        block(
          width: 100%,
          height: avail.height,
          align(horizon, grid(
            columns: (1fr, auto),
            column-gutter: 12pt,
            align: (std.left + horizon, std.right + horizon),
            title-content,
            sec-content,
          )),
        )
      }),
    )
  }

  let footer(self) = {
    set align(bottom)
    stack(
      dir: ttb,
      block(
        width: 100%,
        inset: (x: 34pt, bottom: 7pt, top: 4pt),
        grid(
          columns: (1fr, auto),
          align: (std.left + horizon, std.right + horizon),
          text(size: 10pt, fill: pse-muted)[#self.store.short-title],
          text(size: 10pt, weight: "bold", fill: pse-slate)[
            #context utils.slide-counter.display() / #utils.last-slide-number
          ],
        ),
      ),
      components.progress-bar(height: 2pt, pse-blue, rgb("#E2E8EC")),
    )
  }

  let slide-self = utils.merge-dicts(
    self,
    config-page(
      fill: pse-bg,
      margin: (top: 66pt, bottom: 32pt, x: 34pt),
      header: header,
      footer: footer,
      header-ascent: 14pt,
      footer-descent: 6pt,
    ),
    config,
  )

  let inner = {
    if takeaway != none {
      block(
        width: 100%,
        below: 14pt,
        text(size: 15.5pt, weight: "bold", fill: pse-ink)[#takeaway],
      )
    }
    body
  }

  // Compile-time vertical overflow guard: aborts build immediately with slide title + pt overflow.
  let guarded-body = {
    context [
      #metadata((
        slide: here().page(),
        kind: "content",
        title: title-str,
        section: sec-str,
        words: computed-words,
        has_visual: has-visual,
        word_budget: word-budget,
        within_budget: computed-words <= word-budget,
      )) <pse-slide-meta>
    ]

    layout(avail => context {
      let sz = measure(width: avail.width, inner)
      let overflow = sz.height - avail.height
      assert(
        sz.height <= avail.height,
        message: "Slide overflow on \"" + title-str + "\": content height "
          + str(calc.round(sz.height.pt(), digits: 1)) + "pt exceeds available "
          + str(calc.round(avail.height.pt(), digits: 1)) + "pt by "
          + str(calc.round(overflow.pt(), digits: 1)) + "pt. Cut text, shorten labels, or split the slide (G7).",
      )
      inner
    })
  }

  touying-slide(self: slide-self, guarded-body)
})

// --- Deck show-rule entry point ---

#let pse-deck(
  title: [],
  subtitle: none,
  author: none,
  institution: none,
  date: none,
  short-title: [],
  body,
) = {
  set text(
    font: "Latin Modern Sans",
    size: 15pt,
    fill: pse-ink,
    lang: "en",
  )
  show math.equation: set text(font: "Latin Modern Math")
  show raw: set text(font: "Latin Modern Mono", size: 0.9em)
  set par(leading: 0.56em, justify: false)
  set list(
    marker: text(fill: pse-blue, weight: "bold")[▪],
    indent: 2pt,
    body-indent: 7pt,
    spacing: 9pt,
  )

  show: touying-slides.with(
    config-page(
      ..utils.page-args-from-aspect-ratio("16-9"),
      fill: pse-bg,
    ),
    config-info(
      title: title,
      subtitle: subtitle,
      author: author,
      institution: institution,
      date: date,
    ),
    config-colors(
      primary: pse-blue,
      secondary: pse-slate,
      neutral-lightest: pse-bg,
      neutral-dark: pse-slate,
      neutral-darkest: pse-ink,
    ),
    config-store(
      short-title: short-title,
    ),
  )

  body
}
