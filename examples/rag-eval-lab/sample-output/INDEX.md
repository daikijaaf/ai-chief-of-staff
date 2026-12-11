# Sample output index

Everything listed here is the real output of runs executed on
2026-12-06 with Python 3.12. The project uses only the standard
library, so these commands run exactly as shown after a clone.

## What was run

```
python -m rag_eval_lab evaluate
python -m rag_eval_lab ask "How does BM25 scoring work with rare terms?"
python -m rag_eval_lab ask "How do I renew my driving licence?"
python -m rag_eval_lab ask "What is the price of a vector database subscription?"
```

## Files

| File | What it is | Headline result |
| --- | --- | --- |
| `evaluate-console-output.txt` | The comparison table exactly as printed by `evaluate` | Recall@5 1.000 for all modes; unanswerable handling now separates the modes (0.364 to 0.545) |
| `ask-examples.md` | Console output of the three `ask` commands | The BM25 question returns the BM25 document at rank 1 (score 0.388); the driving licence question is refused; the vector database price question is wrongly cited (score 0.246) because its vocabulary overlaps the corpus |
| `../results/eval_results.md` | The evaluation table written by `evaluate` (kept in `results/`) | Same figures as the console output |
| `../results/eval_results.json` | The same evaluation in machine readable form, per mode | Same figures as the console output |

## Headline results

- Corpus: 12 documents, 36 chunks; 41 labeled questions and 11
  unanswerable questions. The question set was expanded on 2026-12-06
  with 5 answerable questions that require distinguishing similar
  documents and 7 unanswerable questions whose vocabulary deliberately
  overlaps the corpus.
- Recall@5 is 1.000 for all five modes. MRR is 1.000 for bm25, tfidf
  and hybrid, and 0.988 for the two rewrite modes.
- Unanswerable handling separates the modes for the first time:
  tfidf refuses 6 of 11 (0.545); the other four modes refuse only the
  4 clearly unrelated questions (0.364) and cite an irrelevant
  document for all 7 overlapping questions.
