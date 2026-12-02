# Manuscript review and editorial rules

## Bibliography snapshot

When writing is selected, the committed bibliography snapshot lives at `docs/scientific/latex/references.bib`. Refresh it only through the approved `pse:zotero` route when PSE source and Zotero Companion are available. Synchronize cited project records one way, omit local attachment paths, and never edit the snapshot by hand.

When synchronizing a Better BibTeX export into the repository snapshot, run:

```bash
python3 <plugin>/scripts/sources/sync_bibliography.py <export.bib> docs/scientific/latex/references.bib
```

Pass `--check` to verify whether the committed snapshot matches the export without modifying files (exits 0 when current, 1 when it differs).

If Companion is unavailable, a committed bibliography snapshot remains a read-only reproducibility input for already approved sources. Report that no refresh occurred, and stop for new or changed source metadata until the authority is available. Manuscript sources live under `docs/scientific/latex/` and resolve the snapshot by a portable relative path.

For software packages, archived deposits, and dataset records not managed in Zotero, keep a sibling `software_references.bib` beside the read-only `references.bib` snapshot rather than editing `references.bib` by hand.

To verify BibTeX entries independently of Zotero Companion before submission, run:

```bash
python3 <plugin>/scripts/sources/verify_citations.py docs/scientific/latex/references.bib [--annotate] [--json]
```

The verifier queries Crossref, DataCite, OpenAlex, and arXiv, checks title, first-author surname, and publication year rather than trusting HTTP 200 alone, and flags retracted works (`0` all verified, `1` mismatch, retracted, or unverified, `2` usage or lookup error). Passing `--annotate` idempotently inserts `% UNVERIFIED (...)`, `% RETRACTED (...)`, or `% MISMATCH (...)` comments above flagged entries without mutating entry bodies.

## Standing editorial decisions

Before manuscript or deck work, discover existing project guidance. Create a named section in `docs/scientific/writing/STYLE.md` when the document has its first standing editorial decision to record. Keep one section per manuscript or deck, identified by repository-relative authoritative source, supplement, and associated figure paths, and keep project-wide choices outside document sections. If an established framing brief such as `FRAMING.md` owns those choices, put its pointer in the `STYLE.md` section and read that brief. Dated revision reports and the current draft are not automatically standing owner instructions.

Minimal format (with an exact scientific-label approval example):

```markdown
## Example manuscript
Sources: manuscript/*.tex; figures/plot.py
| Scope | Standing owner decision | Authority |
| --- | --- | --- |
| manuscript/*.tex; figures/plot.py | Approved scientific labels: `F2`; `A1` | Dated explicit owner approval, meaning and source |
```

Rows can cover precision, exclusions, audience, and the main-text/supplement split. For target-journal requirements from the [venue package](#manuscript-structure-review), use the guide link and access date as authority. For other decisions, record explicit owner directions and preserve exact meaning (decimal places and significant digits differ); cite a link or retain the date and a short exact owner quotation. Never promote agent or reviewer suggestions, or choices inferred from the draft, into owner policy. Routine editorial choices do not broaden [decision-records](decision-records.md); `evidence.md` owns scientific evidence, not editorial preferences. Put story order in the task's accepted plan ([manuscript structure review](#manuscript-structure-review)), not in `STYLE.md`.

When the owner gives a standing editorial direction to any stage, the lead ensures it becomes a `STYLE.md` row before applying it or delegating writing. Before editing, Write, Plot, Flowsheet, Beamer, and renderers editing document sources or associated figures load both project-wide choices and the applicable document record. A later explicit owner correction replaces only the active scoped row with its new authority; Git retains history. Conflicting or ambiguous directions require a scoped owner decision without re-asking settled choices. Expose any conflict with scientific support, attribution, or required limitations; editorial preferences cannot remove those obligations. Build-only invocations read applicable decisions without inventing or rewriting them.

Prose and Review remain read-only: read and check the applicable record and return missing owner decisions for authoring to capture. They do not edit the record or turn advice into owner policy.

## Project prose authorities

Keep terminology preferences out of [standing editorial decisions](#standing-editorial-decisions). Deterministic project avoid rules live only in the `## Prose avoid rules` table that `check_prose.py` reads ([scientific project records](scientific-projects.md)). Apply plugin-wide and scoped prose checks, citations, structure, and the selected document profile when a scientific document is prepared.

## Prose inspection

For file-backed input, Prose runs the [source scan](#reader-facing-identifiers) with the available project glossary and personal configuration before semantic inspection. Pasted input without a declared repository-relative path receives plugin-wide and contextual inspection only; state that path-scoped project and personal rules were not checked, and create no surrogate file.

Routine Prose findings identify the smallest exact span, classify it as `required correction` or `contextual judgment call`, cite the rule source, and explain the scientific or communication consequence. Apply the [scientific prose principles](scientific-writing.md#scientific-prose). Those prose patterns are not evidence of authorship: Prose returns no AI probability, detector score, or authorship verdict and never optimizes text for a detector.

### Routine corrections

Apply [Fixing a review finding](scientific-writing.md#fixing-a-review-finding), [revision fidelity](scientific-writing.md#revision-fidelity), and [editorial compliance](#editorial-compliance) within the scope of the diagnosed issue. After corrections, perform one verification read; do not iterate toward a style or detector score.

### Original and revision comparison

When comparing an original with a revision, check [revision fidelity](scientific-writing.md#revision-fidelity) and report exact differences and unresolved risks. This semantic inspection neither proves equivalence nor decides whether evidence supports a changed scientific claim; send claim support to Review's Result lens and unresolved source authority to Research.

## Reader-facing identifiers

Apply the [reader-outside-the-project principle](scientific-writing.md#scientific-prose). A warning is a judgment call, not proof that a scientific label is wrong.

Run:

```bash
python3 <plugin>/scripts/workflow/check_prose.py --root <project> [--config <personal.toml>] [--claims] <sources>
```

where `<plugin>` is the directory holding `skills/`, on explicit sources including manuscript files, figure scripts, and deck `.tex`/`.pptx` files. Use the printed reference for each advisory. The CLI follows literal `\input` and `\include` commands; name separate supplements as scan inputs. The same channel carries code-style print forms ([numbers in print](scientific-writing.md#equations-quantities-and-units)) and roundoff-scale detail ([fitness for purpose](numerical-testing.md#fitness-for-purpose)). Advisories never change CLI exit status or block the Stop hook; terminology violations still do. Because the Stop hook scans only files changed in the session and may miss script-generated outputs, run the explicit scan before delivery.

Only explicit owner approval can exempt an exact run/fit label. In the named `STYLE.md` section, use semicolon-separated repository-relative paths/globs in both `Sources:` and `Scope`, and a nonempty `Authority` (see [Standing editorial decisions](#standing-editorial-decisions)). Both `Sources:` and `Scope` must match. Approval is case-sensitive and exact (`F4` does not approve `F4-0`) and cannot suppress issue/path/hash findings or terminology failures. Missing `STYLE.md` implies no approvals; malformed approval rows warn and suppress nothing; external editorial pointers require semantic inspection and are not followed automatically.

Extraction is deliberately bounded: TeX uses line-based command stripping and `begin`/`end` tracking (multiline arguments and custom macros require assembled-document inspection); Markdown/Quarto keeps visible link text, quoted prose, and simple monospace labels while hiding code, math, and non-caption metadata; Python inspects literal text at figure-label calls without executing code (dynamic expressions and syntax errors emit incomplete-scan advisories); PowerPoint joins text runs in slide paragraphs and table cells (malformed archives warn). Images, embedded chart/SmartArt labels, notes, and macro-expanded text require visual inspection even when the scan is quiet. Executable patterns live only in `check_prose.py`; this section owns the editorial rule and approval requirements.

## Editorial compliance

Check applicable standing editorial decisions in ordinary revisions against the edited material. At the [final checkpoint](#final-manuscript-checkpoint), Prose checks the assembled document, including supplement, figures, and tables. Report exact violations with source identifier, record path, scoped decision and authority, consequence, and smallest correction. Missing or ambiguous directions return to authoring or the owner; reviewers do not invent them.

### Project story checkers

When a project keeps a story checker, pin the role of the opening sentence, the order of the points, and the subject of the final paragraph. Exact phrases can change while those relationships hold. Verify that the checker fails when a revision breaks the intended story.

## Manuscript structure review

For a new manuscript, rejected draft, or new target journal, review the structure before writing. The [story-spine read](#story-spine-read) routes other revisions.

Start from the **venue package**, the target journal's current guide for authors: its limits and required statements are requirements, and where it is silent the paper decides. Record those that shape the paper in the document's [STYLE section](#standing-editorial-decisions).

Size the number of independent read-only structure reviewers to the change: several for a new or rejected manuscript, one for a small journal retarget without structural change. Give each the same brief and a distinct identity to judge independently, supplying the target journal, owner-named model papers, prior accepted version, source collection, owner rules, and accepted evidence. Each reviewer returns a diagnosis tracing root cause to planning records, **measured model papers** (owner-named and recent papers of the same type and venue, mapped by headings, model placement, and supplement split — not from memory), a literature plan with existing citation keys, an outline, a jargon list, and only blocking questions.

The accountable lead checks each proposal (citation keys exist in the bibliography, linked PDFs exist, quoted numbers are accurate, claims do not overreach) and merges the strongest supported parts into the task's accepted plan. One writer then rewrites from that plan.

### After the rewrite

Two independent reviewers work in parallel. The science-support reviewer applies Review's Result lens to every displayed number and cited claim against retained files and cited sources, providing exact replacement text, and checks [manuscript reference coverage](#manuscript-reference-coverage), [comparison reconciliation](#comparison-reconciliation), [methods reproducibility](scientific-writing.md#methods-reproducibility), [equations, quantities, and units](scientific-writing.md#equations-quantities-and-units), and [data, code, and software](scientific-writing.md#data-code-and-software). The reader-story reviewer uses `pse:prose` for the [final manuscript checkpoint](#final-manuscript-checkpoint) and checks the abstract and paragraph placement. Write applies supported corrections, giving science support precedence in a conflict, then follows the [verification read](#routine-corrections).

## Story-spine read

Across the current round, including accumulated routine edits, read the spine when a question, answer, argument order, scope, set of studies, or headline claim changes. Use [structure review](#manuscript-structure-review) before changes to the question, order, scope, or set of studies. Use the [post-rewrite pair](#after-the-rewrite) after a rewrite from a structure plan or a change to the central answer or headline claim.

Trace each promised question from the Introduction to its answer in the Results headings and displays, in order, and reconcile that story with the abstract and Conclusions. Apply the [evidence guard](scientific-writing.md#evidence-guard) to every “each”, “only”, and “confirmed” against the least supportive section or chapter. Apply [methods reproducibility](scientific-writing.md#methods-reproducibility) to the headline deliverable and the [display and caption principles](scientific-writing.md#shared-article-requirements) to central tables so an engineer can use them from the paper alone.

## Storyline report

Reviewers report each mismatch with its location and consequence within their assignment. The lead alone closes the round with one report from the assembled manuscript and applicable reviews, marking undecided entries:

- **Claim:** what the paper claims from the abstract and Conclusions alone.
- **Research questions:** the questions posed in the Introduction.
- **Match:** whether the claim answers those questions, naming any mismatch.
- **Opening and ending:** the abstract's opening point and gap, the paper's closing point, and whether the closing paragraph lands on the [central contribution](scientific-writing.md#argument).
- **Disproportion:** any point given more space than its result supports ([emphasis in proportion](scientific-writing.md#emphasis-in-proportion)).

## Internal referee rounds

Grade a readability-and-proportion row in the referee brief against the measured model papers, with a word or page budget when length is at issue. In the writer brief, name the contribution and the points needing a single home under [Fixing a review finding](scientific-writing.md#fixing-a-review-finding). Each request adding material names its destination; the lead triages requests by what the argument needs and reports main-text word count or display count changes when length or display count is at issue.

## Comparison reconciliation

For each central comparison, read the quantity and phase, case set, basis, model and settings, statistic, and population from the caption and table (or caption and figure) alone. Reconcile those details with the text, Methods, and companion papers reusing the same observations.

## Manuscript reference coverage

At a final manuscript check, submission, or named publication handoff, Review inspects assembled main text, selected supplement/appendices, figure and table captions, bibliography snapshot, and available build diagnostics at the same source identity as Prose (for decks: frames, notes, and their sources). Reuse existing checks; compilation proves neither support nor coverage.

1. **Resolution and support:** identify unresolved citation keys, missing bibliography entries, unresolved cross-reference targets, and placeholders from source and build evidence. Check source-dependent claims, equations, data, methods, and comparisons against the actual cited source and locator. A resolved citation with irrelevant support still fails that claim.
2. **Thin coverage:** map central claims and substantive sections to needed evidence (foundational method, data provenance, relevant alternatives or comparison methods, and claimed novelty or current field position). Compare with inspected owner-named model papers and field-relevant primary literature/reviews. Name any missing claim/evidence category and concrete sources or a bounded research question. Reference counts alone are never a defect or acceptance threshold.
3. **Dated coverage:** inspect whether later relevant primary work changes a method, comparison, uncertainty, or current/novelty claim. Search the configured corpus/library first; send current literature beyond it to Research. Record search date, scope, and inspected source identifiers. Old foundational citations remain valid; use no age cutoff or recent-paper percentage. If current literature cannot be checked, report the exact limitation and affected conclusion as unverified, never passed.
4. **Bare cross-references:** inspect “see Supplement §…” and “see Part 1” semantically. Verify the target exists and that the main manuscript supplies the definition, essential method/conditions, result, or interpretation its argument needs. Identify spans where a pointer substitutes for needed content or interrupts a complete explanation ([supplement](scientific-writing.md#supplement), [Fixing a review finding](scientific-writing.md#fixing-a-review-finding)).
5. **Decision and remediation:** report source identity, record path, exact paragraph/frame/key, evidence or missing support, consequence, and smallest correction, separating required corrections from optional broader reading. Demonstrated unsupported claims or missing essential content prevent support; a merely short or old list does not. Apply the [limit-origin rule](numerical-testing.md#tolerances): invent no reference-count, citation-age, or coverage-percentage gate. Use Review's [claim verdicts](../../skills/review/SKILL.md#claim-verdicts) with evidence and limitations. Route discovery to Research, approved bibliography work to Zotero, and prose fixes to Write, following the [bibliography snapshot protocol](#bibliography-snapshot).

Bind the conclusion to the reviewed revision. Changed claims, citations, sources, or editorial directions require affected conclusions to be refreshed at the next [final manuscript checkpoint](#final-manuscript-checkpoint). This adds no literature-search gate to routine rendering.

## Final manuscript checkpoint

Apply the project's structural and rendering checks at this checkpoint, using [inspectable paragraphs and sentences](../visualize/latex-layout-and-qa.md#make-paragraphs-and-sentences-inspectable) and the [final log check](../visualize/latex-layout-and-qa.md#release-sequence) for [mechanical correctness](../visualize/latex-layout-and-qa.md#manuscript-writing-and-source-organization).

At this checkpoint, require [editorial compliance](#editorial-compliance) and Review's [reference-coverage result](#manuscript-reference-coverage) for the same source revision as Prose. Judge sentence links by [reader expectations](scientific-writing.md#scientific-prose).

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

Return **Revise** with exact identifiers when the inspection is stale, omits current coverage, or leaves weak or broken relationships unresolved; routine building remains available. A second independent Prose inspection is needed only under existing scientific risk rules or for disputed weak/broken links. Cohesion inspection does not establish scientific truth or replace evidence review and investigator promotion.
