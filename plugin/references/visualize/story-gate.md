# Story and structure gate

**Approve the deck spine before drafting slides:** drafting a full deck before
confirming audience, scope, and narrative order causes avoidable rewrites.
Before drafting a new deck or structurally revising one, inspect the request,
source, and project decisions, then settle these four questions together,
asking only for material answers the record leaves open:

1. Who is the audience, and will they see a live talk, use the deck for
   committee Q&A, or read it on their own?
2. What is the talk time or slide budget, and what belongs in the main deck
   versus the Q&A backup?
3. What one thesis, engineering decision, or finding should the audience take
   away?
4. Which output and viewer must the deck work in, such as a Beamer PDF, a
   Typst/Touying deck, a Quarto presentation, or an editable PowerPoint for
   Teams?

Return an ordered Story Spine (see
[slide-decks](slide-decks.md#tier-2--story-spine-and-multi-deck-hygiene))
with a proposed title and one-line takeaway for each main slide, plus the
topics in any separately built backup. Ask “Do the slide order and takeaways
carry the thesis, or should any slide be added, moved, or cut?” Wait for
explicit approval before drafting full slides. An approved handoff carries the
brief and spine forward; reuse an already approved spine and ask again only
when the audience, scope, central claim, or argument order changes materially.

A local typo, overflow fix, figure replacement that preserves the takeaway, or
render-only invocation bypasses the interview and approval. A single-slide
change to the central conclusion or argument counts as structural. For new or
substantially reorganized technical reports, `pse-visualize:write` applies the
same decision-frontier rule to the reader, decision, bounds, form, and proposed
report outline. Manuscripts retain their existing
[structure review](manuscript-review.md#manuscript-structure-review).
