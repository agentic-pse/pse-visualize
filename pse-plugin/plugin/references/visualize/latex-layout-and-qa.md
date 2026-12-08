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
| Citations | Venue BibTeX snapshot; otherwise `csquotes` + `biblatex` with Biber | Keep the committed snapshot at `docs/scientific/latex/references.bib` ([bibliography snapshot](../workflow/manuscript-review.md#bibliography-snapshot)). |
| Cross-references | `xurl`, then `hyperref`, `bookmark`, `cleveref` | Load in that order near the end of the preamble unless class-owned. |
| Figures and floats | `graphicx`, `xcolor`, `placeins` (`\FloatBarrier`) | Use `\FloatBarrier` at semantic boundaries instead of forcing `[H]`. |
| Process flowsheets | `pse:flowsheet` (Typst + CeTZ `process-symbols`) | Compile to vector PDF and embed via `graphicx`. Do not start new process flowsheets in `chemplants` or `chempid`. |
| Simple native schematics and PGFPlots | `pse:tikz` (`latex-figures.md`) | Core TikZ libraries: `arrows.meta`, `positioning`, `calc`, `fit`, `backgrounds`; `tikz-ext` (`ext.positioning-plus`, `ext.paths.ortho`), `tikzmark`; PGFPlots `groupplots`, `fillbetween`, `ternary`. Set explicit PGFPlots `compat`. |
| Data-rich plots | `pse:plot` (`plotting.md`) | Use Python/Matplotlib for dense fields, large data, heatmaps, and statistical plots; keep model execution out of TeX. |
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

TinyTeX with LuaLaTeX is the default profile; existing pdfLaTeX/XeLaTeX projects keep their configured engine. Verify TinyTeX with `scripts/visualize/check-latex-toolchain.sh` (install via `quarto install tinytex --update-path` if authorized). Check exact installed packages and manuals with `kpsewhich <file.sty>`, `tlmgr info <package>`, or `texdoc --list <package>`, and reproduce uncertain syntax in a minimal document rather than guessing options. Fallback build for an isolated LuaLaTeX source:

```bash
latexmk -lualatex -interaction=nonstopmode -halt-on-error main.tex
```

## Document profiles

Use one profile per rendered document, keeping shared notation, table, and figure sources independent of profile styling:

- **Author-controlled manuscript:** `scrartcl`, 11 pt, one-sided, one column (`DIV=calc`) so equations, process diagrams, multipanel figures, and tables retain readable width. Compact title block followed immediately by abstract and keywords; no table of contents or chapter title page; black body text with grayscale-safe accents; numbered sections and equations; quiet headers with visible page numbers; never imitate a named publisher masthead, volume, issue, or DOI. Place floats near first substantive discussion. See [writing principles](../workflow/scientific-writing.md#structure) for manuscript structure and [displays](../workflow/scientific-writing.md#shared-article-requirements).
- **Venue-controlled submission:** start from the publisher's class and template; load only permitted notation packages; remove draft packages (`lineno`, `todonotes`) unless required.
- **Report or thesis:** `scrreprt` with LuaLaTeX, `scrlayer-scrpage`, and optional `glossaries-extra`, `longtable`, `pdflscape`, or `subfiles` only when exercised.
- **Beamer deck:** 16:9 Moloch starter ([slide-decks](slide-decks.md)); let Beamer own geometry, lists, colors, captions, and hyperlinks; share notation macros, not the article preamble.
- **Quarto PDF or HTML:** follow [quarto-execution](quarto-execution.md) with execution disabled; put stable LaTeX headers in `include-in-header` with `pdf-engine: lualatex` and `keep-tex: true`, using a distinct Beamer header for slides.

## Manuscript writing and source organization

Treat mechanical correctness as the first check: no unresolved references, duplicate labels, or missing citation keys. Verify that statements do not depend on information outside the document ([methods reproducibility](../workflow/scientific-writing.md#methods-reproducibility), [scientific prose](../workflow/scientific-writing.md#scientific-prose)).

- **Keep one authoritative manuscript edition:** advertise one current entrypoint and build command; remove obsolete drafts from navigation/build scripts or mark them unmistakably historical; never let a writing checker silently exclude a still-advertised draft; reconcile legacy sections and READMEs against current claims.
- **Separate scientific correction from source reflow:** commit scientific corrections (identities, assumptions, methods, conditions, claims) before making a formatting-only commit that reflows prose to one sentence per line.
- **Drafting versus final review:** use [story-spine triggers](../workflow/manuscript-review.md#story-spine-read) during revisions and the [final manuscript checkpoint](../workflow/manuscript-review.md#final-manuscript-checkpoint) before submission or publication handoff.
- **Evidence selection:** present investigator-promoted results as one argument, sharing retained tables, figure sources, notation, and bibliography keys ([investigator promotion](../workflow/operating-model.md#continuation-and-investigator-promotion)).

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

Use `booktabs` rules without vertical or double rules. Put one value per cell, follow [article display principles](../workflow/scientific-writing.md#shared-article-requirements), and put each column's unit in its header. Align numbers with `siunitx` `S` columns (or right alignment) and consistent precision, retaining leading zeros. Give each discrete item one row on one line; use sub-headers for a different form or unit and a dash for an absent term, distinct from zero. Digits follow uncertainty ([uncertainty statements](../workflow/scientific-writing.md#equations-quantities-and-units)). Order rows by physical variable or magnitude. Put conventions and notes in the caption or `threeparttable` notes with compact source citations, and set reaction rows with a single `$\rightleftharpoons$` glyph. Inspect rendered rows for wrapping and columns for mixed units.

For accessible color, target at least 4.5:1 contrast for ordinary text and 3:1 for large text and essential marks; distinguish series by marker or line style in grayscale. For source table warnings, run `python3 <plugin>/scripts/visualize/latex_visual_qa.py --tex file.tex` (add `--warnings-as-errors` to fail on warnings); a copyable generator is at `assets/visualize/scientific_table.py`.

## Geometry rules

### Reserve label zones

- Place labels in named zones above, below, or beside the drawing — never across a pipe, stream, axis, or equipment symbol.
- Anchor labels to named nodes or explicit zone coordinates (`anchor=west` / `anchor=east` so text grows away from the drawing). Move explanatory prose to the caption.
- Add explicit bounding-box clearance when a caption or neighboring figure can approach the lowest node:

```latex
\path ([yshift=-4mm]current bounding box.south) node[inner sep=0] {};
```

### Route connectors as a separate layer

- Choose start and end anchors before drawing connectors; route around node interiors and label zones.
- Draw background regions first or on a background layer, and draw connectors before foreground nodes when paths might cross node text.
- Treat a crossing as intentional only when it has named meaning (mark or bridge it); otherwise reroute. Prefer named nodes and relative placement over one-width coordinates.

### Prefer one semantic demonstration per panel

- Give independent concepts separate subfigures, panels, or table cells with their own `tikzpicture` coordinate systems; within one focused panel, put independent examples on separate rows.
- Keep visible gutters between cells and fitted backgrounds (shared borders collapse after Beamer scaling).
- Name each fitted background node built from a `local bounding box` around the complete panel content (including path extrema, control points, arrows, and stroke width) and place its caption relative to `.south` with at least 3 mm clearance:

```latex
\begin{tikzpicture}
  \begin{scope}[local bounding box=panel-content]
    % Named nodes and paths for one semantic demonstration.
  \end{scope}
  \begin{scope}[on background layer]
    \node[pse panel frame,fit=(panel-content)] (panel-frame) {};
  \end{scope}
  \node[pse panel caption,below=4mm of panel-frame.south]
    {Panel caption};
\end{tikzpicture}
```

### Design for the smallest output profile

Size a shared figure for the narrower of its article and Beamer placements first. `adjustbox` or `\resizebox` may enforce an outer limit, but scaling is not a repair for crowded geometry. Measure minimum clearance in the final PDF after scaling.

### Keep overlays bounded

`tikzmark` overlays require unique names, `remember picture,overlay`, and enough passes to stabilize. Route annotations toward the page interior and inspect the assembled page.

## Release sequence

Run these gates in order; a later gate does not excuse an earlier failure:

1. **Source:** inspect node anchors, label zones, connector order, explicit dimensions, data paths, and smallest profile width.
2. **Build and logs:** render selected targets following [release build verification](rendering-guide.md#release-build-verification). Inspect generated `.tex` when Pandoc or class behavior is uncertain; reject font substitutions. Because `latexmk` exits 0 with undefined citations or references, require `rg -n 'Citation.*undefined|There were undefined references' <build>.log` to print nothing on the final log.
3. **Fonts:** require `pdffonts <pdf> | grep -c 'Type 3'` to report 0. Attribute any Type 3 font to its source (including embedded figures) and fix it before release.
4. **Automated visual QA:** run `scripts/visualize/latex_visual_qa.py` on each final PDF (uses Poppler `pdffonts`/`pdftotext`/`pdftoppm` and MuPDF `mutool`; `montage` only for `--contact-sheet`). It checks text-to-text and text-to-vector geometry (stroked paths, ignoring fills), renders color and grayscale pages, and writes `report.json`. Seeded fixtures live in `tests/fixtures/latex-visual-qa/`.
5. **Manual visual QA:** inspect every rendered page at full size in color and grayscale (use contact sheets for document flow only). Check text clearance, hierarchy, contrast, clipping, and scientific meaning.
6. **Disposition:** classify scientific logic as `exact`, `schematic`, `needs-source`, or `failed`, and layout as `keep`, `simplify`, `split`, or `reject`. Rebuild and repeat affected gates after corrections.

```bash
python3 scripts/visualize/latex_visual_qa.py builds/article.pdf \
  --profile article --output-dir builds/visual-qa/article --contact-sheet
python3 scripts/visualize/latex_visual_qa.py builds/deck.pdf \
  --profile beamer --output-dir builds/visual-qa/deck --contact-sheet
```

Use `--profile standalone` for an isolated figure.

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
