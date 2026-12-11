You are the judge in a small research pipeline. A worker produced the
answer below for the task, using only the evidence passages listed
after it. Check the answer; do not rewrite it.

Task:
Why is reranking used after initial retrieval, and how is its effect measured?

Criteria the answer had to cover: reranking, retrieval, evaluation metrics

Worker answer:
- Reranking is used after initial retrieval because the first stage retrieves a broad candidate set using a fast method, and a reranking model then reads each candidate with the query to produce a more accurate relevance score. [source: reranking.txt#0]

- Reranking keeps only the top few passages after producing more accurate relevance scores. [source: reranking.txt#0]

- The effect of reranking is measured by comparing retrieval metrics with and without the reranking stage on the same evaluation set. [source: reranking.txt#2]

- Mean reciprocal rank and recall at 5 are common evaluation metrics for measuring the effect of reranking. [source: reranking.txt#2]

- If reranking does not move the retrieval metrics, the added latency and cost are not justified for that collection. [source: reranking.txt#2]

Evidence passages that were provided to the worker (citation strings
the worker was allowed to use):

[source: reranking.txt#2] The effect of reranking is measured by comparing retrieval metrics with and without the reranking stage on the same evaluation set. Mean reciprocal rank and recall at 5 are common choices. If reranking does not move these metrics, the added latency and cost are not justified for that collection.

[source: reranking.txt#0] Reranking is a second scoring pass applied after initial retrieval. The first stage retrieves a broad candidate set, typically 20 to 100 passages, using a fast method. A reranking model then reads each candidate together with the query and produces a more accurate relevance score, and the top few passages are kept.

[source: chunking.txt#2] Chunking choices should be evaluated, not guessed. The practical method is to build a small evaluation set of questions with known source passages, then measure recall at k for each chunking strategy on the same set. The strategy with the best retrieval metrics at acceptable index size wins for that collection, and the result rarely transfers unchanged to a different collection.

[source: hybrid_search.txt#1] Combining both result lists usually improves retrieval quality, measured as higher recall at k on evaluation sets. The standard way to merge the lists is reciprocal rank fusion, which scores each document by its ranks in both lists. Hybrid search is the default architecture in most production retrieval systems because the improvement is consistent across domains.

[source: rag_overview.txt#2] RAG systems need evaluation at two levels. Retrieval evaluation checks whether the right passages were found, using metrics such as recall at k and mean reciprocal rank. Answer evaluation checks whether the final response is supported by the retrieved passages and cites them correctly.

[source: evaluation.txt#0] Evaluation of retrieval systems starts with a question set where the correct source passages are known. Recall at k measures the fraction of relevant passages that appear in the first k results. Mean reciprocal rank measures how high the first relevant passage ranks. Both are computed per question and averaged.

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
