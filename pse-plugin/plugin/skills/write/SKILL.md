---
name: write
description: "Write scientific manuscripts, reports, and captions from accepted evidence. Use when asked to draft, rewrite, restructure, edit scientific wording or citations, or reply to journal referees. Route critique to prose and compilation to latex or quarto."
metadata:
  pse-kind: "workflow"
  pse-family: "workflow"
  pse-order: "08"
  pse-tags: "workflow"
  pse-routing:
    direct: [scientific-writing, manuscript-review]
    conditional: [analysis-sets, operating-model, scientific-method, latex-layout-and-qa, failure-triage, referee-responses, manuscript-audits, manuscript-checkpoint, bibliography, retrospective, tutorials-and-notebooks]
---

# Write papers

## Start

For a local edit that leaves the argument intact, read only
[Revision fidelity](../../references/workflow/scientific-writing.md#revision-fidelity),
the applicable [standing editorial decisions](../../references/workflow/manuscript-review.md#standing-editorial-decisions),
and the passage being edited. Follow [routine corrections](../../references/workflow/manuscript-review.md#routine-corrections),
then go to [Finish](#finish).

For drafts, rewrites, and structural work, read [operating-model](../../references/workflow/operating-model.md),
[scientific-method](../../references/workflow/scientific-method.md), and
[scientific writing principles](../../references/workflow/scientific-writing.md) in full.
Follow the [project prose authorities](../../references/workflow/manuscript-review.md#project-prose-authorities)
and the applicable standing editorial decisions.
For manuscripts, follow [structure review](../../references/workflow/manuscript-review.md#manuscript-structure-review)
and use the [story-spine triggers](../../references/workflow/manuscript-review.md#story-spine-read)
to select reviews for revisions, including the [subtraction and emphasis pass](../../references/workflow/manuscript-review.md#subtraction-and-emphasis-pass)
after several rounds. When drafting or structurally revising a deck, or planning
a new or substantially reorganized [technical or analysis report](../../references/workflow/scientific-writing.md#technical-and-analysis-reports),
follow the [Story and Structure Gate](../../references/workflow/operating-model.md#story-and-structure-gate). Optionally, before drafting titles or section structure or running a referee-style review, apply
[journal-idiom calibration](../../references/workflow/manuscript-review.md#journal-idiom-calibration).
Before substantive manuscript work, run the
[framing and currency check](../../references/workflow/manuscript-review.md#framing-and-currency-check) and report its warnings.
For an internal referee round, use the [brief, triage, and reporting procedure](../../references/workflow/manuscript-review.md#internal-referee-rounds).
For a reply to journal referees or a cover letter, follow [referee responses](../../references/workflow/referee-responses.md).
For a requested writing retrospective, read [retrospective](../../references/workflow/retrospective.md).

Inspect the accepted question, formulation, methods, evidence, retained results,
sources, audience, and intended endpoint. Before using any retained result, follow the
[investigator promotion procedure](../../references/workflow/operating-model.md#continuation-and-investigator-promotion);
`advisory` [workflow rigor](../../references/workflow/operating-model.md#workflow-rigor)
skips the commit-level promotion. In both modes, report only values resolved
from `current` keys in [`analyses/authority.json`](../../references/workflow/analysis-sets.md#analysis-authority) or an explicitly
pinned historical commit.

**Complete when** the applicable guidance is read, the editorial directions
and accepted evidence are identified, and the structure plan is accepted for
work that needs structure review.

## Draft

Draft from the accepted evidence using the writing principles. Apply
[verification, validation, and uncertainty](../../references/workflow/scientific-method.md#verification-validation-and-uncertainty).
Before writing about a numerical non-result, apply
[fix before a negative disposition](../../references/workflow/failure-triage.md#fix-before-a-negative-disposition).
If the record cannot support the disposition, return its locator as a blocker and
leave that sentence unwritten.

For revisions beyond routine corrections, apply [Fixing a review finding](../../references/workflow/scientific-writing.md#fixing-a-review-finding)
and keep [emphasis in proportion](../../references/workflow/scientific-writing.md#emphasis-in-proportion).
When editing LaTeX manuscript source, use [manuscript source organization](../../references/visualize/latex-layout-and-qa.md#manuscript-writing-and-source-organization).
For tutorials and executable notebooks, follow
[tutorials-and-notebooks](../../references/visualize/tutorials-and-notebooks.md).

**Complete when** the edited passages and displays support the intended claim
within its tested domain, and any unresolved numerical non-result is reported
with its record locator.

## Finish

For manuscript citations, apply the [bibliography snapshot protocol](../../references/sources/bibliography.md).
When the project records a `bibliography export:` line, run its
[freshness check](../../references/sources/bibliography.md#freshness-check) before finishing and report a
stale or unchecked snapshot. Then verify BibTeX entries before submission with
`python3 <plugin>/scripts/sources/verify_citations.py <references.bib>`.
For any durable edit, run
`python3 <plugin>/scripts/workflow/check_prose.py --root <project> <sources>`
and handle its advisories as the [source scan procedure](../../references/workflow/manuscript-review.md#reader-facing-identifiers) says.

After applying a story-tightness, supplement-pruning, or subtraction plan, hand the diff to an
independent `pse:review` pass under the [post-trim guard](../../references/workflow/manuscript-audits.md#post-trim-guard)
before merge or submission.

For a routine edit without a final checkpoint, verify the changed passage and
run the project build only when the change affects rendering.

For a draft, rewrite, or endpoint named by the [final manuscript checkpoint](../../references/workflow/manuscript-checkpoint.md#final-manuscript-checkpoint),
check renderer capability, render the whole document, and inspect the pages.
Use `pse:latex` or `pse:quarto` for manuscript and report rendering, and
`pse:beamer`, `pse:tikz`, or `pse:plot` for their respective outputs. When the
[post-rewrite pair](../../references/workflow/manuscript-review.md#after-the-rewrite)
applies, hand off the assembled draft to the pair. Otherwise route the final
read to `pse:prose`. For manuscript review rounds, hand reviewer findings to
the lead for the [storyline report](../../references/workflow/manuscript-review.md#storyline-report).
If rendering or source refresh is unavailable, retain accepted prose and report
the exact missing capability.

**Complete when** the source check and the applicable finish path are
accounted for, with any missing capability or unresolved finding reported.
