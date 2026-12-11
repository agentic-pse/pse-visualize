# House LaTeX standard, layout, and visual QA

Use this reference whenever PSE creates, configures, compiles, revises, or reviews a LaTeX manuscript, Quarto PDF, Beamer deck, TikZ diagram, or PGFPlots figure. Compilation proves TeX accepted the source; visual and log QA proves the page communicates clearly.

## Selected defaults

Follow a publisher or university venue template wherever it specifies class, fonts, geometry, captions, or bibliography. Otherwise use PSE's house LuaLaTeX standard. Load a package or library only when the document exercises it, and keep one owner per capability.

| Capability | House default | Notes and boundaries |
| --- | --- | --- |
| Engine and fonts | LuaLaTeX + `latexmk`, `fontspec`, `unicode-math`, `microtype` | Use `\symbf` for bold math. Under pdfLaTeX when required by a venue, omit `fontspec`/`unicode-math` and use Type 1 fonts (`lmodern` or `cm-super`). |
| Author-controlled class | KOMA-Script `scrartcl` or `scrreprt` | Let KOMA-Script (`typearea`, `scrlayer-scrpage`) own headings, margins, and page furniture; omit `geometry` and `fancyhdr`. |
| Mathematics | `mathtools`, `derivative` | Add `amsthm`/`thmtools` or `nicematrix` only when needed. |
| Quantities and units | `siunitx` | One notation for values, units, uncertainty, ranges, and aligned numeric columns. No manual unit typography. |
| Chemical formulas | `mhchem` (`\ce{}`) | Use `chemmacros` only when its wider chemistry model is required; keep one syntax. |
| Tables | `booktabs`, `siunitx`, `threeparttable` | Add `longtable`, `pdflscape`, or `tabularray` only when required; never mix competing table stacks. |
| Citations | Venue BibTeX snapshot; otherwise `csquotes` + `biblatex` with Biber | Keep the committed snapshot at `docs/pse/latex/references.bib` ([bibliography snapshot](../../kit/CONTRACT.md#bibliography)). |
| Cross-references | `xurl`, then `hyperref`, `bookmark`, `cleveref` | Load in that order near the end of the preamble unless class-owned. |
| Figures and floats | `graphicx`, `xcolor`, `placeins` (`\FloatBarrier`) | Use `\FloatBarrier` at semantic boundaries instead of forcing `[H]`. |
| Process flowsheets | `pse-visualize:flowsheet` (Typst + CeTZ `process-symbols`) | Compile to vector PDF and embed via `graphicx`. Do not start new process flowsheets in `chemplants` or `chempid`. |
| Simple native schematics and PGFPlots | `pse-visualize:tikz` (`latex-figures.md`) | Core TikZ libraries: `arrows.meta`, `positioning`, `calc`, `fit`, `backgrounds`; `tikz-ext` (`ext.positioning-plus`, `ext.paths.ortho`), `tikzmark`; PGFPlots `groupplots`, `fillbetween`, `ternary`. Set explicit PGFPlots `compat`. |
| Data-rich plots | `pse-visualize:plot` (`plotting.md`) | Use Python/Matplotlib for dense fields, large data, heatmaps, and statistical plots; keep model execution out of TeX. |
| Acronyms, code, diffs | `glossaries-extra`; Quarto highlighting or `listings`; Git + `latexdiff` | Load optional packages (`subcaption`, `algorithmicx`, `lineno`, `appendixnumberbeamer`) only when exercised. |

For T1 venue classes under any engine, set Latin Modern sans and typewriter immediately after `\documentclass` to prevent bitmap fallback:

```latex
\renewcommand{\sfdefault}{lmss}
\renewcommand{\ttdefault}{lmtt}
```

### Standard LuaLaTeX load order

```latex
% Engine and mathematics
\usepackage{fontspec}
\usepackage{mathtools}
\usepackage{unicode-math}
\usepackage{microtype}

% Scientific notation
\usepackage{siunitx}
\usepackage[version=4]{mhchem}

% Figures and tables
\usepackage{graphicx}
\usepackage{xcolor}
\usepackage{booktabs}
\usepackage{threeparttable}

% Language and URLs (add biblatex after csquotes when author-controlled)
\usepackage{csquotes}
\usepackage{xurl}

% Near the end, in this order
\usepackage[hidelinks]{hyperref}
\usepackage{bookmark}
\usepackage[nameinlink,noabbrev]{cleveref}
```

### Toolchain preflight and package lookup

TinyTeX with LuaLaTeX is the default profile; existing pdfLaTeX/XeLaTeX projects keep their configured engine. Verify the house TeX toolchain with `python3 <plugin>/scripts/visualize/check_readiness.py --latex-toolchain` (install TinyTeX via `quarto install tinytex --update-path` if authorized). Check exact installed packages and manuals with `kpsewhich <file.sty>`, `tlmgr info <package>`, or `texdoc --list <package>`, and reproduce uncertain syntax in a minimal document rather than guessing options. Fallback build for an isolated LuaLaTeX source:

```bash
latexmk -lualatex -interaction=nonstopmode -halt-on-error main.tex
```

## Document profiles

Use one profile per rendered document, keeping shared notation, table, and figure sources independent of profile styling:

- **Author-controlled manuscript:** `scrartcl`, 11 pt, one-sided, one column (`DIV=calc`) so equations, process diagrams, multipanel figures, and tables retain readable width. Compact title block followed immediately by abstract and keywords; no table of contents or chapter title page; black body text with grayscale-safe accents; numbered sections and equations; quiet headers with visible page numbers; never imitate a named publisher masthead, volume, issue, or DOI. Place floats near first substantive discussion. See [writing principles](scientific-writing.md#structure) for manuscript structure and [displays](scientific-writing.md#shared-article-requirements).
- **Venue-controlled submission:** start from the publisher's class and template; load only permitted notation packages; remove draft packages (`lineno`, `todonotes`) unless required.
- **Report or thesis:** `scrreprt` with LuaLaTeX, `scrlayer-scrpage`, and optional `glossaries-extra`, `longtable`, `pdflscape`, or `subfiles` only when exercised.
- **Beamer deck:** 16:9 Moloch starter ([slide-decks](slide-decks.md)); let Beamer own geometry, lists, colors, captions, and hyperlinks; share notation macros, not the article preamble.
- **Quarto PDF or HTML:** follow [quarto-execution](quarto-execution.md) with execution disabled; put stable LaTeX headers in `include-in-header` with `pdf-engine: lualatex` and `keep-tex: true`, using a distinct Beamer header for slides.

## Manuscript writing and source organization

Treat mechanical correctness as the first check: no unresolved references, duplicate labels, or missing citation keys. Verify that statements do not depend on information outside the document ([methods reproducibility](scientific-writing.md#methods-reproducibility), [scientific prose](scientific-writing.md#scientific-prose)).

- **Keep one authoritative manuscript edition:** advertise one current entrypoint and build command; remove obsolete drafts from navigation/build scripts or mark them unmistakably historical; never let a writing checker silently exclude a still-advertised draft; reconcile legacy sections and READMEs against current claims.
- **Separate scientific correction from source reflow:** commit scientific corrections (identities, assumptions, methods, conditions, claims) before making a formatting-only commit that reflows prose to one sentence per line.
- **Drafting versus final review:** use [story-spine triggers](manuscript-review.md#story-spine-read) during revisions and the [final manuscript checkpoint](manuscript-checkpoint.md#final-manuscript-checkpoint) before submission or publication handoff.
- **Multi-repository collections:** follow [one home for prose, pinned exports from research repositories](scientific-writing.md#skeletons-by-paper-type).
- **Evidence selection:** present investigator-promoted results as one argument, sharing retained tables, figure sources, notation, and bibliography keys ([analysis authority](../../kit/CONTRACT.md#analysis-authority)).

### Make paragraphs and sentences inspectable

Use source layout to make prose reviewable without adding rendered structure:

1. Put one complete sentence on each physical source line.
2. Keep blank lines as paragraph boundaries.
3. Add one stable comment identifier before each paragraph, such as `% P:introduction-05`.
4. Derive sentence identifiers from paragraph ID plus sentence order; never store a second sentence map in the source or use `\paragraph{}` / wrapper macros for tracking.
5. Write any cohesion report under `builds/`.

```latex
% P:introduction-05
Reported batch extraction percentages do not define a process model for this solvent.
Lithium and sodium partition between two nonideal liquids while the extractants compete for finite inventory.
The reactive liquid-liquid-equilibrium calculation resolves those coupled effects.
```

## Scientific tables

Use `booktabs` rules without vertical or double rules. Put one value per cell, follow [article display principles](scientific-writing.md#shared-article-requirements), and put each column's unit in its header. Align numbers with `siunitx` `S` columns (or right alignment) and consistent precision, retaining leading zeros. Give each discrete item one row on one line; use sub-headers for a different form or unit and a dash for an absent term, distinct from zero. Digits follow uncertainty ([uncertainty statements](scientific-writing.md#equations-quantities-and-units)). Order rows by physical variable or magnitude. Put conventions and notes in the caption or `threeparttable` notes with compact source citations, and set reaction rows with a single `$\rightleftharpoons$` glyph. Inspect rendered rows for wrapping and columns for mixed units.

- **Like-with-like comparison tables:** compare sources or models in one column per metric, such as one deviation column, with one row per source. Add a per-source `Fitted` column stating whether those data entered the fit, bold the values for this work's model, and move regimes outside the model's stated range to the supplement. Readers compare down a single column, and mixing fitted with predicted or out-of-range rows makes agreement look better than it is.
- **Species-as-rows parameter tables:** give each species one row and each parameter an aligned column. Put single-component parameters and binary interaction parameters in separate tables, and list non-ionic species above ionic species under sub-headers. A reader looks up a species by row and compares a parameter down its column.
- **Lettered table footnotes:** put each note on its own indented line in `threeparttable` notes, keyed by a superscript letter (a, b, c) at the cell or header it qualifies, instead of a prose block beneath the table. Keyed notes tie each qualification to the value it changes.

For accessible color, target at least 4.5:1 contrast for ordinary text and 3:1 for large text and essential marks; distinguish series by marker or line style in grayscale. For source table warnings, run `python3 <plugin>/scripts/visualize/latex_visual_qa.py --tex file.tex` (add `--warnings-as-errors` to fail on warnings); a copyable generator is at `assets/visualize/scientific_table.py`.

## Release sequence

Run these gates in order; a later gate does not excuse an earlier failure:

1. **Source:** inspect node anchors, label zones, connector order, explicit dimensions, data paths, and smallest profile width against the [TikZ geometry rules](latex-figures.md#geometry-rules).
2. **Build and logs:** render selected targets following [release build verification](rendering-guide.md#release-build-verification). Inspect generated `.tex` when Pandoc or class behavior is uncertain; reject font substitutions. Because `latexmk` exits 0 with undefined citations or references, require `rg -n 'Citation.*undefined|There were undefined references' <build>.log` to print nothing on the final log.
3. **Fonts:** require `pdffonts <pdf> | grep -c 'Type 3'` to report 0. Attribute any Type 3 font to its source (including embedded figures) and fix it before release.
4. **Automated visual QA:** run `scripts/visualize/latex_visual_qa.py` on each final PDF (uses Poppler `pdffonts`/`pdftotext`/`pdftoppm` and MuPDF `mutool`; `montage` only for `--contact-sheet`). It checks text-to-text and text-to-vector geometry (stroked paths, ignoring fills; OpenType ligature glyphs such as `fi` and `ffl` are read as one word, not an overlap), renders color and grayscale pages, and writes `report.json`. Seeded fixtures live in `tests/fixtures/latex-visual-qa/`.
5. **Manual visual QA:** inspect every rendered page at full size in color and grayscale (use contact sheets for document flow only). Check text clearance, hierarchy, contrast, clipping, and scientific meaning.
6. **Disposition:** classify scientific logic as `exact`, `schematic`, `needs-source`, or `failed`, and layout as `keep`, `simplify`, `split`, or `reject`. Rebuild and repeat affected gates after corrections.

```bash
python3 scripts/visualize/latex_visual_qa.py builds/article.pdf \
  --profile article --output-dir builds/visual-qa/article --contact-sheet
python3 scripts/visualize/latex_visual_qa.py builds/deck.pdf \
  --profile beamer --output-dir builds/visual-qa/deck --contact-sheet
```

Use `--profile standalone` for an isolated figure and `--profile touying` for a
Typst + Touying 16:9 deck (canvas-calibrated font floors and header-banner
recognition; see [typst-touying-guide](typst-touying-guide.md#overflow-guards-telemetry-and-build-checks)).

## Diagnostic switches

Remove temporary diagnostic switches before release:

| Diagnostic | Reveals |
| --- | --- |
| `\overfullrule=5pt` | Boxes extending beyond the text block |
| `\usepackage{showframe}` | Page and text-area boundaries |
| `\draw[help lines] ...` | TikZ coordinates and spacing |
| `local bounding box=<name>` + temporary frame | Complete path and node extent owned by one panel |
| `\draw[red] (current bounding box.south west) rectangle (current bounding box.north east);` | Actual figure bounding box |
| `draft` graphics mode | Missing or unexpectedly sized external graphics |

## Frequent failure classes

| Symptom | Common cause | Preferred correction |
| --- | --- | --- |
| Text crosses an arrow or pipe | Label placed near equipment rather than a reserved zone | Move label to a named zone anchored away from the path |
| Caption touches drawing | Lowest node or overlay omitted from bounding box | Add source-level clearance and rebuild both profiles |
| Unrelated examples cross | Concepts share one coordinate system | Use one semantic demonstration per panel |
| Works in article, fails in Beamer | Geometry designed only at article width | Design at the smaller profile and keep shared source |
| Heading separated from figure | Float crossed a semantic boundary | Add `\FloatBarrier` after the figure group; avoid `[H]` |
| Unreadable text | Whole-picture scaling hid an oversized layout | Reduce geometry or label text at the source |
| Overlay shifts between runs | Auxiliary positions not stabilized or colliding marks | Use unique marks and compile enough passes |
| Blank plot | Data outside limits or wrong handler direction | Check retained values, handler orientation, and axis limits |
| Missing-package warning repeats | Quarto auto-install masks a TeX error | Disable `latex-auto-install` and read the first TeX error |

## Completion criterion

Manuscript and deck releases pass [release build verification](rendering-guide.md#release-build-verification). Automated visual QA records completed text, vector, and raster checks with no errors; every page has been inspected at full size in color and grayscale; the recorded disposition is not `unreviewed`; and no unintended overlap, clipping, ambiguous connector, blank plot, unreadable label, or unsupported scientific implication remains.

## ETD and PDF accessibility (optional)

Apply when a university electronic thesis or dissertation (ETD) office, funder,
or publisher requires an accessible PDF, because an untagged PDF or an image
without a text alternative is unreadable to a screen reader and is returned
for revision.

- **Tagged PDF:** enable the LaTeX kernel's tagging with `\DocumentMetadata`
  before `\documentclass`, using the keys the installed LaTeX release documents
  for the required standard; set the document title and language; and confirm
  tags with the office's checker or `pdfinfo` reporting `Tagged: yes`.
- **Figure alternative text:** give every informative figure a short text
  alternative stating what it shows (the `alt` key of `\includegraphics` under
  tagging), and mark purely decorative graphics as artifacts.
- **Contrast:** keep text and essential graphical marks at a contrast ratio of
  at least 4.5:1 against their background (3:1 for large text); the
  automated grayscale check uses 3:1, so confirm 4.5:1 separately.
- **Reading order and links:** check that headings, captions, and table header
  rows follow the logical order and that link text names its destination.
