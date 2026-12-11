# Chunking strategy comparison

Same corpus (12 documents, 36 paragraphs), same 41 labeled questions, same retrieval modes; only the splitting rule changes. A question is recalled when a top-5 unit overlaps the question's gold paragraphs (data/gold_paragraphs.json, derived from the chunk-level gold). Measured 2026-12-06, Python standard library only.

| Strategy | Units | Mean unit chars | Mode | Recall@5 | MRR |
| --- | --- | --- | --- | --- | --- |
| structure | 36 | 303 | bm25 | 1.000 | 0.976 |
| structure | 36 | 303 | hybrid | 1.000 | 0.963 |
| fixed | 36 | 304 | bm25 | 1.000 | 0.976 |
| fixed | 36 | 304 | hybrid | 1.000 | 1.000 |
| fixed_overlap | 38 | 356 | bm25 | 1.000 | 0.988 |
| fixed_overlap | 38 | 356 | hybrid | 1.000 | 0.988 |
| parent_child | 74 | 147 | bm25 | 1.000 | 0.976 |
| parent_child | 74 | 147 | hybrid | 1.000 | 0.963 |

## What differed

- bm25: the structure baseline missed no questions (Recall@5 1.000).
- bm25 / fixed: missed no questions; Recall@5 1.000, MRR 0.976 against the baseline's 0.976.
- bm25 / fixed_overlap: missed no questions; Recall@5 1.000, MRR 0.988 against the baseline's 0.976.
- bm25 / parent_child: missed no questions; Recall@5 1.000, MRR 0.976 against the baseline's 0.976.
- hybrid: the structure baseline missed no questions (Recall@5 1.000).
- hybrid / fixed: missed no questions; Recall@5 1.000, MRR 1.000 against the baseline's 0.963.
- hybrid / fixed_overlap: missed no questions; Recall@5 1.000, MRR 0.988 against the baseline's 0.963.
- hybrid / parent_child: missed no questions; Recall@5 1.000, MRR 0.963 against the baseline's 0.963.

Reading: on this corpus the splitting rule did not separate the strategies. Every strategy and mode recalled all 41 questions within the top 5, and MRR stayed between 0.963 and 1.000, a spread of one question moving one rank, which is within noise at 41 questions. The corpus is the reason: each document is about 900 characters and each section is a single short paragraph, so a 400-character fixed window and a section boundary produce nearly the same units (structure and fixed both yield 36 and 36 units of about 300 characters). The comparison harness is in place and the paragraph-level gold supports any future strategy; whether the strategies separate on longer documents is not measured here.
