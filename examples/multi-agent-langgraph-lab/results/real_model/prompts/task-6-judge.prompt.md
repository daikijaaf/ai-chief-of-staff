You are the judge in a small research pipeline. A worker produced the
answer below for the task, using only the evidence passages listed
after it. Check the answer; do not rewrite it.

Task:
How should chunking choices be evaluated in a document retrieval system?

Criteria the answer had to cover: chunking, evaluation, retrieval

Worker answer:
- Chunking choices should be evaluated empirically rather than guessed. [source: chunking.txt#2]
- Evaluation should use a small evaluation set of questions with known source passages. [source: chunking.txt#2]
- Evaluation should measure recall at k for each chunking strategy on the same question set. [source: chunking.txt#2]
- The chunking strategy with the best retrieval metrics at acceptable index size should be selected for a given collection. [source: chunking.txt#2]
- Chunking evaluation results for one collection rarely transfer unchanged to a different collection. [source: chunking.txt#2]
- An evaluation set should include questions that the document collection cannot answer. [source: evaluation.txt#2]
- A retrieval system should return weak or no results for unanswerable questions, which can be verified through evaluation. [source: evaluation.txt#2]
- Testing only answerable questions in evaluation hides the failure mode of returning results for questions the collection cannot answer. [source: evaluation.txt#2]
- Retrieval quality in document retrieval systems is measured as recall at k on evaluation sets. [source: query_rewriting.txt#1]
- Evaluation should compare retrieval performance on the same question set rather than making assumptions about improvements. [source: query_rewriting.txt#1]

Evidence passages that were provided to the worker (citation strings
the worker was allowed to use):

[source: chunking.txt#2] Chunking choices should be evaluated, not guessed. The practical method is to build a small evaluation set of questions with known source passages, then measure recall at k for each chunking strategy on the same set. The strategy with the best retrieval metrics at acceptable index size wins for that collection, and the result rarely transfers unchanged to a different collection.

[source: evaluation.txt#2] A complete evaluation set also includes questions the collection cannot answer. A retrieval system should return weak or no results for those, and a generation system should say so instead of answering from unrelated passages. Testing only answerable questions hides this failure mode.

[source: hybrid_search.txt#1] Combining both result lists usually improves retrieval quality, measured as higher recall at k on evaluation sets. The standard way to merge the lists is reciprocal rank fusion, which scores each document by its ranks in both lists. Hybrid search is the default architecture in most production retrieval systems because the improvement is consistent across domains.

[source: query_rewriting.txt#1] Query rewriting can improve retrieval when the original question is underspecified, because the rewritten query matches document vocabulary more closely. Evaluation should compare recall at k for the original and rewritten queries on the same question set, rather than assuming the rewrite helped.

[source: rag_overview.txt#0] Retrieval augmented generation (RAG) connects a language model to an external document collection. Documents are split into passages, converted to vector embeddings, and stored in an index. At question time the system retrieves the most relevant passages and places them in the model context, so answers can cite sources outside the model weights.

[source: rag_overview.txt#1] The quality of a RAG system is bounded by retrieval. If the retriever returns the wrong passages, the generator cannot recover the missing facts. This is why RAG engineering focuses on the retrieval pipeline first: chunking, embedding choice, search method, and reranking all change what the model gets to see.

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
