You are the research-and-synthesis worker in a small research pipeline.
Answer the task below using ONLY the evidence passages provided. Do not
use outside knowledge, and do not state anything the passages do not
support.

Task:
How should chunking choices be evaluated in a document retrieval system?

Criteria the answer must cover: chunking, evaluation, retrieval

Evidence passages (cite them exactly in the form [source: file.txt#n],
using the citation shown at the start of each passage):

[source: chunking.txt#2] Chunking choices should be evaluated, not guessed. The practical method is to build a small evaluation set of questions with known source passages, then measure recall at k for each chunking strategy on the same set. The strategy with the best retrieval metrics at acceptable index size wins for that collection, and the result rarely transfers unchanged to a different collection.

[source: evaluation.txt#2] A complete evaluation set also includes questions the collection cannot answer. A retrieval system should return weak or no results for those, and a generation system should say so instead of answering from unrelated passages. Testing only answerable questions hides this failure mode.

[source: hybrid_search.txt#1] Combining both result lists usually improves retrieval quality, measured as higher recall at k on evaluation sets. The standard way to merge the lists is reciprocal rank fusion, which scores each document by its ranks in both lists. Hybrid search is the default architecture in most production retrieval systems because the improvement is consistent across domains.

[source: query_rewriting.txt#1] Query rewriting can improve retrieval when the original question is underspecified, because the rewritten query matches document vocabulary more closely. Evaluation should compare recall at k for the original and rewritten queries on the same question set, rather than assuming the rewrite helped.

[source: rag_overview.txt#0] Retrieval augmented generation (RAG) connects a language model to an external document collection. Documents are split into passages, converted to vector embeddings, and stored in an index. At question time the system retrieves the most relevant passages and places them in the model context, so answers can cite sources outside the model weights.

[source: rag_overview.txt#1] The quality of a RAG system is bounded by retrieval. If the retriever returns the wrong passages, the generator cannot recover the missing facts. This is why RAG engineering focuses on the retrieval pipeline first: chunking, embedding choice, search method, and reranking all change what the model gets to see.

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
