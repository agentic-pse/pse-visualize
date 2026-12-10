---
name: latex
description: "Compile and check scientific LaTeX PDFs. Use when building a paper PDF, fixing manuscript layout or overfull boxes, or debugging LaTeX compilation. Route prose to write, slides to beamer, .qmd to quarto, and native figures to tikz."
metadata:
  pse-kind: "tool"
  pse-family: "visualize"
  pse-tags: "quarto-pipeline, latex-toolbox"
  pse-routing:
    direct: [rendering-guide]
    conditional: ["CONTRACT", latex-layout-and-qa, scientific-writing, manuscript-checkpoint, quarto-execution, latex-figures]
---

# LaTeX document workflow

Read [rendering-guide](../../references/visualize/rendering-guide.md).
Activate [latex-layout-and-qa](../../references/visualize/latex-layout-and-qa.md) for
package or engine defaults, document profiles, layout defects, and visual QA.

Inherit project and language decisions from [`CONTRACT.md`](../../kit/CONTRACT.md).

Activate [quarto-execution](../../references/visualize/quarto-execution.md) for a Quarto source and
[latex-figures](../../references/visualize/latex-figures.md) for TikZ, PGFPlots,
or figure lineage.

For manuscript creation or revision, use the manuscript writing and
source-organization protocol in [latex-layout-and-qa](../../references/visualize/latex-layout-and-qa.md#manuscript-writing-and-source-organization).
Route prose edits to `pse-visualize:write`.
For manuscript structure work, read the [writing principles](../../references/visualize/scientific-writing.md) in full.

For final manuscript review, use the [manuscript checkpoint](../../references/visualize/manuscript-checkpoint.md#final-manuscript-checkpoint).

Ask only choices the project record leaves open. Inspect the repository's
existing build route and use `pse-visualize:quarto`, `pse-visualize:beamer`,
or `pse-visualize:tikz` for their owned paths. Keep one
retained data authority and one interpretation. Apply [latex-layout-and-qa](../../references/visualize/latex-layout-and-qa.md) to every selected PDF and inspect
the complete output at intended size.

When the project records a `bibliography export:` line, check the
[bibliography snapshot](../../kit/CONTRACT.md#bibliography) (via `pse-sources:cite` when installed, or `submission_preflight.py`)
before delivering a PDF; release preflight runs it automatically.

For manuscript release completion, follow
[release build verification](../../references/visualize/rendering-guide.md#release-build-verification)
and run `python3 <plugin>/scripts/visualize/submission_preflight.py <submission-dir-or-tex>` (add `--double-blind` for anonymous venues) before journal or arXiv upload.
Report exact sources, build commands, visual QA outputs, and limitations, and return material output changes to `pse:review` when installed (otherwise report the unreviewed claim diff to the investigator).
