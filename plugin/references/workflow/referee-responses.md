# Referee responses and cover letters

## Peer-review rebuttal and response to referees

A response to referees follows **answer, then show** (Noble 2017) and treats peer review as a structured scientific audit rather than a prose exercise:

1. **Decompose every referee report into an atomic comment table.** Split compound paragraphs into numbered items (e.g., `R1.1`, `R1.2`, `R2.1`) and classify each item before editing:

| ID | Category | Action required | Target location | Disposition |
|---|---|---|---|---|
| `R1.1` | New computation | Re-run flash grid with updated binary parameters | Section 3.2, Table 2 | Completed |
| `R1.2` | Clarity | State mass vs. molar basis in caption | Figure 4 caption | Completed |
| `R2.1` | Scope dispute | Keep isothermal scope; cite adiabatic bound | Section 2.1, p. 4 | Declined with evidence |

2. **Complete all new runs and manuscript edits before drafting replies.** Never write a rebuttal reply that promises an unfinished calculation or cites a preliminary number. Reconcile every revised figure, table, and equation against retained outputs first, then apply [Fixing a review finding](scientific-writing.md#fixing-a-review-finding) so each requested addition lands in one home (main text or supplement) without duplicating claims.
3. **Answer directly in sentence 1 and give an exact location pointer.** Quote each atomic comment verbatim. Open the response with a one-sentence direct answer (`We agree and updated ...` or `We kept ... because ...`), summarize the scientific evidence, give the exact manuscript locator (section, page, line, figure, or table), and quote the revised wording when concise.
4. **Disagree respectfully with evidence.** When declining a requested change or additional calculation, state the physical, mathematical, or scope reason clearly, cite supporting numbers or published literature, and clarify the manuscript text at the point that prompted the question so future readers do not hit the same ambiguity.
5. **Verify the diff with `latexdiff`.** Generate and compile a tracked-changes PDF against the submitted revision (`latexdiff submitted.tex revised.tex > diff.tex`) and confirm that every change promised in the response letter appears in the rendered diff with matching numbers, notation, and labels.

## Cover letters

A cover letter gives the editor a short summary, not a copy of the abstract: why this journal, what is new, and what the editor needs to route the paper (ACS Guide 2.4.4). For a resubmission, open with the manuscript ID and a concise summary of the principal revisions.
