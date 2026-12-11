# Typst and Touying presentation guide

Use this reference with `pse-visualize:touying` for native Typst (`.typ`) slide decks and
48×36 in conference posters. Native `.typ` presentations (`pse-visualize:touying`) are
separate from Quarto: use `pse-visualize:touying` for Typst slides and posters,
`pse-visualize:quarto` for multi-format HTML and PDF reports or notebooks, and
`pse-visualize:beamer` for `.tex`-parity venues. Story order, word budgets, single-source
figures, and release delivery belong to [slide-decks](slide-decks.md) and
[rendering-guide](rendering-guide.md).

## Compiler pin and native package stack

**Pinned compiler and slide engine:** target Typst `0.15.1` with
`@preview/touying:0.8.0` (the published Typst Universe release) and embedded
Latin Modern fonts (`Latin Modern Sans`, `Latin Modern Roman`, `Latin Modern
Mono`, `Latin Modern Math`). Touying exposes `touying-reduce` and
`touying-diagram` with built-in CeTZ and Fletcher bindings: CeTZ `0.5.3`
auto-binding compiles on `0.8.0`, whereas Fletcher `0.6.0` removed
`fletcher.hide`, so its animated auto-binding requires Touying `0.8.1`. Author
static Fletcher `0.6.0` diagrams on `0.8.0`; promote to `0.8.1` only once
published and verified against the starter deck and reducer checks.

**Verified LaTeX/Beamer → Typst `0.15.1` package parity:** start with `cetz`,
`fletcher`, and `lilaq`, and add optional packages only when exercised. Because
`cetz-plot 0.1.4` pins `cetz 0.5.2`, prefer `lilaq 0.6.0` in any file that also
imports `process-symbols` (`cetz 0.5.3`).

| Capability | LaTeX / Beamer | Verified Typst `0.15.1` package |
| --- | --- | --- |
| Flowsheets & canvas graphics | `tikz` / `chemplants` | `process-symbols` on `@preview/cetz:0.5.3` |
| Workflows & block diagrams | `tikz` / `forest` | `@preview/fletcher:0.6.0` (static on Touying `0.8.0`) |
| Native CSV vector plots | `pgfplots` | `@preview/lilaq:0.6.0` (avoid `cetz-plot 0.1.4` with `cetz 0.5.3`) |
| Chemical structures & formulas | `chemfig` / `mhchem` | `alchemist 0.2.0`, `molchemist 0.1.6`, `typsium 0.3.2`, `whalogen 0.3.0` |
| Quantities, units & alignment | `siunitx` | `zero 0.7.1`, `unify 0.8.1` |
| Callouts, theorems & subfigures | `tcolorbox`, `amsthm`, `subcaption` | `showybox 2.0.4`, `ctheorems 2.0.0`, `theorion 0.6.0`, `subpar 0.2.2` |
| Circuits, algorithms & code | `circuitikz`, `algorithmicx`, `listings` | `circuiteria 0.2.1`, `ohmage 26.12.6`, `lovelace 0.3.1`, `codly 2.0.0` |
| Numbering & slide overlays | `enumitem`, `tikzmark` | `numbly 0.1.0`, `pinit 0.2.2`, `ribbony 0.1.1` |

## Authoring pitfalls

- **Typst markup is not Markdown:** write `*bold*` and `_italic_` (never
  `**bold**`), `=` for headings (never `#`), and `---` for an em dash rather
  than a horizontal rule (use `#line(length: 100%)`).
- **Content `[]` versus code `{}` and trailing blocks:** pass styled prose in
  `[...]` and expressions or statements in `{...}`. A function's final content
  argument can sit outside parentheses (`#pse-callout(title: "Basis")[...]`),
  which keeps slide bodies readable without extra nesting.
- **Scripts as markup, not Unicode:** write `CO#sub[2]`, `CH#sub[4]`, and
  `Nm#super[3]`, never raw `CO₂` or `Nm³`. Latin Modern Sans lacks the Unicode
  sub/superscript digits and signs, so they compile without warning into blank
  `.notdef` glyphs, and its Latin-1 `¹²³` mismatch `#super[]` metrics. A
  string `title:` cannot hold markup, so pass content: `title: [CO#sub[2] capture]`.
- **Contextual measurement:** `here()`, `measure()`, and `query()` require a
  `context { ... }` block; wrap width-dependent measurement in
  `layout(avail => context { let sz = measure(width: avail.width, body); ... })`
  so wrapped lines match placed width.
- **Figures and vertical stacks:** reserve `#figure[]` for captioned displays
  and disable automatic float placement on fixed slides; use
  `#stack(dir: ttb, spacing: ...)` between fixed-height bands so implicit
  paragraph spacing does not push content onto an extra page.
- **Porting from 16 cm Beamer canvases:** Touying's 16:9 canvas is wider than
  16 cm Beamer, so apply [whitespace and margins](slide-decks.md#tier-1--core-visual-and-scannability-laws)
  when porting Beamer dimensions and type sizes.

## Overflow guards, telemetry, and build checks

**Compile-time guards and their limits:** `pse-deck.typ` guards three regions
independently before placing content: the fixed header banner (title plus
section label), the takeaway plus body region, and `#pse-section` dividers.
`poster-template.typ` wraps every 48×36 in poster band in `pse-poster-slot`.
Each guard aborts compilation with the region name, title or slot name, and
measured overflow in points (`pt`). Because `measure()` inspects flow-laid-out
blocks, it cannot catch out-of-flow `place()` collisions or overlapping labels
inside CeTZ, Fletcher, or Lilaq canvases; inspect the rendered PDF for those.
Because the body `layout()` wrapper hides Touying pre-layout reveal marks
(`#pause`, `touying-reducer` CeTZ reveals), pass `guard-body: false` on a
`#pse-slide` that uses Touying reducer reveals (keeping the header guard and
telemetry active) and verify body bounds with `latex_visual_qa.py`, or prefer
explicit parameterized `state:` slides per Tier 3.

**Structured slide metadata:** every slide emits `<pse-slide-meta>` carrying
`slide`, `kind` (`"title"`, `"section"`, `"content"`, or `"results"`), `title`,
`section`, `words`, `has_visual`, `word_budget` (`60` for declared results
slides, `80` otherwise), and `within_budget`. `build_deck.py` extracts it with
`typst eval 'query(<pse-slide-meta>).map(it => it.value)' --in <source.typ>`
using the same `--root`, `--font-path`, and `--input` flags (legacy
`typst query --field value <source.typ> "<pse-slide-meta>"` remains a manual
alternative).

**Shared draft and release commands:** copy the starters from
`assets/visualize/project/touying/` (including `worked-curves.csv`), vendor
`process-symbols` under `vendor/process-symbols/`, and rewrite the
`process-symbols` import in `worked-visuals.typ` to
`/vendor/process-symbols/lib.typ` so Typst resolves it inside the project root.
Build and check drafts and releases with:

```bash
python3 build_deck.py worked-deck.typ --out-dir builds/deck
python3 build_deck.py --poster poster-template.typ --out-dir builds/poster
python3 <plugin>/scripts/visualize/latex_visual_qa.py builds/deck/worked-deck.pdf \
  --profile touying --output-dir builds/qa-deck --contact-sheet
python3 <plugin>/scripts/visualize/latex_visual_qa.py builds/poster/poster-template.pdf \
  --profile standalone --output-dir builds/qa-poster
```

`build_deck.py` keeps the PDF, `--deps` JSON dependency list, compile log,
telemetry JSON, and diagnostics summary; fails on invalid telemetry, page-count
mismatch, missing or failing `pdffonts`, any Type 3 font, or any missing glyph
(`.notdef`, NUL, or U+FFFD) in the compiled PDF text; and reports over-budget
slides, `results` slides missing a visual, and, when Latin Modern Sans is
embedded, raw Unicode sub/superscripts in the entry and local imported `.typ`
files (excluding `vendor/`) with `file:line:column` and the `#sub[]`/`#super[]`
fix. Without PyMuPDF the check falls back to `pdftotext`, which drops `.notdef`
glyphs and infers missing Latin Modern Sans scripts from unextracted source
literals; install `pymupdf-lite` for exact per-glyph `.notdef` inspection
(including mixed-font variable reuse).

Check deck PDFs with `--profile touying`: its font floors (12 pt body, 10 pt
figure labels) are calibrated to the 841.89 × 473.56 pt canvas and 15 pt
`pse-deck.typ` body, and it reads the header banner's left title and right
section tag as one header. `--profile beamer` scales its floors from the 16 cm
Beamer width and misreports a Touying deck.

**Compiler warning taxonomy:** `build_deck.py` strips literal backspace
characters (`\b`) and the fake `unknown font family:` transport prefix emitted
by Touying's `uniwarn` helper before classifying warnings into
`CONTENT_OVERFLOW`, `LAYOUT_NONCONVERGENCE`, `MISSING_RESOURCE`, and
`FONT_FALLBACK`, while keeping source locations and preserving unclassified
warnings (`UNKNOWN_WARNING`) for release review.

## PowerPoint export bridge

Export `.pptx` only from the locked, verified Typst revision and never iterate
in PowerPoint ([Tier 3 Async PowerPoint bridge](slide-decks.md#tier-3--specialized-formats)).

- **Optional editable `.pptx` (`typ2pptx`):** `typ2pptx 0.2.3` with
  `--typst-ts-cli <path-to-v0.8.0-rc4>` produces native editable slide text on
  Typst `0.15.1` + Touying `0.8.0` until `typ2pptx` bundles a `0.15`-compatible
  CLI. Editability is element-dependent (text versus vector graphics), so
  inspect the exported `.pptx` directly before promising editable figures. Do
  not feed plain `typst compile --format svg` output into `typ2pptx`; standard
  Typst SVG outlines glyphs and lacks the converter's text annotations.
- **Locked fidelity fallback (300 DPI PNG):** when editable conversion is
  unavailable or shifts layout, render one full-bleed 300 DPI PNG per slide at
  16:9 (`typst compile --format png --ppi 300`) and assemble with `python-pptx`
  (or `touying-exporter` at 300 PPI when compatible).
- **Distribution hygiene:** keep presenter notes in `.typ` source, confirm notes
  are stripped from the distribution `.pptx`, render and inspect that saved
  `.pptx` slide by slide, and report any optional converter gap alongside the
  verified PDF.

## Attribution

The Typst authoring pitfalls and compiler-warning normalization (`uniwarn` `\b`
stripping and warning taxonomy in `build_deck.py`) are adapted from
[SeaSlides](https://github.com/touying-typ/seaslides) (MIT License):

```text
Copyright (c) 2026 OrangeX4 <orangex4@qq.com>

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
