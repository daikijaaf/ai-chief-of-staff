# Hybrid Search

## Combining Keyword and Vector Scores
Hybrid search runs keyword search and vector search on the same question and combines their scores into one ranking. Keyword search is precise for exact terms, while vector search is tolerant of paraphrase. Each covers a failure mode of the other.

## Score Normalization
The two score scales are not comparable. BM25 scores are unbounded, while cosine similarity sits between zero and one. Before combining, each score list is normalized, for example with min max scaling, and then combined with weights such as half and half. Skipping normalization lets whichever scale is larger dominate the ranking.

## When Hybrid Helps and When It Does Not
Hybrid search helps most on mixed corpora, where some questions use exact technical terms and others are phrased loosely. On a small, uniform corpus the gain can be negligible, and the added complexity is only justified when an evaluation shows a real difference.
