# Manuscript review and editorial rules

This reference owns editorial decisions, prose inspection, and the revision-round reviews. On-request trims follow the [late-stage audits](manuscript-audits.md); submission checks follow the [manuscript checkpoint](manuscript-checkpoint.md); citation files follow the [bibliography snapshot](../../kit/CONTRACT.md#bibliography).

## Standing editorial decisions

Before manuscript or deck work, discover existing project guidance. Create a named section in `docs/pse/writing/STYLE.md` when the document has its first standing editorial decision to record. Keep one section per manuscript or deck, identified by repository-relative authoritative source, supplement, and associated figure paths, and keep project-wide choices outside document sections. If an established framing brief such as `FRAMING.md` owns those choices, put its pointer in the `STYLE.md` section and read that brief. Dated revision reports and the current draft are not automatically standing owner instructions.

Minimal format (with an exact scientific-label approval example):

```markdown
## Example manuscript
Sources: manuscript/*.tex; figures/plot.py
| Scope | Standing owner decision | Authority |
| --- | --- | --- |
| manuscript/*.tex; figures/plot.py | Approved scientific labels: `F2`; `A1` | Dated explicit owner approval, meaning and source |
```

Rows can cover precision, exclusions, audience, and the main-text/supplement split. For target-journal requirements from the [venue package](#manuscript-structure-review), use the guide link and access date as authority. For other decisions, record explicit owner directions and preserve exact meaning (decimal places and significant digits differ); cite a link or retain the date and a short exact owner quotation. Never promote agent or reviewer suggestions, or choices inferred from the draft, into owner policy. Routine editorial choices do not broaden [decision records](../../kit/CONTRACT.md#records); `evidence.md` owns scientific evidence, not editorial preferences. Put story order in the task's accepted plan ([manuscript structure review](#manuscript-structure-review)), not in `STYLE.md`.

When the owner gives a standing editorial direction to any stage, make it a `STYLE.md` row before applying it. Before editing, Write, Plot, Flowsheet, Beamer, and renderers editing document sources or associated figures load both project-wide choices and the applicable document record. A later explicit owner correction replaces only the active scoped row with its new authority; Git retains history. Conflicting or ambiguous directions require a scoped owner decision without re-asking settled choices. Expose any conflict with scientific support, attribution, or required limitations; editorial preferences cannot remove those obligations. Build-only invocations read applicable decisions without inventing or rewriting them. At handoff, apply the [reader-facing identifier check](#reader-facing-identifiers) and [editorial compliance check](#editorial-compliance) to the edited sources, figures, and decks.

Prose and Review remain read-only: read and check the applicable record and return missing owner decisions for authoring to capture. They do not edit the record or turn advice into owner policy.

## Project prose authorities

Keep terminology preferences out of [standing editorial decisions](#standing-editorial-decisions). Deterministic project avoid rules live only in the `## Prose avoid rules` table that `check_prose.py` reads ([shared project records](../../kit/CONTRACT.md#records)). Apply plugin-wide and scoped prose checks, citations, structure, and the selected document profile when a scientific document is prepared.

## Framing and currency check

Before a whole-manuscript draft, rewrite, structural revision, or inspection, check two things that local edits never reveal. Report each gap to the author; neither stops the work, and readers without write access change nothing.

- **The parent argument frames the paper:** read the document's `STYLE.md` section for a linked parent or dissertation framing brief such as `FRAMING.md`. If the paper is known to feed a dissertation or collection and no brief is linked, warn that its framing may drift from the parent argument, and ask for the pointer. Look for the parent in the project's own records; do not infer one.
- **Benchmarks stay anchored, capabilities stay current:** for a [software paper](scientific-writing.md#skeletons-by-paper-type), compare the version the manuscript names with the current release in the software's repository (package metadata such as `pyproject.toml`, and release tags). List major capabilities released since the benchmark version that are verified there by tests or a reference case, so the author can note them in Implementation, Scope, or Conclusions with the version that has them. Every benchmark value and table keeps the exact version that produced it; a newer release never relabels an old measurement. If the repository or its tags cannot be read, report the comparison as unchecked.

## Prose inspection

For file-backed input, Prose runs the [source scan](#reader-facing-identifiers) with the available project glossary and personal configuration before semantic inspection. Pasted input without a declared repository-relative path receives plugin-wide and contextual inspection only; state that path-scoped project and personal rules were not checked, and create no surrogate file.

Routine Prose findings identify the smallest exact span, classify it as `required correction` or `contextual judgment call`, cite the rule source, and explain the scientific or communication consequence. Apply the [scientific prose principles](scientific-writing.md#scientific-prose). Those prose patterns are not evidence of authorship: Prose returns no AI probability, detector score, or authorship verdict and never optimizes text for a detector.

### Whole-manuscript inspection

**Value before defects:** a read that lists only defects teaches writers to defend the paper instead of presenting it. After the [framing and currency check](#framing-and-currency-check), every whole-manuscript inspection reports two sections before any local fix, even when one finds nothing:

1. **Strengths and headline visibility:** what is novel, valuable, and practical in this work, and whether those results lead the Abstract, Introduction, Results, and Conclusions. Name each headline result that is buried behind a disclaimer, a table, or a late paragraph, and where it should move, holding the move to the [evidence guard](scientific-writing.md#evidence-guard).
2. **Subtraction and de-jargoning:** what to cut or move to the deposit: developmental jargon, internal repository or solver history, echoes of earlier referee rounds, and raw tables in the [supplement](scientific-writing.md#supplement). A candidate for removal here must still pass [revision fidelity](scientific-writing.md#revision-fidelity).

Then list local fixes that pass the [materiality of manuscript findings](#materiality-of-manuscript-findings). These sections are short defaults; when the owner asks for a full plan, use the [late-stage audits](manuscript-audits.md), whose reports already contain both and need no second copy.

**Dismissal needs a scientific reason:** to dismiss a `caveat-ending` or `unanchored-paragraph` advisory, state why the science needs the passage as written, such as a bound the final claim is false without, or a definition that carries no evidence of its own. "Intentional" or "retained from a prior referee round" records history, not a reason.

### Routine corrections

Apply [Fixing a review finding](scientific-writing.md#fixing-a-review-finding), [revision fidelity](scientific-writing.md#revision-fidelity), and [editorial compliance](#editorial-compliance) within the scope of the diagnosed issue. After corrections, perform one verification read; do not iterate toward a style or detector score.

### Original and revision comparison

When comparing an original with a revision, check [revision fidelity](scientific-writing.md#revision-fidelity) and report exact differences and unresolved risks. This semantic inspection neither proves equivalence nor decides whether evidence supports a changed scientific claim; send claim support to Review's Result lens and unresolved source authority to Research.

## Reader-facing identifiers

Apply the [reader-outside-the-project principle](scientific-writing.md#scientific-prose). A warning is a judgment call, not proof that a scientific label is wrong.

Run:

```bash
python3 <plugin>/kit/check_prose.py --root <project> [--config <personal.toml>] [--claims] <sources>
```

where `<plugin>` is the directory holding `skills/`, on explicit sources including manuscript files, figure scripts, and deck `.tex`/`.pptx` files. Use the printed reference for each advisory. The CLI follows literal `\input` and `\include` commands; name separate supplements as scan inputs. The same channel carries code-style print forms ([numbers in print](scientific-writing.md#equations-quantities-and-units)) and roundoff-scale detail ([fitness for purpose](../../kit/CONTRACT.md#fitness-for-purpose)). Advisories never change CLI exit status or block the Stop hook; terminology violations still do. Because the Stop hook scans only files changed in the session and may miss script-generated outputs, run the explicit scan before delivery.

The scan opens with an **Editorial Health Summary** when it finds repeated qualifiers, caveat endings by section, unanchored paragraphs (with `--claims`), internal residue (identifiers, slugs, meta-commentary, and hand-set formulas), or long raw tables in a supplement. Read it first; the individual advisories follow with their locations. Names set as inline code, or called a command or script, document the software and are not reported as slugs. Funding, acknowledgment, availability, and similar back matter closes no argument, so its endings are not reported.

Only explicit owner approval can exempt an exact run/fit label or internal slug. In the named `STYLE.md` section, use semicolon-separated repository-relative paths/globs in both `Sources:` and `Scope`, and a nonempty `Authority` (see [Standing editorial decisions](#standing-editorial-decisions)). Both `Sources:` and `Scope` must match. Approval is case-sensitive and exact (`F4` does not approve `F4-0`) and cannot suppress issue/path/hash findings or terminology failures. Missing `STYLE.md` implies no approvals; malformed approval rows warn and suppress nothing; external editorial pointers require semantic inspection and are not followed automatically.

Extraction is deliberately bounded: TeX uses line-based command stripping and `begin`/`end` tracking (multiline arguments and custom macros require assembled-document inspection); Markdown/Quarto keeps visible link text, quoted prose, and simple monospace labels while hiding code, math, and non-caption metadata; Python inspects literal text at figure-label calls without executing code (dynamic expressions and syntax errors emit incomplete-scan advisories); PowerPoint joins text runs in slide paragraphs and table cells (malformed archives warn). Images, embedded chart/SmartArt labels, notes, and macro-expanded text require visual inspection even when the scan is quiet. Executable patterns live only in `check_prose.py`; this section owns the editorial rule and approval requirements.

## Editorial compliance

Check applicable standing editorial decisions in ordinary revisions against the edited material. At the [final checkpoint](manuscript-checkpoint.md#final-manuscript-checkpoint), Prose checks the assembled document, including supplement, figures, and tables. Report exact violations with source identifier, record path, scoped decision and authority, consequence, and smallest correction. Missing or ambiguous directions return to authoring or the owner; reviewers do not invent them.

### Project story checkers

When a project keeps a story checker, pin the role of the opening sentence, the order of the points, and the subject of the final paragraph. Exact phrases can change while those relationships hold. Verify that the checker fails when a revision breaks the intended story.

## Journal-idiom calibration

**Calibrate to the journal's accepted papers** (optional): before drafting titles or section structure, or before a referee-style review, extend the [measured model papers](#manuscript-structure-review) to 5–10 recent accepted papers from the target journal, preferring the same paper type. Note title form, claim wording, how limitations are bounded, and referee tone so drafts and reviews use published practice as their scale rather than an imagined ideal that feeds cynical, perpetual **Revise** loops.

Published practice calibrates form and does not excuse a [material finding](#materiality-of-manuscript-findings); the venue package and the [evidence guard](scientific-writing.md#evidence-guard) still govern. Work from the papers themselves, not from memory, and say when they could not be read.

## Manuscript structure review

For a new manuscript, rejected draft, or new target journal, review the structure before writing. The [story-spine read](#story-spine-read) routes other revisions.

Start from the **venue package**, the target journal's current guide for authors: its limits and required statements are requirements, and where it is silent the paper decides. Record those that shape the paper in the document's [STYLE section](#standing-editorial-decisions).

Size the number of independent read-only structure reviewers to the change: several for a new or rejected manuscript, one for a small journal retarget without structural change. Give each the same brief and a distinct identity to judge independently, supplying the target journal, owner-named model papers, prior accepted version, source collection, owner rules, and accepted evidence. Each reviewer returns a diagnosis tracing root cause to planning records, **measured model papers** (owner-named and recent papers of the same type and venue, mapped by headings, model placement, and supplement split — not from memory), a literature plan with existing citation keys, an outline, a jargon list, and only blocking questions.

The accountable lead checks each proposal (citation keys exist in the bibliography, linked PDFs exist, quoted numbers are accurate, claims do not overreach) and merges the strongest supported parts into the task's accepted plan. One writer then rewrites from that plan.

### After the rewrite

Two independent reviewers work in parallel. The science-support reviewer applies Review's Result lens to every displayed number and cited claim against retained files and cited sources, providing exact replacement text, and checks [manuscript reference coverage](manuscript-checkpoint.md#manuscript-reference-coverage), [comparison reconciliation](manuscript-checkpoint.md#comparison-reconciliation), [methods reproducibility](scientific-writing.md#methods-reproducibility), [equations, quantities, and units](scientific-writing.md#equations-quantities-and-units), and [data, code, and software](scientific-writing.md#data-code-and-software). The reader-story reviewer uses `pse-visualize:prose` for the [final manuscript checkpoint](manuscript-checkpoint.md#final-manuscript-checkpoint) and checks the abstract and paragraph placement. Write applies supported corrections, giving science support precedence in a conflict, then follows the [verification read](#routine-corrections).

## Story-spine read

Across the current round, including accumulated routine edits, read the spine when a question, answer, argument order, scope, set of studies, or headline claim changes. Use [structure review](#manuscript-structure-review) before changes to the question, order, scope, or set of studies. Use the [post-rewrite pair](#after-the-rewrite) after a rewrite from a structure plan or a change to the central answer or headline claim.

Trace each promised question from the Introduction to its answer in the Results headings and displays, in order, and reconcile that story with the abstract and Conclusions. Apply the [evidence guard](scientific-writing.md#evidence-guard) to every “each”, “only”, and “confirmed” against the least supportive section or chapter. Apply [methods reproducibility](scientific-writing.md#methods-reproducibility) to the headline deliverable and the [display and caption principles](scientific-writing.md#shared-article-requirements) to central tables so an engineer can use them from the paper alone.

### Subtraction and emphasis pass

**Consolidate before adding again:** each round of local fixes can be correct while their sum buries the paper. Run this pass, instead of another additive patch, when a manuscript has been through two or more revision rounds since its last consolidation, or when an inspection finds repeated qualifiers, caveat endings in the Abstract, Conclusions, or several sections, or a paper that reads as an audit log. The Editorial Health Summary of the [source scan](#reader-facing-identifiers) points to these patterns; its counts are prompts to read, not limits to meet.

1. List each repeated qualifier with every location, and keep the one that defines the term or sets the scope.
2. Remove or shorten the other copies under [revision fidelity](scientific-writing.md#revision-fidelity), and close sections on the finding ([emphasis in proportion](scientific-writing.md#emphasis-in-proportion)).
3. Cut or move the developmental material, and lift the headline results into the positions they earned.
4. Leave the passages that [standing decisions](#standing-editorial-decisions) protect, and return any conflict to the owner.

Prose returns these moves as a plan and Write applies them. The [post-trim guard](manuscript-audits.md#post-trim-guard) then checks the result, because removing a qualifier is a scientific edit.

## Storyline report

Reviewers report each mismatch with its location and consequence within their assignment. The lead alone closes the round with one report from the assembled manuscript and applicable reviews, marking undecided entries:

- **Claim:** what the paper claims from the abstract and Conclusions alone.
- **Research questions:** the questions posed in the Introduction.
- **Match:** whether the claim answers those questions, naming any mismatch.
- **Opening and ending:** the abstract's opening point and gap, the paper's closing point, and whether the closing paragraph lands on the [central contribution](scientific-writing.md#argument).
- **Disproportion:** any point given more space than its result supports ([emphasis in proportion](scientific-writing.md#emphasis-in-proportion)).

## Internal referee rounds

Grade a readability-and-proportion row in the referee brief against the [measured model papers](#manuscript-structure-review) (optionally broadened via [journal-idiom calibration](#journal-idiom-calibration)), with a word or page budget when length is at issue. In the writer brief, name the contribution and the points needing a single home under [Fixing a review finding](scientific-writing.md#fixing-a-review-finding). Each request adding material names its destination; the lead triages requests by what the argument needs and reports main-text word count or display count changes when length or display count is at issue. After a second round, the lead checks the [subtraction and emphasis](#subtraction-and-emphasis-pass) triggers before briefing another.

### Materiality of manuscript findings

**A finding must change something a reader relies on:** [fitness for purpose](../../kit/CONTRACT.md#fitness-for-purpose) applies to review findings as it does to numbers. A finding justifies **Revise**, or a required correction, only if it changes scientific truth, reproducibility, a claim boundary, or reader comprehension, and it says which. Omit other points, such as preferred wording, or list them once as non-blocking. A reviewer rewarded for finding something always finds something, so without this bar a mature manuscript never finishes.

**Bound once, then trust the bound:** do not recommend a defensive qualifier that repeats a scope boundary already stated cleanly in Methods or Scope. Ask for a local restatement only when the claim, read in place, would be false without it, and name the misreading.

When no material finding remains, return the clean verdict, **Supported** or `PSE prose is clear.`, with any non-blocking notes after it. A clean verdict on a strong paper is a complete review.

## Writing retrospective

When a requested session retrospective examines manuscript, report, or deck drafting and revision, `pse-visualize:write` or `pse-visualize:prose` identifies missed [writing principles](scientific-writing.md), [structure or story-spine triggers](#story-spine-read) that did not fire, and gaps in [`STYLE.md` coverage](#standing-editorial-decisions). Trace every candidate to a concrete moment in the session, prefer deterministic checks or scoped `STYLE.md` rows over extra steering prose, and change nothing until the author picks a fix. Route claim-support or numerical gaps to `pse:review` or `pse:audit` when installed (otherwise inspect retained evidence and [`analyses/authority.json`](../../kit/CONTRACT.md#analysis-authority) directly).

## Terms

**Manuscript**:
An author-controlled raw-LaTeX or Quarto article that selects supported results and presents one continuous scientific argument from abstract through conclusion.

**Story-spine read**:
Tracing each promised question from the Introduction to its answer in the Results headings and displays, in order, and reconciling that story with the abstract and Conclusions ([#story-spine-read](#story-spine-read)).

**Final checkpoint**:
The pre-submission inspection binding editorial compliance, claim and reference coverage, visual QA, and `pse-visualize:prose` cohesion review to one source revision ([manuscript-checkpoint](manuscript-checkpoint.md#final-manuscript-checkpoint)).

**Plotting**:
Rendering a figure from retained values and explicit visual semantics ([plotting](plotting.md)); it is not the numerical analysis that generated those values.
