You are the judge in a small research pipeline. A worker produced the
answer below for the task, using only the evidence passages listed
after it. Check the answer; do not rewrite it.

Task:
How does hybrid search improve retrieval in a RAG system, and what trade-offs does it introduce?

Criteria the answer had to cover: hybrid search, retrieval quality, trade-offs

Worker answer:
- Hybrid search combines keyword search (such as BM25) with vector search to retrieve documents, addressing complementary weaknesses: keyword search finds rare names and codes that embeddings blur, while vector search finds paraphrases that share no exact words with the query. [source: hybrid_search.txt#0]

- Hybrid search improves retrieval quality by combining result lists from both methods, which usually increases recall at k on evaluation sets. [source: hybrid_search.txt#1]

- The standard method for merging hybrid search results is reciprocal rank fusion, which scores each document by its ranks in both lists. [source: hybrid_search.txt#1]

- Hybrid search is the default architecture in most production retrieval systems because the improvement in retrieval quality is consistent across domains. [source: hybrid_search.txt#1]

- A key trade-off of hybrid search is increased complexity and cost, as two indexes must be built, stored, and kept in sync. [source: hybrid_search.txt#2]

- Hybrid search introduces a latency trade-off because two searches run per query, and tuning the fusion weights adds another evaluation burden. [source: hybrid_search.txt#2]

- For very small collections, a single retrieval method may reach the same recall as hybrid search with far less machinery. [source: hybrid_search.txt#2]

Evidence passages that were provided to the worker (citation strings
the worker was allowed to use):

[source: rag_overview.txt#1] The quality of a RAG system is bounded by retrieval. If the retriever returns the wrong passages, the generator cannot recover the missing facts. This is why RAG engineering focuses on the retrieval pipeline first: chunking, embedding choice, search method, and reranking all change what the model gets to see.

[source: hybrid_search.txt#1] Combining both result lists usually improves retrieval quality, measured as higher recall at k on evaluation sets. The standard way to merge the lists is reciprocal rank fusion, which scores each document by its ranks in both lists. Hybrid search is the default architecture in most production retrieval systems because the improvement is consistent across domains.

[source: hybrid_search.txt#0] Hybrid search combines two retrieval methods: keyword search such as BM25, which matches exact terms, and vector search, which matches semantic similarity between embeddings. Each method misses different documents. Keyword search finds rare names and codes that embeddings blur, while vector search finds paraphrases that share no exact words with the query.

[source: hybrid_search.txt#2] The trade-off of hybrid search is complexity and cost. Two indexes must be built, stored, and kept in sync. Latency grows because two searches run per query, and tuning the fusion weights adds another evaluation burden. For very small collections, a single method may reach the same recall with far less machinery.

[source: rag_overview.txt#0] Retrieval augmented generation (RAG) connects a language model to an external document collection. Documents are split into passages, converted to vector embeddings, and stored in an index. At question time the system retrieves the most relevant passages and places them in the model context, so answers can cite sources outside the model weights.

[source: evaluation.txt#2] A complete evaluation set also includes questions the collection cannot answer. A retrieval system should return weak or no results for those, and a generation system should say so instead of answering from unrelated passages. Testing only answerable questions hides this failure mode.

Check three things:
1. Coverage: does the answer address every criterion, or mark it as
   NO EVIDENCE?
2. Grounding: does every claim bullet carry a citation, and is each
   cited passage plausibly the evidence for that claim?
3. Form: is the answer only claim bullets in the required format,
   with no introduction, conclusion, or extra text?

Reply with exactly these three lines, nothing else:
coverage: pass|fail - <one short reason>
grounding: pass|fail - <one short reason>
form: pass|fail - <one short reason>
