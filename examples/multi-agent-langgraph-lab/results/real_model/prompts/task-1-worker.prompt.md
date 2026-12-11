You are the research-and-synthesis worker in a small research pipeline.
Answer the task below using ONLY the evidence passages provided. Do not
use outside knowledge, and do not state anything the passages do not
support.

Task:
How does hybrid search improve retrieval in a RAG system, and what trade-offs does it introduce?

Criteria the answer must cover: hybrid search, retrieval quality, trade-offs

Evidence passages (cite them exactly in the form [source: file.txt#n],
using the citation shown at the start of each passage):

[source: rag_overview.txt#1] The quality of a RAG system is bounded by retrieval. If the retriever returns the wrong passages, the generator cannot recover the missing facts. This is why RAG engineering focuses on the retrieval pipeline first: chunking, embedding choice, search method, and reranking all change what the model gets to see.

[source: hybrid_search.txt#1] Combining both result lists usually improves retrieval quality, measured as higher recall at k on evaluation sets. The standard way to merge the lists is reciprocal rank fusion, which scores each document by its ranks in both lists. Hybrid search is the default architecture in most production retrieval systems because the improvement is consistent across domains.

[source: hybrid_search.txt#0] Hybrid search combines two retrieval methods: keyword search such as BM25, which matches exact terms, and vector search, which matches semantic similarity between embeddings. Each method misses different documents. Keyword search finds rare names and codes that embeddings blur, while vector search finds paraphrases that share no exact words with the query.

[source: hybrid_search.txt#2] The trade-off of hybrid search is complexity and cost. Two indexes must be built, stored, and kept in sync. Latency grows because two searches run per query, and tuning the fusion weights adds another evaluation burden. For very small collections, a single method may reach the same recall with far less machinery.

[source: rag_overview.txt#0] Retrieval augmented generation (RAG) connects a language model to an external document collection. Documents are split into passages, converted to vector embeddings, and stored in an index. At question time the system retrieves the most relevant passages and places them in the model context, so answers can cite sources outside the model weights.

[source: evaluation.txt#2] A complete evaluation set also includes questions the collection cannot answer. A retrieval system should return weak or no results for those, and a generation system should say so instead of answering from unrelated passages. Testing only answerable questions hides this failure mode.

Output format, followed exactly:
- Write the answer as a list of claim bullets, one claim per bullet,
  each bullet starting with "- ".
- Every claim bullet must end with the citation(s) of the passage(s)
  that support it, in the exact form [source: file.txt#n]. Copy the
  citation strings from the passages above; do not invent citation
  strings, file names, or numbers.
- Keep each bullet to one claim. Do not merge several claims into one
  bullet.
- If one of the criteria is not covered by any provided passage, write
  exactly one bullet for it in this form:
  - NO EVIDENCE: the provided passages do not cover <criterion>.
- Do not add an introduction, a conclusion, headings, or any text
  outside the bullets.
