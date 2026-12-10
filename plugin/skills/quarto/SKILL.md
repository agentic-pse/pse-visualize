---
name: quarto
description: "Render one Quarto (.qmd) source to project-selected HTML, PDF, or presentation views without rerunning the model. Use when asked to \"render this Quarto document\", or when quarto render fails. Raw LaTeX documents go to latex; Beamer slides to beamer."
metadata:
  pse-kind: "tool"
  pse-family: "visualize"
  pse-tags: "quarto-pipeline"
  pse-routing:
    direct: [rendering-guide, quarto-execution]
    conditional: [story-gate, latex-layout-and-qa, scientific-writing, latex-figures, slide-decks, tutorials-and-notebooks]
---

# Quarto document manager

Read first: [rendering-guide](../../references/visualize/rendering-guide.md), [quarto-execution](../../references/visualize/quarto-execution.md).

Inherit core scientific, project, and
language decisions.

Activate [latex-layout-and-qa](../../references/visualize/latex-layout-and-qa.md) for PDF or article outputs.
For article displays and captions, use the [writing principles](../../references/visualize/scientific-writing.md#shared-article-requirements).
Activate [latex-figures](../../references/visualize/latex-figures.md) for shared figures.
Activate [tutorials-and-notebooks](../../references/visualize/tutorials-and-notebooks.md) for tutorials and executable notebooks.

Inspect the existing project, profiles, source, includes, filters, output
paths, and render command. Keep shared scientific content in one source.
Use the project's existing render command with document execution disabled.
The plugin's `assets/visualize/project/quarto/render.sh` renders HTML by default.
Pass `--to pdf` for a configured PDF view. Verify the selected outputs from
the populated sources.

For presentation views, follow [slide-decks](../../references/visualize/slide-decks.md) for deck defaults and the delivery check. When authoring a new presentation view or structurally revising one, apply the [Story and Structure Gate](../../references/visualize/story-gate.md#story-and-structure-gate) first; render-only invocations skip it and render directly without executing the model.
For a selected `.pptx` presentation view, build with the project's own route (including its reference deck and finishing scripts when configured) and inspect and validate the rendered file as [slide-decks](../../references/visualize/slide-decks.md) describes, with whatever `.pptx` tooling the host has.

Render each selected format from the same source revision and compare values,
conditions, uncertainty, interpretation, limitations, citations, and figure
sources. For manuscript/deck releases, follow
[release build verification](../../references/visualize/rendering-guide.md#release-build-verification);
TeX diagnostics apply only to TeX outputs, not HTML-only previews.
Material output changes return to `pse:review` when installed (otherwise report the unreviewed claim diff to the investigator).
