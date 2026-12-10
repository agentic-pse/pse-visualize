# Quarto chemical-engineering rendering fixture

`tests/integration/test_rendering.py` renders this Quarto project through the
PSE wrapper in a temporary copy: one KOMA-Script article (`article.qmd`, with
`appendices/supported-tools.qmd`) and one 16:9 Moloch Beamer deck (`deck.qmd`),
both through LuaLaTeX with document code disabled. The test skips when Quarto,
LuaLaTeX, or a required LaTeX package is unavailable.

Render by hand from this folder with:

```bash
../../../plugin/assets/visualize/project/quarto/render.sh article.qmd --to pdf
../../../plugin/assets/visualize/project/quarto/render.sh deck.qmd --to beamer
```

Output goes to the ignored `builds/` folder.

## Source map

- `tex/`: distinct article and Beamer headers; do not inject the article
  header into Beamer.
- `theme/`: restrained Moloch customization.
- `figures/`: shared document-native TikZ and PGFPlots sources.
- `data/`: small illustrative tables read by PGFPlots and table tools.
- `software-references.bib`: software and manual references not owned by Zotero.

House LaTeX, layout QA, and package guidance lives in
[latex-layout-and-qa.md](../../../plugin/references/visualize/latex-layout-and-qa.md);
read [quarto-execution.md](../../../plugin/references/visualize/quarto-execution.md)
before adding executable Python. All engineering numbers are illustrative and
are not validation data.
