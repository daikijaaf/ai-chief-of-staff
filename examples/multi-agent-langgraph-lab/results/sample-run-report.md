# Sample run report

Full console output of one pipeline run, recorded on 2026-12-06.

Command:

```
python -m multi_agent_lab run "How does hybrid search improve retrieval in a RAG system, and what trade-offs does it introduce?" --criteria "hybrid search,retrieval quality,trade-offs"
```

Headline result: all three workers succeeded on their first attempt and
the Judge scored the run 9/9. The unedited output follows.

---

```
=== Run log ===
- planner: criteria fixed as ['hybrid search', 'retrieval quality', 'trade-offs']
- worker analysis: attempt 1 succeeded
- worker critique: attempt 1 succeeded
- worker research: attempt 1 succeeded
- Judge: total rubric score 9/9.
- Judge: research: completeness=pass, citations=pass, structure=pass.
- Judge: analysis: completeness=pass, coverage=pass, structure=pass.
- Judge: critique: premise_check=pass, attacks_only=pass, specificity=pass.

=== Final output ===
Task: How does hybrid search improve retrieval in a RAG system, and what trade-offs does it introduce?

## Research
Retrieved 3 passage(s) for the task.
- [source: rag_overview.txt#1] The quality of a RAG system is bounded by retrieval. If the retriever returns the wrong passages, the generator cannot recover the missing facts. This is why RAG engineering focuses on the retrieval pipeline first: chunking, embedding choice, search method, and reranking all change what the model gets to see.
- [source: hybrid_search.txt#1] Combining both result lists usually improves retrieval quality, measured as higher recall at k on evaluation sets. The standard way to merge the lists is reciprocal rank fusion, which scores each document by its ranks in both lists. Hybrid search is the default architecture in most production retrieval systems because the improvement is consistent across domains.
- [source: hybrid_search.txt#0] Hybrid search combines two retrieval methods: keyword search such as BM25, which matches exact terms, and vector search, which matches semantic similarity between embeddings. Each method misses different documents. Keyword search finds rare names and codes that embeddings blur, while vector search finds paraphrases that share no exact words with the query.

## Analysis
Analysis against the task criteria:
- Criterion 'hybrid search': addressed. Evidence [source: rag_overview.txt#1] discusses hybrid search directly.
- Criterion 'retrieval quality': addressed. Evidence [source: rag_overview.txt#1] discusses retrieval quality directly.
- Criterion 'trade-offs': addressed. Evidence [source: hybrid_search.txt#2] discusses trade-offs directly.

## Critique
Premise check (attacks only, no supporting evidence collected):
- Premise challenge 1: The task uses 'improve' but names no baseline and no metric, so the improvement claim is unproven as stated.
- Premise challenge 2: The criterion 'hybrid search' is treated as measurable, but the task states no measurement method and no threshold for it.

## Judge verdict
Rubric total: 9/9.
Worker attempts: {'analysis': 1, 'critique': 1, 'research': 1}. Model-call equivalents used: 5.
```
