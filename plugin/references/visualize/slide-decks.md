# Scientific slide decks

Use these defaults for Beamer, Typst/Touying, Quarto presentations, PowerPoint,
one-slide posters, and graphical abstracts. Follow the deck section of the
project's `STYLE.md` first, then this reference, then any generic presentation
guidance the host provides. The project theme sets type sizes. Use generic
PowerPoint palette, dark/light contrast, visual motif, and title-rule guidance
only when neither a project theme nor a brand template exists. PowerPoint file
validation, font substitutions, and generators belong to whatever `.pptx`
tooling the host has installed; PSE requires none.

Use an existing project Beamer or Typst theme. Otherwise copy either the
[16:9 Moloch starter](../../assets/visualize/project/beamer/deck-header.tex)
and four-frame [worked Beamer starter](../../assets/visualize/project/beamer/worked-deck.tex),
or the Typst/Touying 16:9 deck and 48×36 in poster starters under
`assets/visualize/project/touying/` (see [typst-touying-guide](typst-touying-guide.md)),
once into the project and maintain those copies. Follow the
[standing editorial decision protocol](manuscript-review.md#standing-editorial-decisions)
before editing and at handoff.

For routine draft edits, read this preamble and Tier 1. Activate Tier 2 for
structural and multi-deck work, Tier 3 for the selected format, and Deck check
for delivery.

## Tier 1 — Core Visual and Scannability Laws

1. **Visual hierarchy.** Use short topic or question titles without a terminal
   period. Lead with a bold takeaway in the first body line, write short
   bullets with bold key terms, and left-align body text.
2. **One message per slide.** Split crowded slides instead of shrinking type,
   tightening spacing, or packing in a second message. Aim for about 60 words
   on results slides and 80 elsewhere; a short extra slide costs the reader
   less than a crowded one.
3. **Numbers in displays.** Give units, comparison basis, and useful decimal
   places in plots ([chart selection](plotting.md#chart-selection)) or concise
   tables with short, parallel cells. Keep values out of slide prose and omit
   oversized number callouts, which drop units and compete with the evidence
   display.
4. **Visible evidence on results slides.** Place the plot, table, or diagram
   beside its interpretation and necessary conditions or caveats; reserve
   text-only slides for questions and definitions. A finding stated without
   its evidence on the same slide asks the audience to take it on trust.
5. **Whitespace and margins.** Keep title size and position aligned across
   content slides, use one body size (with at most one smaller line for
   conditions), and preserve clearance around labels, diagrams, and footers.
   Keep automatic shrink disabled.
6. **Cohesive palette and typography.** Follow the project theme, use a
   consistent layout and diagram/chart-label style per slide type, and reuse
   figures under [one master visual source](rendering-guide.md#one-master-visual-source).
   Check placed legibility with `pse.mplstyle` (plus the `pse-deck.mplstyle`
   or 16:9 Beamer `pse-beamer.mplstyle` overlay),
   [plotting's sizing guidance](plotting.md#matplotlib-style-and-sizing), and
   the `process-symbols` figure style (`assets/visualize/process-symbols/README.md#figure-style`
   when `flowsheet` or `touying` is installed).
   A 16:9 Beamer page is 16 cm wide: to compare displayed text sizes with a
   13.333-inch PowerPoint slide, multiply Beamer point sizes by about 2.117
   (10 pt Beamer displays near 20 pt PowerPoint); scale by actual canvas width
   for other sizes.

## Tier 2 — Story Spine and Multi-Deck Hygiene

**Story and Structure Gate.** Before drafting a new deck or structurally
revising one, complete the upfront interview and get explicit Story Spine
approval under the
[Story and Structure Gate](story-gate.md#story-and-structure-gate).

**Narrative progression.** Move the spine from engineering background and why the
question matters, through the main question and sub-questions in order, to
evidence, answer, and consequence, with each slide's takeaway setting up the
next. Omit an opening summary or abstract slide. For live talks, pace roughly
one main slide per presentation minute unless the speaking plan sets otherwise.

**Standalone clarity and scope.** Default to a capable engineer outside the
subtopic. Give unfamiliar terms, base cases, case definitions, and material
limits on-slide so the deck stands alone without speaker notes. Keep companion
paper detail in the paper and name it once at the end.

**Structured Q&A backup deck.** Build the main deck, Q&A backup deck, and any
per-chapter decks as separate outputs so each can be presented and checked on
its own. Organize the backup by likely questions with an index slide, giving
each topic a question and an answer supported by evidence.

**Scope-sync check.** Before drafting or shipping, compare the Story Spine,
main and backup membership, headline claims, and deliverable formats against
the project's existing framing brief, scoped editorial decisions, and
configured output inventory where available. Resolve material drift before
proceeding.

**Clean bookends.** Put only the title and author on the cover, and collect
sources and photo credits on one final Sources slide where used.

## Tier 3 — Specialized Formats

**Multi-step design talks.** At an early decision gate, compare competing
candidates once, state the selection basis, and carry only the selected track
through the remaining units (move alternatives to backup). Show progress with
a **recurring checklist and highlighted PFD** from
[one master visual source](rendering-guide.md#one-master-visual-source) —
one ordered step list beside the same process flow diagram, highlighting the
current step in both and explaining steps in order. Lead with capability, keep
discarded fits and third-party measurement errors in backup or the companion
paper, and **bracket uncertain targets** (such as market price or cost
thresholds) by low, medium, and high regimes instead of a single pass/fail
wall.

**Thesis talks.** Open each chapter with a divider slide, carry the chapter
name as a quiet footline label (keeping `Chapter N:` prefixes out of slide
titles), and maintain separate per-chapter build targets.

**Posters and graphical abstracts.** Lead with the master schematic or PFD and
one or two legible high-signal plots reused under
[one master visual source](rendering-guide.md#one-master-visual-source), with
short labels. Omit word-heavy boxes and long species lists that fail at
thumbnail scale.

**Async PowerPoint bridge.** Iterate in the authoring source and export `.pptx`
only from the locked source revision using the project route and host tooling
when available. Preserve live presenter material in the authoring source, but
remove presenter-only notes — including entire `Say this:` cues — from the
distribution copy. Check that visible slide content carries all essential
reasoning and bounds. Verify the saved `.pptx` copy's notes with a host notes
inspector or read-only extraction of its notes text, and render that actual
file slide by slide. Open and inspect it in PowerPoint as well when available,
and report which viewer was checked (LibreOffice substitutes font metrics and
can hide overflow). If note inspection or the requested export is unavailable,
report the gap and retain the verified source-format output. PSE adds no
PowerPoint dependency or Teams upload step.

## Deck check

Use [release build verification](rendering-guide.md#release-build-verification)
for build freshness, logs, and pins, and
[LaTeX release sequence](latex-layout-and-qa.md#release-sequence) for
rendered-PDF geometry, fonts, and automated overlap diagnostics. Apply these
content and cross-format checks to every delivery format:

1. **Render the delivered file to one image per slide.** For Beamer, Typst/Touying,
   and Quarto PDFs, follow the
   [LaTeX release sequence](latex-layout-and-qa.md#release-sequence) with
   `--profile beamer` (`--profile standalone` for a one-page Typst poster) and
   an explicit `--output-dir` for color/grayscale images and overlap diagnostics.
   For PowerPoint, convert the delivered `.pptx` to
   PDF (for example `soffice --headless --convert-to pdf deck.pptx`), run the
   same release-sequence command on that PDF, and verify notes as Tier 3
   requires. For Quarto revealjs, export to PDF first and confirm it represents
   the delivered slides (unverified route).
2. **Inspect every slide at full size in color and grayscale.** Prefer a
   reader who did not write the slide. Use the contact sheet only for flow and
   consistency across slides.
3. **Check each slide against Tier 1 and the applicable Tier 3 rules.** Count
   words from extracted text (for example `pdftotext -f N -l N deck.pdf -`).
   Check for clipped, overlapping, or wrapped text, uneven margins, misaligned
   titles, weak contrast, displaced decoration, quantities split from units,
   leftover placeholders, footer collisions, and figure legibility at slide
   size.
4. **Check sequence, scope sync, and cross-format parity.** Run the Tier 2
   [Scope-sync check](#tier-2--story-spine-and-multi-deck-hygiene) even on a
   single-deck release after local edits so headline claims match current
   project records. Confirm background
   precedes questions, answers follow in order, terms are defined before use,
   titles align, chart labels match, Sources comes last, and values and limits
   match across every delivered format.
