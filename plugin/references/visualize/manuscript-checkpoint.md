# Manuscript support and final checkpoint

Review owns claim support and reference coverage here; Prose owns the final cohesion read. Both bind to the same source revision.

## Comparison reconciliation

Follow the [shared comparison reconciliation rule](../../kit/CONTRACT.md#comparison-reconciliation): for each central comparison, read the quantity and phase, case set, basis, model and settings, statistic, and population from the caption and table (or caption and figure) alone, and reconcile those details with the text, Methods, and companion papers reusing the same observations.

Apply the same reconciliation across consecutive slides and paired plot-table displays: variable counts, variable names, and plotted datasets match one to one across narrative, tables, and chart labels. A count or label that drifts between displays reads as a different study.

## Manuscript reference coverage

At a final manuscript check, submission, or named publication handoff, Review inspects assembled main text, selected supplement/appendices, figure and table captions, bibliography snapshot, and available build diagnostics at the same source identity as Prose (for decks: frames, notes, and their sources). Reuse existing checks; compilation proves neither support nor coverage.

1. **Resolution and support:** identify unresolved citation keys, missing bibliography entries, unresolved cross-reference targets, and placeholders from source and build evidence. Check source-dependent claims, equations, data, methods, and comparisons against the actual cited source and locator. A resolved citation with irrelevant support still fails that claim.
2. **Thin coverage:** map central claims and substantive sections to needed evidence (foundational method, data provenance, relevant alternatives or comparison methods, and claimed novelty or current field position). Compare with inspected owner-named model papers and field-relevant primary literature/reviews. Name any missing claim/evidence category and concrete sources or a bounded research question. Reference counts alone are never a defect or acceptance threshold.
3. **Dated coverage:** inspect whether later relevant primary work changes a method, comparison, uncertainty, or current/novelty claim. Search the configured corpus/library first; send current literature beyond it to Research. Record search date, scope, and inspected source identifiers. Old foundational citations remain valid; use no age cutoff or recent-paper percentage. If current literature cannot be checked, report the exact limitation and affected conclusion as unverified, never passed.
4. **Bare cross-references:** inspect “see Supplement §…” and “see Part 1” semantically. Verify the target exists and that the main manuscript supplies the definition, essential method/conditions, result, or interpretation its argument needs. Identify spans where a pointer substitutes for needed content or interrupts a complete explanation ([supplement](scientific-writing.md#supplement), [Fixing a review finding](scientific-writing.md#fixing-a-review-finding)).
5. **Decision and remediation:** report source identity, record path, exact paragraph/frame/key, evidence or missing support, consequence, and smallest correction, separating required corrections from optional broader reading. Demonstrated unsupported claims or missing essential content prevent support; a merely short or old list does not. Invent no reference-count, citation-age, or coverage-percentage gate, and state verdicts using the [shared claim verdicts](../../kit/CONTRACT.md#claim-verdicts) with evidence and limitations. Route source discovery to `pse:research` when installed (otherwise record the bounded literature question), bibliography verification and snapshot sync to `pse-sources:cite` or `pse-sources:zotero` when installed (otherwise check export freshness via `submission_preflight.py` and report citation verification not run), and prose fixes to `pse-visualize:write`, keeping the [bibliography snapshot](../../kit/CONTRACT.md#bibliography) read-only.

Bind the conclusion to the reviewed revision. Changed claims, citations, sources, or editorial directions require affected conclusions to be refreshed at the next [final manuscript checkpoint](#final-manuscript-checkpoint). This adds no literature-search gate to routine rendering.

## Final manuscript checkpoint

Apply the project's structural and rendering checks at this checkpoint, using [inspectable paragraphs and sentences](latex-layout-and-qa.md#make-paragraphs-and-sentences-inspectable) and the [final log check](latex-layout-and-qa.md#release-sequence) for [mechanical correctness](latex-layout-and-qa.md#manuscript-writing-and-source-organization).

At this checkpoint, require [editorial compliance](manuscript-review.md#editorial-compliance) and Review's [reference-coverage result](#manuscript-reference-coverage) for the same source revision as Prose. Judge sentence links by [reader expectations](scientific-writing.md#scientific-prose).

### Fresh-reader test

Before submission, run a fresh-reader test: hand the assembled draft (without prior task context, internal notes, or run logs) to a fresh reader or independent reviewer to read from title to conclusions. Flag every undefined symbol or acronym, missing unit or composition basis, implicit assumption, and logical leap between equations, figures, tables, and conclusions. Fix each gap in the manuscript itself before submission rather than relying on author memory.

Prose performs one agent-led cohesion inspection when the user asks for a final check, before submission or a named publication handoff. A material change to central claims, the abstract, conclusion, section order, or argument spine invalidates the previous final Prose inspection and requires an updated inspection at the next final checkpoint. Ordinary wording, citation, formatting, and local clarity edits do not trigger it or block a routine build.

Read the authoritative assembled manuscript, including selected inputs and appendices. Bind the review to its current source identity and reconstructable order of unique paragraph identifiers. Inspect the whole manuscript, recording exact weak or broken links with their consequences. A compact map is used when it helps diagnose the paper, not required every time:

- **Sentence:** short idea label and role in its paragraph; adjacent sentence pairs judged `clear`, `weak`, or `broken` with explanation for non-clear links.
- **Paragraph:** theme, purpose within its section, and transition to the next paragraph using the same judgments.
- **Section:** part of the scientific argument established and transition to the next section.
- **Assembled manuscript:** one argument spine against which the abstract, body, and conclusion are compared.

Example review row:

| Source identifier | Idea | Role | Transition to next | Explanation |
|---|---|---|---|---|
| introduction-05.s2 | finite extractant inventory | explains coupling | weak | State how inventory couples the two partition calculations. |

Keep summaries under the project's existing build or review-output path. A small repository-local checker may verify source identity, order, identifier coverage, allowed judgment values, and unresolved items, but must never assign ideas, themes, relationships, or coherence judgments from keywords, length, or mechanical proxies. PSE supplies no universal LaTeX parser or second manuscript edition.

Return **Revise** with exact identifiers when the inspection is stale, omits current coverage, or leaves [material](manuscript-review.md#materiality-of-manuscript-findings) weak or broken relationships unresolved; routine building remains available. A second independent Prose inspection is needed only under existing scientific risk rules or for disputed weak/broken links. Cohesion inspection does not establish scientific truth or replace evidence review and investigator promotion.
