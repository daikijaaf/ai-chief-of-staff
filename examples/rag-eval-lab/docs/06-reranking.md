# Reranking Retrieved Results

## The Two Stage Pattern
Reranking adds a second scoring pass after initial retrieval. The first stage retrieves a generous candidate set, for example twenty passages. The reranker then scores those candidates more carefully and keeps the best few, for example five, for the final answer.

## What a Reranker Scores
A dedicated rerank model reads the question and one candidate together and outputs a relevance score, which is more accurate than comparing separate vectors. A lightweight reranker can combine signals instead: vector cosine, keyword score, and a bonus when the exact phrase of the question appears in the passage.

## Cost and Benefit
Reranking costs extra computation on every question, so it is applied only to the candidate set, never to the whole corpus. Its benefit shows up in the top positions of the ranking, which is exactly where metrics such as MRR are sensitive.
