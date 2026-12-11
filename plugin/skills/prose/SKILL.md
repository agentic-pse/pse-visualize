---
name: prose
description: "Inspect scientific writing read-only. Use when checking clarity, banned language, revision meaning, a rejected draft, a report-like manuscript, story tightness, supplement bloat, or final cohesion. Routine wording or citation edits go to write; claim support to review."
metadata:
  pse-kind: "supporting"
  pse-family: "supporting"
  pse-tags: "writing-inspection"
  pse-routing:
    direct: [scientific-writing, manuscript-review]
    conditional: ["CONTRACT", BANNED, slide-decks, manuscript-audits, manuscript-checkpoint]
---

# Inspect scientific prose

Identify the exact paragraph, section, manuscript, report, reviewer response, or
original-and-revision pair. For a local edit or paragraph review, read only
[Revision fidelity](../../references/visualize/scientific-writing.md#revision-fidelity),
the applicable [standing editorial decisions](../../references/visualize/manuscript-review.md#standing-editorial-decisions),
and the passage under review.
For broader inspections, including drafts, rewrites, and structural reviews, read
[scientific-writing](../../references/visualize/scientific-writing.md) in full,
[manuscript-review](../../references/visualize/manuscript-review.md),
[deliverable evidence rules](../../kit/CONTRACT.md#deliverable-evidence-rules), and [BANNED](../../kit/BANNED.md).
Consult [BANNED](../../kit/BANNED.md) for an explicit banned-language inspection.

Prose owns writing quality, [prose inspection](../../references/visualize/manuscript-review.md#prose-inspection)
(including [reader-facing identifiers](../../references/visualize/manuscript-review.md#reader-facing-identifiers)),
[editorial compliance](../../references/visualize/manuscript-review.md#editorial-compliance)
against applicable [standing decisions](../../references/visualize/manuscript-review.md#standing-editorial-decisions),
story-spine checks, and final cohesion. Scientific claim support and display accuracy belong to `pse:review` when installed (otherwise check displayed values directly against [`analyses/authority.json`](../../kit/CONTRACT.md#analysis-authority)).
For a whole manuscript, start with the [framing and currency check](../../references/visualize/manuscript-review.md#framing-and-currency-check)
and report strengths and headline visibility, then subtraction and de-jargoning, before local fixes, as the
[whole-manuscript inspection](../../references/visualize/manuscript-review.md#whole-manuscript-inspection) says.
Hold findings to the [materiality bar](../../references/visualize/manuscript-review.md#materiality-of-manuscript-findings), and
after several revision rounds or signs of audit-log drift, return a
[subtraction and emphasis pass](../../references/visualize/manuscript-review.md#subtraction-and-emphasis-pass).
Apply [emphasis in proportion](../../references/visualize/scientific-writing.md#emphasis-in-proportion)
and the [display and caption principles](../../references/visualize/scientific-writing.md#shared-article-requirements).
Follow the [story-spine triggers](../../references/visualize/manuscript-review.md#story-spine-read) and use the
[manuscript structure review](../../references/visualize/manuscript-review.md#manuscript-structure-review)
and [internal referee procedure](../../references/visualize/manuscript-review.md#internal-referee-rounds)
when the manuscript assignment calls for them.
For a mature manuscript, run the paragraph-by-paragraph
[story-tightness audit](../../references/visualize/manuscript-audits.md#story-tightness-audit) when asked to tighten or polish its story,
and the [supplement page-budget audit](../../references/visualize/manuscript-audits.md#supplement-page-budget-audit)
when asked to shorten or prune its supplement. Return the plan with its required [post-trim guard](../../references/visualize/manuscript-audits.md#post-trim-guard).

For an explicit final manuscript check, follow the
[final manuscript checkpoint](../../references/visualize/manuscript-checkpoint.md#final-manuscript-checkpoint).
For file-backed drafts, run `python3 <plugin>/kit/check_prose.py --claims` as a content-before-polish pre-pass to flag unanchored prose paragraphs alongside [prose inspection](../../references/visualize/manuscript-review.md#prose-inspection), and route `.bib` citation and retraction verification to `pse-sources:cite` when installed (otherwise check [bibliography snapshot freshness](../../kit/CONTRACT.md#bibliography) and report `"citation verification not run"`).
For slide decks, inspect slide copy, deck register, misplaced wording and grammatical actors, undefined acronyms, internal jargon, and text embedded in figures read-only as the separate surface prose pass of the [Deck check](../../references/visualize/slide-decks.md#deck-check), with slide-level structure, against the project's deck decisions. Leave numerical and claim verification to checks 3 and 4 of the Deck check.
For a requested writing retrospective, read [writing retrospective](../../references/visualize/manuscript-review.md#writing-retrospective).
Give a scientific reason for each dismissed caveat-ending or unanchored-paragraph advisory.
When no material finding remains, return `PSE prose is clear.` Prose does not edit.
Route corrections to `pse-visualize:write`, which may request the
[verification read](../../references/visualize/manuscript-review.md#routine-corrections).
