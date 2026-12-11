# Evaluation results

| Mode | Recall@5 | MRR | Unanswerable handled |
| --- | --- | --- | --- |
| bm25 | 1.000 | 1.000 | 0.364 |
| tfidf | 1.000 | 1.000 | 0.545 |
| hybrid | 1.000 | 1.000 | 0.364 |
| hybrid_rewrite | 1.000 | 0.988 | 0.364 |
| hybrid_rewrite_rerank | 1.000 | 0.988 | 0.364 |
| lsa | 1.000 | 0.939 | 0.364 |

Stage-1 outcomes (chunk-level gold, data/gold_chunks.json):

| Mode | Citation in gold (41) | Correct refusal (11) | Outcome (52) | Outcome tuning (26) | Outcome confirmation (26) |
| --- | --- | --- | --- | --- | --- |
| bm25 | 0.951 | 0.364 | 0.827 | 0.808 | 0.846 |
| tfidf | 0.902 | 0.545 | 0.827 | 0.808 | 0.846 |
| hybrid | 0.927 | 0.364 | 0.808 | 0.769 | 0.846 |
| hybrid_rewrite | 0.902 | 0.364 | 0.788 | 0.769 | 0.808 |
| hybrid_rewrite_rerank | 0.902 | 0.364 | 0.788 | 0.769 | 0.808 |
| lsa | 0.805 | 0.364 | 0.712 | 0.692 | 0.731 |

LSA vs BM25, per labeled question (first gold-chunk rank, top 5):

- LSA ranked the gold chunk higher on 0 questions: []
- BM25 ranked the gold chunk higher on 7 questions: [1, 2, 9, 22, 29, 30, 34]
- Same rank on 34 questions; both missed the gold chunk in the top 5 on 0 questions.
