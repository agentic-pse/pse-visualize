# Rendering guide

## Working draft

Use this section for routine drafts, local fixes, and standalone figures.
Activate [Manuscript and deck release checks](#manuscript-and-deck-release-checks)
only when the investigator requests or expects a current, ready-to-use handoff.

Build drafts with the project's established build route and retained inputs,
without running scientific models, mutating retained results, or judging claim
support. Check the affected composed output, report the actual renderer, source
paths, outputs, warnings, and partial coverage, and label partial previews as
partial. A missing renderer is a specific capability error with the setup step
needed to resolve it. A draft that needs layout diagnosis may load the relevant
section of [latex-layout-and-qa](latex-layout-and-qa.md) without running full
release verification.

### Plotting and figure basics

For standalone CSV or exploratory plots, stop after this section and follow
[plotting](plotting.md). Activate the release checks below only for manuscript
or slide-deck deliverables and their associated figures.

### One master visual source

The manuscript, slide deck, tutorial, poster, and graphical abstract reuse one
master source for each process flow diagram and plot, rendered at each
placement's size; a compact variant comes from that same source. Never draw a
simplified box diagram or replot the values by hand as a fallback. Parallel
copies drift in labels, units, and values, and readers who meet the work in two
formats then see two different processes or results. Sharing the master source means sharing the retained data, generation script,
and style; never paste a dense, print-styled manuscript figure onto a slide
when the talk's audience and canvas call for a simplified, deck-styled view.

## Manuscript and deck release checks

For manuscript/deck sources and associated figures, follow the
[standing editorial decision protocol](manuscript-review.md#standing-editorial-decisions)
before editing and at handoff; build-only invocations read applicable decisions
without inventing or rewriting them.

### Release build verification

A release is a manuscript/deck and its configured companions handed back as
current or ready for use, not a software tag. Label requested partial previews
as partial; do not expand them into releases. Preserve project engines, classes,
bibliography processors and build routes. Rendering does not authorize scientific
calculations, toolchain replacement or pin repairs.

1. **List outputs.** Read repository instructions, build configuration/entry
   points and available document pins. List sources, formats, final paths and
   companion parts/supplements. Account for every configured output and map each
   relevant pin, reporting stale/unmapped pins. Pins cannot override configuration
   or add unrelated documents. A one-output wrapper proves only that member;
   report omissions, use other established commands where authorized, and ask
   for a decision on ambiguous membership.
2. **Build.** Inspect imports and presentation preparation for model execution
   before using the established route with retained inputs. Capture command,
   working directory, actual renderer/TeX engine and version, class and bibliography
   processor. Stabilize cross-document references by the project's procedure.
   Keep final logs through verification and recording, before optional cleanup.
3. **Check freshness.** Require every output to be nonempty and strictly newer
   than its actual inputs: included/imported text, bibliography, local styles,
   classes/configuration, figures/tables and their retained preparation inputs.
   Reuse project checks; fill coverage gaps from configuration and dependency
   records such as `.fls`, excluding generated auxiliaries/outputs. Root-source
   checks or repository-wide timestamp sweeps are insufficient. Missing/incomplete
   dependencies, equal/coarse timestamps or clock inconsistencies leave freshness
   unverified. Never touch files to pass; hashes do not replace freshness evidence.
4. **Read final diagnostics.** Reject build errors, unresolved citations/references
   and remaining rerun requests in each output's final TeX, bibliography and
   applicable Quarto diagnostics, not obsolete first-pass warnings. Missing final
   diagnostics are unverified. Fix every overfull horizontal/vertical box or
   record its exact log/source/page locator and specific visual justification;
   no blanket ignores or point-size allowances. Apply the
   [font and visual checks](latex-layout-and-qa.md#release-sequence).
   Before journal or arXiv upload, run
   `python3 <plugin>/scripts/visualize/submission_preflight.py <submission-dir-or-tex>`
   (pass `--double-blind` for anonymous review) to catch missing `.bbl` files,
   case-mismatched or absolute include paths, stray editorial or scratch files,
   unresolved private markers, anonymization leaks, oversized bundles, and
   macros a complete document uses but defines nowhere (a missed `\newcommand`
   fails here in seconds rather than at the end of a long build).
   For `.pptx` outputs, validate the file, generate slide thumbnails, and inspect slides at full size (using a `.pptx` inspection skill or LibreOffice and Poppler conversion when available).
5. **Check pins.** Discover the host's document-pin listing capability when the
   host provides one and inspect resolved paths, existence, and checkout. A
   worktree PDF cannot validate a main-checkout pin. Each document pin must
   resolve to a verified output; copies need matching hashes and freshness
   evidence. Report exact pins/paths for missing, obsolete, wrong-checkout, or
   differing files. Elsewhere use the host equivalent or existing inventory.
   Record no pins or unavailable access honestly; a known relevant pin left
   unchecked makes verification incomplete.
6. **Keep one build record.** Extend the existing record or place Markdown beside
   final outputs in the established build directory. Include build time, source
   commit/dirty state and changed/untracked input identities, command/directory,
   output paths/hashes, freshness evidence, final logs/results, overfull explanations,
   visual evidence and pin results. Identify bibliography and retained data by
   paths/hashes or a hashed immutable inventory. Link provenance rather than copy
   result tables: record the scientific engine version/source commit/wheel hash
   from retained-result provenance, separately from TeX and never from the installed
   environment. Where one wheel is required, trace all calculated material to it;
   mixed/missing identities remain unresolved, without relabeling or recalculation.
   Give reasons for non-applicable inputs. Unresolved checks mean failed/partial,
   never release success.

Minimal record shape (replace placeholders with evidence):

```text
Status: <verified | partial | failed>; built: <UTC time>
Source: <commit>; dirty inputs: <none | paths + hashes>
Build: <cwd>; <command>; renderer/TeX: <version>; class: <class>; bibliography: <processor>
Outputs: <each path + hash>; freshness: <dependency inventory + check evidence>
Inputs: <bibliography/data paths + hashes | hashed immutable inventory | N/A + reason>
Science: <retained provenance link: engine version, commit, wheel hash | N/A + reason>
QA: <final log paths/results>; overfull: <none | locators + explanations>; visual: <evidence>
Pins: <each pin + resolved path + result | none | access limitation>
```
