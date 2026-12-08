---
name: prose
description: "Inspect scientific writing read-only. Use when checking clarity, banned language, revision meaning, a rejected draft, a report-like manuscript, story tightness, supplement bloat, or final cohesion. Routine wording or citation edits go to write; claim support to review."
metadata:
  pse-kind: "supporting"
  pse-family: "supporting"
  pse-tags: "writing-inspection"
  pse-routing:
    direct: [scientific-writing, manuscript-review]
    conditional: [operating-model, BANNED, slide-decks, manuscript-audits, manuscript-checkpoint, bibliography, retrospective]
---

# Inspect scientific prose

Identify the exact paragraph, section, manuscript, report, reviewer response, or
original-and-revision pair. For a local edit or paragraph review, read only
[Revision fidelity](../../references/workflow/scientific-writing.md#revision-fidelity),
the applicable [standing editorial decisions](../../references/workflow/manuscript-review.md#standing-editorial-decisions),
and the passage under review.
For broader inspections, including drafts, rewrites, and structural reviews, read [operating-model](../../references/workflow/operating-model.md),
[scientific-writing](../../references/workflow/scientific-writing.md) in full,
[manuscript-review](../../references/workflow/manuscript-review.md), and [BANNED](../../BANNED.md).
Consult [BANNED](../../BANNED.md) for an explicit banned-language inspection.

Prose owns writing quality, [prose inspection](../../references/workflow/manuscript-review.md#prose-inspection)
(including [reader-facing identifiers](../../references/workflow/manuscript-review.md#reader-facing-identifiers)),
[editorial compliance](../../references/workflow/manuscript-review.md#editorial-compliance)
against applicable [standing decisions](../../references/workflow/manuscript-review.md#standing-editorial-decisions),
story-spine checks, and final cohesion. Scientific claim support and display accuracy belong to `pse:review`.
For a whole manuscript, start with the [framing and currency check](../../references/workflow/manuscript-review.md#framing-and-currency-check)
and report strengths and headline visibility, then subtraction and de-jargoning, before local fixes, as the
[whole-manuscript inspection](../../references/workflow/manuscript-review.md#whole-manuscript-inspection) says.
Hold findings to the [materiality bar](../../references/workflow/manuscript-review.md#materiality-of-manuscript-findings), and
after several revision rounds or signs of audit-log drift, return a
[subtraction and emphasis pass](../../references/workflow/manuscript-review.md#subtraction-and-emphasis-pass).
Apply [emphasis in proportion](../../references/workflow/scientific-writing.md#emphasis-in-proportion)
and the [display and caption principles](../../references/workflow/scientific-writing.md#shared-article-requirements).
Follow the [story-spine triggers](../../references/workflow/manuscript-review.md#story-spine-read) and use the
[manuscript structure review](../../references/workflow/manuscript-review.md#manuscript-structure-review)
and [internal referee procedure](../../references/workflow/manuscript-review.md#internal-referee-rounds)
when the manuscript assignment calls for them.
For a mature manuscript, run the paragraph-by-paragraph
[story-tightness audit](../../references/workflow/manuscript-audits.md#story-tightness-audit) when asked to tighten or polish its story,
and the [supplement page-budget audit](../../references/workflow/manuscript-audits.md#supplement-page-budget-audit)
when asked to shorten or prune its supplement. Return the plan with its required [post-trim guard](../../references/workflow/manuscript-audits.md#post-trim-guard).

For an explicit final manuscript check, follow the
[final manuscript checkpoint](../../references/workflow/manuscript-checkpoint.md#final-manuscript-checkpoint).
For file-backed drafts, run `python3 <plugin>/scripts/workflow/check_prose.py --claims` as a content-before-polish pre-pass to flag unanchored prose paragraphs alongside [prose inspection](../../references/workflow/manuscript-review.md#prose-inspection), and run `python3 <plugin>/scripts/sources/verify_citations.py` when checking `.bib` citation metadata against Crossref, DataCite, OpenAlex, and arXiv ([bibliography snapshot](../../references/sources/bibliography.md)).
For slide decks, inspect writing clarity, editorial compliance, and slide-level structure read-only against
[slide-decks](../../references/visualize/slide-decks.md) and the project's deck decisions.
For a requested writing retrospective, read [retrospective](../../references/workflow/retrospective.md).
Give a scientific reason for each dismissed caveat-ending or unanchored-paragraph advisory.
When no material finding remains, return `PSE prose is clear.` Prose does not edit.
Route corrections to `pse:write`, which may request the
[verification read](../../references/workflow/manuscript-review.md#routine-corrections).
