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
    conditional: ["CONTRACT", story-gate, latex-layout-and-qa, referee-responses, manuscript-audits, manuscript-checkpoint, tutorials-and-notebooks]
---

# Write papers

## Start

For a local edit that leaves the argument intact, read only
[Revision fidelity](../../references/visualize/scientific-writing.md#revision-fidelity),
the applicable [standing editorial decisions](../../references/visualize/manuscript-review.md#standing-editorial-decisions),
and the passage being edited. Follow [routine corrections](../../references/visualize/manuscript-review.md#routine-corrections),
then go to [Finish](#finish).

For drafts, rewrites, and structural work, read
[scientific writing principles](../../references/visualize/scientific-writing.md) and the
[shared cross-plugin agreement](../../kit/CONTRACT.md) in full.
Follow the [project prose authorities](../../references/visualize/manuscript-review.md#project-prose-authorities)
and the applicable standing editorial decisions.
For manuscripts, follow [structure review](../../references/visualize/manuscript-review.md#manuscript-structure-review)
and use the [story-spine triggers](../../references/visualize/manuscript-review.md#story-spine-read)
to select reviews for revisions, including the [subtraction and emphasis pass](../../references/visualize/manuscript-review.md#subtraction-and-emphasis-pass)
after several rounds. When drafting or structurally revising a deck, or planning
a new or substantially reorganized [technical or analysis report](../../references/visualize/scientific-writing.md#technical-and-analysis-reports),
follow the [Story and Structure Gate](../../references/visualize/story-gate.md#story-and-structure-gate). Optionally, before drafting titles or section structure or running a referee-style review, apply
[journal-idiom calibration](../../references/visualize/manuscript-review.md#journal-idiom-calibration).
Before substantive manuscript work, run the
[framing and currency check](../../references/visualize/manuscript-review.md#framing-and-currency-check) and report its warnings.
For an internal referee round, use the [brief, triage, and reporting procedure](../../references/visualize/manuscript-review.md#internal-referee-rounds).
For a reply to journal referees or a cover letter, follow [referee responses](../../references/visualize/referee-responses.md).
For a requested writing retrospective, read [writing retrospective](../../references/visualize/manuscript-review.md#writing-retrospective).

Inspect the accepted question, formulation, methods, evidence, retained results,
sources, audience, and intended endpoint. Before using any retained result, check
`workflow rigor:` in `CONTEXT.md` ([shared records](../../kit/CONTRACT.md#records))
and resolve only `current` keys from [`analyses/authority.json`](../../kit/CONTRACT.md#analysis-authority)
(via `pse:review` and `check_analysis_authority.py` when `pse` is installed, or by reading the `current` entry directly, requiring a clean Git file, and reporting the fingerprint as unverified) or an explicitly pinned historical commit.

**Complete when** the applicable guidance is read, the editorial directions
and accepted evidence are identified, and the structure plan is accepted for
work that needs structure review.

## Draft

Draft from the accepted evidence using the writing principles and the
[deliverable evidence rules](../../kit/CONTRACT.md#deliverable-evidence-rules).
Before writing about a numerical non-result, confirm that the project record
proves its physical or numerical cause (routing undiagnosed failures to `pse:diagnose` when installed);
if the record cannot support the disposition, return its locator as a blocker and
leave that sentence unwritten.

For revisions beyond routine corrections, apply [Fixing a review finding](../../references/visualize/scientific-writing.md#fixing-a-review-finding)
and keep [emphasis in proportion](../../references/visualize/scientific-writing.md#emphasis-in-proportion).
When editing LaTeX manuscript source, use [manuscript source organization](../../references/visualize/latex-layout-and-qa.md#manuscript-writing-and-source-organization).
For tutorials and executable notebooks, follow
[tutorials-and-notebooks](../../references/visualize/tutorials-and-notebooks.md).

**Complete when** the edited passages and displays support the intended claim
within its tested domain, and any unresolved numerical non-result is reported
with its record locator.

## Finish

For manuscript citations, follow the [bibliography snapshot convention](../../kit/CONTRACT.md#bibliography).
When the project records a `bibliography export:` line, check snapshot freshness
and verify BibTeX entries before submission with `pse-sources:cite` or `pse-sources:zotero` when installed (otherwise check export freshness with `submission_preflight.py` and report `"citation verification not run"`).
For any durable edit, run
`python3 <plugin>/kit/check_prose.py --root <project> <sources>`
and handle its advisories as the [source scan procedure](../../references/visualize/manuscript-review.md#reader-facing-identifiers) says.

After applying a story-tightness, supplement-pruning, or subtraction plan, hand the diff to an independent `pse:review` pass when installed (otherwise run a separate read-only verification against retained files and the deposit) under the [post-trim guard](../../references/visualize/manuscript-audits.md#post-trim-guard) before merge or submission.

For a routine edit without a final checkpoint, verify the changed passage and
run the project build only when the change affects rendering.

For a draft, rewrite, or endpoint named by the [final manuscript checkpoint](../../references/visualize/manuscript-checkpoint.md#final-manuscript-checkpoint),
check renderer capability, render the whole document, and inspect the pages.
Use `pse-visualize:latex` or `pse-visualize:quarto` for manuscript and report rendering, and
`pse-visualize:beamer`, `pse-visualize:touying`, `pse-visualize:tikz`, or `pse-visualize:plot` for their respective outputs. When the
[post-rewrite pair](../../references/visualize/manuscript-review.md#after-the-rewrite)
applies, hand off the assembled draft to the pair. Otherwise route the final
read to `pse-visualize:prose`. For manuscript review rounds, hand reviewer findings to
the lead for the [storyline report](../../references/visualize/manuscript-review.md#storyline-report).
If rendering or source refresh is unavailable, retain accepted prose and report
the exact missing capability.

**Complete when** the source check and the applicable finish path are
accounted for, with any missing capability or unresolved finding reported.
