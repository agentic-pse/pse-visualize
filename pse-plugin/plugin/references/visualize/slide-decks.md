# Scientific slide decks

Use these defaults for Beamer, Quarto presentations, PowerPoint, one-slide
posters, and graphical abstracts. Follow
the deck section of the project's `STYLE.md` first, then this reference, then
any generic presentation guidance the host provides. The project theme sets
type sizes. Use generic PowerPoint palette, dark and light slide contrast,
visual motif, and guidance about avoiding title rules and color bars only when
neither a project theme nor a brand template exists. PowerPoint file
validation, font substitutions, and generators belong to whatever `.pptx`
tooling the host has installed; PSE requires none.

Use an existing project Beamer theme. Otherwise copy the [16:9 Moloch starter](../../assets/visualize/project/beamer/deck-header.tex) once into the project and maintain that copy.

Read the [standing editorial decisions](../workflow/manuscript-review.md#standing-editorial-decisions)
before editing and use the shared [reader-facing identifier check](../workflow/manuscript-review.md#reader-facing-identifiers)
and [editorial compliance check](../workflow/manuscript-review.md#editorial-compliance)
at handoff.

## Audience and story

**G1. Set the audience first.** Default to a capable engineer outside the
subtopic. Identify the intended use, such as a live talk or an offline read.
Define each unfamiliar concept on an earlier slide before relying on it. Use
the simplest correct wording and a professional tone.

**G2. Make the deck stand alone.** Put definitions, base cases, and claim
limits on the slides. Speaker notes are optional.

**G3. Keep the deck at the level of the main findings.** If there is a companion
paper, leave detailed treatment there and name it once at the end. The slides
still carry the reasoning the reader needs to follow the findings.

**G4. Open with background.** Explain why the question matters. Put the main
question and its sub-questions on one early slide, answer them in order, and
connect each slide to the preceding one.
Omit an opening summary or abstract slide. For live talks, allow roughly one
main slide per presentation minute unless the speaking plan calls for a
different pace.

**G5. Put only the title and author on the cover.**

**G6. Use a short topic or question as the slide title.** Omit the final full
stop. Put the answer or observed effect in the first body line and bold it.

**G7. One message per slide; add slides rather than cram.** When a slide
crowds, split it into more slides instead of shrinking type, tightening
spacing, or packing in a second message. A dense slide is not read in the time
it is shown, and a short extra slide costs the reader less than a crowded one.

## Text and layout

**G8. Write short bullets and bold key terms.** Left-align body text.

**G9. Use an advisory word budget.** Aim for about 60 words on a results slide
and 80 on other slides.

**G10. Keep type and spacing consistent.** Use one body size, with at most one
smaller line for conditions. Keep title size and position the same across
content slides. Fix crowding by cutting text or splitting the slide (G7).
Keep automatic shrink disabled.

A 16:9 Beamer page is 16 cm wide. To compare displayed text sizes with a
13.333-inch PowerPoint slide, multiply Beamer point sizes by about 2.117.
For example, 10 pt on the Beamer page displays at about the same relative size
as 20 pt on the PowerPoint slide. Use the actual canvas width for other page
sizes. For figure slots and their point sizes, follow [plotting](plotting.md#matplotlib-style-and-sizing).

**G11. Numbers belong in plots and tables, not slide prose.** Plot the
quantity or tabulate it (G12); keep values out of bullets and omit oversized
number callouts. A number in a sentence loses its units, comparison basis, and
neighbors, and competes with the figure that should carry it.

**G12. Use tables for numbers and results.** Use short cells, symbols where
clear, and only useful decimal places. Present ideas and questions as bullets.

**G13. No text-only results or analysis slides.** Every results or analysis
slide carries a plot, table, or diagram, with short text beside it; reserve
text-only slides for questions and definitions. Fill the available space and
keep text clear of diagrams. A finding stated without its evidence on the same
slide asks the audience to take it on trust.

**G14. Reuse one layout for each slide type.** Use a consistent diagram style
and chart-label style throughout the deck. For a repeated process diagram,
follow G21 and explain the steps in the order shown.

**G15. Choose visuals that explain the result.** Use photographs of real
objects or processes when a photo is called for. Choose the figure that makes
the conclusion easiest to see, and reuse the master figure under
[one master visual source](rendering-guide.md#one-master-visual-source) rather
than redrawing it for the slide.

**G16. Put sources and photo credits on one final Sources slide.**

**G17. Keep backup slides in a separate supporting deck.** Build the main
deck, the backup deck, and any per-chapter decks as separate PDFs. For a
multi-chapter talk such as a thesis defense, open each chapter with a divider
slide and carry the chapter name as a quiet footline label; keep `Chapter N:`
prefixes out of slide titles. Separate outputs let each be presented and
checked on its own, and title prefixes spend title width on navigation the
footline already shows.

**G18. Include conditions or caveats where omitting them would lead the reader
to draw a wrong conclusion.** Preserve required scientific limits.

**G19. Export PowerPoint only from a locked final version, and check that
file itself.** Iterate in the source format and export `.pptx` once the content
is locked, not on every draft. Render from the actual `.pptx` even when there is
also a companion PDF, and open it in PowerPoint when available: LibreOffice
substitutes font metrics and can hide text overflow that PowerPoint shows.
Repeated draft exports multiply files to check and drift from the source.

## Multi-step design talks

**G20. Narrow to one focal track at a decision gate.** When several candidates
compete, compare them once at an early decision slide, state the selection
basis, and carry only the selected track through the remaining units; move the
other tracks to backup. Parallel tracks on every slide multiply the comparisons
the audience must hold and bury the design that was chosen.

**G21. Show progress with a recurring checklist and highlighted PFD.** In a
multi-step design talk, repeat one checklist of the steps on the left with the
same process flow diagram on the right, highlighting the current step in both.
The repeated frame tells the audience where they are without a new layout to
read.

**G22. Lead with capability; bracket uncertain targets.** Headline what the
model or design does and where it holds. Keep discarded fits and third-party
measurement errors off headline slides; place them in backup or the companion
paper, and keep any caveat that changes the conclusion on the slide (G18). Show
an uncertain market price or cost target as low, medium, and high regimes with
the design placed against each, instead of a single-number pass/fail wall. One
uncertain threshold implies a verdict the price data do not support.

## Graphical abstracts and one-slide posters

**G23. Lead with the picture.** Build a graphical abstract or one-slide poster
from the master schematic or PFD plus one or two high-signal plots, all reused
under [one master visual source](rendering-guide.md#one-master-visual-source),
with short labels. Omit word-heavy boxes and long lists of species names. These
are read at thumbnail size in seconds, where text walls go unread.

## Deck check

Use the established [release build verification](rendering-guide.md#release-build-verification)
for build freshness, logs, and pins. For PDFs, use the
[LaTeX release sequence](latex-layout-and-qa.md#release-sequence) for geometry
and fonts. Apply the following checks to every delivery format.

1. **Render the delivered file to one image per slide.** For Beamer and Quarto
   PDFs, run [latex_visual_qa.py](../../scripts/visualize/latex_visual_qa.py) with `--profile beamer` to
   produce color and grayscale images and the overlap report. For PowerPoint,
   convert the delivered file to PDF (for example
   `soffice --headless --convert-to pdf deck.pptx`), run the same script on that
   PDF, and make grayscale copies. For Quarto revealjs, export to PDF first
   and check that it represents the delivered slides. This route is unverified.
2. **Inspect every slide at full size in color and grayscale.** Prefer a
   reader who did not write the slide. Use the contact sheet only for flow and
   consistency across slides.
3. **Check each slide against G6–G13, and G23 for a graphical abstract or
   poster.** Count the words from extracted
   text, for example with `pdftotext -f N -l N deck.pdf -`. Look for clipped,
   overlapping, or wrapped text, uneven gaps or margins, misalignment, weak
   contrast in text or graphics, displaced template decoration, split words
   or quantities separated from their units, leftover placeholders, and
   content colliding with the footer. Check figure legibility at slide size.
4. **Check the deck's sequence and consistency.** Confirm background precedes
   the questions, answers follow the questions in order, concepts are defined
   before use, titles line up, chart labels are consistent, and Sources comes
   last.
5. **Compare the delivered formats.** Confirm that each output passed the
   applicable checks and that values match across formats.
