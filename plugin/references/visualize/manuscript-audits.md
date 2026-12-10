# Late-stage manuscript audits

Use these two read-only audits on a mature document whose question, argument order, and results are settled; otherwise start with [structure review](manuscript-review.md#manuscript-structure-review). Prose returns a plan, `pse-visualize:write` applies it, and the [post-trim guard](#post-trim-guard) checks the edit. Neither audit replaces the [final manuscript checkpoint](manuscript-checkpoint.md#final-manuscript-checkpoint).

**Standing decisions outrank trims:** read the applicable [`STYLE.md` decisions](manuscript-review.md#standing-editorial-decisions) first. When a proposal would change or waive one, cite the exact row, mark the proposal `owner approval required`, and keep it out of the moves Write may apply directly. An audit measures length and flow; it cannot see why the owner settled a choice.

## Story-tightness audit

**Inputs:** the complete assembled manuscript with its displays and captions, the supplement (to find buried results), the target venue, the [scientific writing principles](scientific-writing.md), and the standing decisions. Name any missing input and the conclusions it limits.

**Constructive stance:** read optimistically, not cynically, as a colleague who wants a strong paper's contributions to shine. Mark a strong paragraph `Clean / strong` and move on. A reader told to hunt for defects invents them in clean paragraphs, and fixing those flattens the best prose. Report a real error plainly; optimism governs emphasis, not accuracy.

**Every paragraph, in full:** read every section and paragraph, keyed by its [`% P:` identifier](latex-layout-and-qa.md#make-paragraphs-and-sentences-inspectable) or, without one, its file and line range. Sampling misses the slow stretches between memorable passages.

Return four parts:

1. **Story arc and verdict:** how the argument moves from Abstract to Conclusions, what makes it compelling for the venue, whether it needs light polish or deeper rework, and the single most valuable tightening move.
2. **Protect list and hidden highlights:** the passages, transitions, and physical insights to keep, each marked verbatim or structural; then strong results buried in tables, limitations, or the supplement that deserve a brief lift into main-text prose. Give each result's location and hold the proposed lift to the [evidence guard](scientific-writing.md#evidence-guard).
3. **Story map:** one row per paragraph, grouped by section, giving its identifier, story role in one sentence, what works well, and its weakness (minutiae, filler, or development jargon) or `Clean / strong`.
4. **Top priorities:** the 5–8 most valuable trims and polish moves, ranked, or fewer when fewer are real. Look for runs of bookkeeping, prose that reads a table back, inventories of searches or grids, and development chronology. Give each its paragraph identifiers and any `owner approval required` mark.

**Consensus separates problems from taste:** when the assignment calls for more than one reader, give 2–3 independent read-only reviewers the identical brief, across model families when available, and keep their reports separate until all return. The lead merges the maps and tags each finding with its agreement: `[3/3]`, `[2/3]`, or `[single-reviewer]` (`[2/2]` for a pair). Rank shared findings first and present single-reviewer findings as options. When one reviewer protects a passage another would trim, show both views. Agreement measures how the paper reads, not whether its claims are supported.

## Supplement page-budget audit

**Compiled pages are the budget:** measure page footprints in the compiled supplement, because source length hides float pages, whitespace, and wide tables.

**Inputs:** the compiled supplement PDF with its `.aux` and `.toc` files, built from the source revision under audit; every main-text cross-reference into the supplement (`\ref`, `\cref`, and typed pointers such as “Table S3”); the contents of the companion data deposit; comparable published supplements from the target venue, [measured rather than remembered](manuscript-review.md#manuscript-structure-review); and the standing decisions. If the PDF is missing or stale, request a build from the document's renderer before assigning pages. Treat an item as deposited only after finding it in the deposit itself at the printed precision or better.

Return four parts:

1. **Page-budget diagnosis:** page share by block, the causes of bloat, and a target page range with the measured supplements behind it. Common causes are one row per fixed, tied, or definitional parameter, the same values printed twice, half-empty float pages, dense number prose, uncited sections, and copies of deposited data. The range guides the plan and is not a pass/fail limit.
2. **Item table:** every section, table, and figure, with these columns:

   | Label | PDF pages | Cited by main paper | Bucket | Reason | Pages saved |
   |---|---|---|---|---|---|
   | Table S4 | 11–13 | Yes: Methods, model parameters | Compress | Tied rows follow one stated rule | 1.5 |

   Cited is `Yes` with the location, or `No`. The bucket is **Keep**, **Compress**, **Deposit-only**, or **Cut**. Saved pages are estimates until the trimmed supplement is rebuilt.
3. **Two-tier pruning plan:** tiers sort trims by whether they could lose **needed information**, meaning anything a scientific claim, its reproduction, or a referee obligation depends on, so safe savings need not wait for decisions.
   - **Tier 1, zero-risk:** no needed information is lost, the main text stays unchanged, and no standing decision is touched. Candidates are uncited items that carry no needed information, fixed or tied rows replaced by a rule that states their exact values, duplicate printings, layout and whitespace recovery, bibliography typography, and accounts of abandoned development work that no claim rests on.
   - **Tier 2, owner approval:** everything else, including deeper cuts, table merges that need main-text pointer updates, full tables or worked examples moved to the deposit, and any waived `STYLE.md` row, each cited explicitly. List these as separate decisions with their savings and cost to the reader. Write applies only those the owner approves.
4. **What to protect:** needed information, such as governing equations, check values, identifiability and stability diagnostics, and content a referee requested, above all where the sealed deposit does not already hold it. Absence from the deposit alone does not protect an item. Being uncited does not make an item disposable: when [methods reproducibility](scientific-writing.md#methods-reproducibility) needs it, keep it and propose the missing main-text pointer.

## Post-trim guard

**A trim is a scientific edit until checked:** after `pse-visualize:write` applies a story-tightness or supplement-pruning plan, an independent `pse:review` pass when installed (otherwise a separate read-only verification of every trimmed value, qualifier, parameter, and cross-reference against retained files and the deposit) is mandatory before merge or submission, even when every edit looked like wording. The reviewer neither wrote the plan nor applied it. Shortening removes the details that carry meaning, and the result still reads well, so a cohesion read does not catch the loss.

Compare the pre-trim and post-trim sources, including deletions, and check the trimmed documents against the retained results and the deposit:

- **Numbers and units:** every kept or moved value matches its retained source in value, sign, unit, and basis.
- **Qualifiers and subset boundaries:** each claim keeps the conditions, populations, exclusions, and grid definitions that make it true ([revision fidelity](scientific-writing.md#revision-fidelity)).
- **Full-precision parameters:** every input needed to repeat a calculation, including constants such as molar masses, remains printed or deposited at the precision the calculation needs. A rule that replaces rows reproduces each removed value.
- **Cross-references:** every main-text and supplement pointer resolves to an item that still contains what the sentence promises, and every `Deposit-only` item is in the deposit version the paper cites.

Report each loss with its location, the original content, and the smallest restoration. Write restores it, and Review rechecks the affected passages. The trim is ready when no loss remains open. If no independent reviewer is available, report the guard as pending.
