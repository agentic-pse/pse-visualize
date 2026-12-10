# Agentic PSE Visualize (`pse-visualize`)

*Scientific figures, ISO 10628 flowsheets, manuscripts, prose inspection, and LaTeX, Quarto, Beamer, and Touying rendering for process systems engineering*

`pse-visualize` equips any coding agent with publication-grade visualization,
scientific writing, prose inspection, and compiled-document visual QA:

1. **Scientific figures, schematics, and flowsheets (`figures` pack):**
   Matplotlib plots (`pse.mplstyle`), native TikZ and PGFPlots figures, and
   ISO 10628 process flowsheets and unit-model diagrams in Typst and CeTZ using
   the bundled `process-symbols` symbol library.
2. **Manuscripts, prose checks, and rendering (`documents` pack):** scientific
   manuscript drafting and referee responses (`pse-visualize:write`), read-only
   prose and story inspection (`pse-visualize:prose`), LaTeX compilation and
   visual layout QA (`pse-visualize:latex`), and single-source Quarto views
   (`pse-visualize:quarto`).
3. **Talks and posters (`slides` pack):** Beamer PDF presentations
   (`pse-visualize:beamer`) and Typst Touying decks and conference posters
   (`pse-visualize:touying`) with frame-by-frame overflow checks.
4. **Companion plugins (when installed):** core `pse` supplies project setup,
   analysis-authority verification, modeling, and scientific claim review
   (`pse:setup`, `pse:analyze`, `pse:review` when installed); `pse-sources`
   supplies bibliography verification, Zotero evidence, and figure digitization
   (`pse-sources:cite`, `pse-sources:zotero`, `pse-sources:digitize` when installed).

The ISO 10628 `process-symbols` gallery lives at `assets/visualize/process-symbols/gallery.png` when `flowsheet` or `touying` is installed.

## Install

### Claude Code

```bash
claude plugin marketplace add https://github.com/agentic-pse/pse-visualize.git
claude plugin install pse-visualize@pse-visualize
```

### Codex

```bash
codex plugin marketplace add https://github.com/agentic-pse/pse-visualize.git
codex plugin add pse-visualize@pse-visualize
```

### Antigravity

```bash
git clone https://github.com/agentic-pse/pse-visualize.git
agy plugin install ./pse-visualize/plugin
```

### Any Agent / IDE (`SKILL.md` + `AGENTS.md`)

Clone the repository and run the root `install.py` helper (Python 3.11+
standard library only; `py install.py` on native Windows; `./install.sh`
forwards to it):

```bash
git clone https://github.com/agentic-pse/pse-visualize.git
cd pse-visualize
python3 install.py --target ~/.local/share/pse-visualize
python3 install.py --list-packs
python3 install.py --layout flat --target ~/.claude/skills --packs figures,documents,slides
```

The `flat` layout writes one `pse-visualize-<skill>/` folder per selected skill
plus `pse-visualize-shared/` into a skills root; `figures` is always installed,
and `process-symbols` is copied only when `flowsheet` or `touying` is selected.

### Feature packs

The 9 skills form three packs, owned by `packs.json`:

| Pack | Skills |
|---|---|
| `figures` (always on) | `plot`, `tikz`, `flowsheet` |
| `documents` | `write`, `prose`, `latex`, `quarto` |
| `slides` | `beamer`, `touying` |

## Check your machine

Run this from the installed plugin root (the directory with `skills/` and `scripts/`):

```bash
python3 scripts/visualize/check_readiness.py
```

In a source checkout, run it from `plugin/`.

| Category | External tools | What you can do |
|---|---|---|
| Core | Git and Python ≥ 3.11 | `pse-visualize:write`, `pse-visualize:prose`, `kit/check_prose.py`, and `submission_preflight.py` |
| Python plotting | Matplotlib | `pse-visualize:plot` with `assets/visualize/matplotlib/pse.mplstyle` |
| LaTeX & Beamer | TeX engine + PyMuPDF (`fitz`) or `pdftoppm`/`mutool` | `pse-visualize:latex`, `pse-visualize:tikz`, `pse-visualize:beamer`, and `latex_visual_qa.py` |
| Typst flowsheets & Touying | Typst (or auto-provisioned pinned binary) + PyMuPDF or `pdftoppm` | `pse-visualize:flowsheet` and `pse-visualize:touying` |
| Quarto views | Quarto CLI | `pse-visualize:quarto` |

## Standalone checks (zero external services required)

Run these directly from the plugin root:

- `python3 kit/check_prose.py --claims paper.tex` — checks banned terminology,
  project glossary rules, reader-facing internal identifiers, numeric density,
  and, with `--claims`, unanchored prose paragraphs.
- `python3 scripts/visualize/latex_visual_qa.py paper.pdf` — renders compiled
  PDF pages and inspects overfull rules, margin violations, clipped floats, and
  Type 3 bitmap fonts.
- `python3 scripts/visualize/submission_preflight.py paper.tex` — checks figure
  assets, cross-references, Type 3 fonts, bibliography freshness, and final
  submission blockers before packaging.

See the [story and structure gate](references/visualize/story-gate.md),
[scientific writing rules](references/visualize/scientific-writing.md),
[manuscript review and checkpoints](references/visualize/manuscript-review.md),
and the [cross-plugin shared agreement](kit/CONTRACT.md).
