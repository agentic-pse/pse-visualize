# Tutorials and executable notebooks

Use this reference for hands-on tutorials, executable notebooks, and their
cloud-notebook setup. Framework names below are examples; follow the project's
modeling framework.

## Teaching the model

**Zero-wrapper, real-framework pedagogy.** Start from the framework's standard entry
point, such as `m = ConcreteModel()` in a Pyomo or IDAES tutorial, and set up
the real unit models and property packages in live executable cells. Custom
facades and static code listings hide the steps a reader needs to reuse on
their own system.

**Standard walkthrough ladder.** Structure a flowsheet or process tutorial as
build → initialize → square solve → control sensitivity → simultaneous
optimization, so each rung starts from a state the reader has seen work. Build
unit by unit and add property and reaction models where each unit first needs
them. Source every numeric input and say whether each quantity is fixed or
variable, because a reader cannot adapt unexplained values or specifications.
Confirm zero degrees of freedom before a square solve and initialize unit by unit; route nonconverging or over-specified solves to `pse:diagnose` when installed (otherwise inspect residual equations and active variable bounds directly).

**Single-problem scope.** Each tutorial solves and optimizes one chosen system.
Put site or feedstock screening, solvent or material selection, and parameter
fitting in separate tutorials; each asks a different question and would bury
the walkthrough.

## Notebook readability

- **Compact calls.** Avoid formatter-expanded ladders of parentheses, with one
  argument or bracket per line; they push the model off the screen.

- **One concept per cell.** Split large cells so each output and error belongs
  to one idea.

- **Plain headings.** Keep code syntax out of section headings, which readers
  scan to find the engineering step.

- **Matched roadmap.** Number the roadmap one-to-one with the section headings
  so readers can tell where they are.

- **Setup before styling.** Keep plotting boilerplate out of the first cell, so
  the notebook opens with setup the reader needs to understand.

- **Clear process diagram.** Place the spotlight process flow diagram (PFD)
  flush left without an image title that repeats the heading, so it aligns with
  the prose it introduces instead of echoing the section title.

- **Clean rendered output.** Check mathematics in the viewers readers will use,
  following the [Quarto math delimiters](quarto-execution.md#responsibility)
  for shared sources. Suppress noisy native solver and C++ stderr at the
  narrowest scope, but keep warnings that affect results and show each solve's
  termination condition. Hiding noise must not hide a failed solve.

## Reproducible delivery

**Canonical script sync.** Generate or synchronize the tutorial notebook and
its figures from one canonical script, so their numbers and visuals match the
companion manuscript and deck. Hand-edited copies drift. Running the notebook
is an explicit model run; rendering it as a document follows the
[Quarto execution boundary](quarto-execution.md).

**Standalone HTML for team sharing.** Export saved notebook outputs without
re-executing cells, preserving the notebook's Markdown, code, and output
sequence. For native JupyterLab appearance, run:

```bash
jupyter nbconvert --to html --template lab --embed-images notebook.ipynb
```

When mathematics, widgets, or loaded assets require network access (such as
remote MathJax or CDN scripts), replace interactive displays with approved
static alternatives and render through the project's Quarto route with
`--to html --no-execute -M embed-resources:true -M html-math-method:mathml`.
Confirm that a copied HTML file opens on its own offline with the expected
figures, tables, equations, and claim limits. Share that file for reading
alongside a source link or the `.ipynb` file when requested; plain reference
hyperlinks may still point out to the web.

Deliver human-facing study, review, and defense-preparation guides that
contain equations the same way: offline HTML with rendered LaTeX math
(via MathML or Quarto), so readers never parse raw Markdown math.

**Cloud-notebook bootstrap.** Make the first cell set up a fresh runtime
without replacing or breaking the running kernel. On Google Colab:

1. Use `micromamba` to create a separate environment with pinned packages and
   the kernel's Python major and minor version, so compiled modules can load.
2. Name that environment's `site-packages` in a `.pth` file in the kernel's
   `site-packages`. Python reads `.pth` files at startup, so also call
   `site.addsitedir` for the current session.
3. Make the environment's solver executables findable by passing each solver's
   executable path directly or adding the environment's `bin` directory to
   `os.environ["PATH"]` (append when keeping the kernel's `python` first;
   note that prepending changes which `python` subprocesses resolve).
4. Check that imports and solver executables resolve to the intended versions;
   preinstalled packages take precedence over appended paths.

Avoid `condacolab`, which swaps the runtime's Python and restarts the kernel.
Do not override `PYTHONPATH` or `LD_LIBRARY_PATH`; either can make IPython and
its subprocesses load incompatible modules or libraries. Run all cells in a
fresh runtime before release, since a warm session can hide a missing step.

## Reader test

**Blind first-time-reader testing.** Before finalizing a new or redesigned
tutorial, have a reader who has seen none of its development work through it
from the first cell, using only what is delivered. Fix each stall, unexplained
value, and failed cell in the tutorial itself; authors cannot see what their
own memory supplies. For a companion manuscript, also use its
[fresh-reader test](manuscript-checkpoint.md#fresh-reader-test).
