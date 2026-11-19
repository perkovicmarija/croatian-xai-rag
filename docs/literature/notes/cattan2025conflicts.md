# cattan2025conflicts: DRAGged into Conflicts (CONFLICTS)

Cattan et al., arXiv 2506.08500 (2025). PDF read.

## What they do
Taxonomy of knowledge conflicts in retrieved sources and the expected model behaviour for each;
benchmark CONFLICTS.

## Data
458 queries from existing datasets with conflicts (after removing 18 with no relevant sources):
no conflict 161, complementary information 115, conflicting opinions 115, outdated information 62,
misinformation 5; 297 of 458 (65%) conflicting.

## Method
Each query labelled with a conflict type and the expected behaviour [CITATION NEEDED: who labelled; check the PDF]; an LLM judges whether responses
follow the expected behaviour; prompting variants including explicit reasoning about conflicts.

## Main results (from the PDF)
Prompting models to reason explicitly about the conflict significantly improves response quality
and appropriateness, but substantial room for improvement remains. Exact scores: [CITATION
NEEDED: copy from the tables if cited].

## How we differ
Our conflicts come from official amendments and labelled synthetic edits with known gold answers;
we measure abstention and explanation faithfulness, not only response appropriateness.

## What we can adopt
- Their taxonomy to label our natural cases (outdated vs conflicting vs complementary).
- "Expected behaviour per conflict type" as the rule for when abstention vs a qualified answer is
  correct in S2/S3.
