You are the research-and-synthesis worker in a small research pipeline.
Answer the task below using ONLY the evidence passages provided. Do not
use outside knowledge, and do not state anything the passages do not
support.

Task:
Why is reranking used after initial retrieval, and how is its effect measured?

Criteria the answer must cover: reranking, retrieval, evaluation metrics

Evidence passages (cite them exactly in the form [source: file.txt#n],
using the citation shown at the start of each passage):

[source: reranking.txt#2] The effect of reranking is measured by comparing retrieval metrics with and without the reranking stage on the same evaluation set. Mean reciprocal rank and recall at 5 are common choices. If reranking does not move these metrics, the added latency and cost are not justified for that collection.

[source: reranking.txt#0] Reranking is a second scoring pass applied after initial retrieval. The first stage retrieves a broad candidate set, typically 20 to 100 passages, using a fast method. A reranking model then reads each candidate together with the query and produces a more accurate relevance score, and the top few passages are kept.

[source: chunking.txt#2] Chunking choices should be evaluated, not guessed. The practical method is to build a small evaluation set of questions with known source passages, then measure recall at k for each chunking strategy on the same set. The strategy with the best retrieval metrics at acceptable index size wins for that collection, and the result rarely transfers unchanged to a different collection.

[source: hybrid_search.txt#1] Combining both result lists usually improves retrieval quality, measured as higher recall at k on evaluation sets. The standard way to merge the lists is reciprocal rank fusion, which scores each document by its ranks in both lists. Hybrid search is the default architecture in most production retrieval systems because the improvement is consistent across domains.

[source: rag_overview.txt#2] RAG systems need evaluation at two levels. Retrieval evaluation checks whether the right passages were found, using metrics such as recall at k and mean reciprocal rank. Answer evaluation checks whether the final response is supported by the retrieved passages and cites them correctly.

[source: evaluation.txt#0] Evaluation of retrieval systems starts with a question set where the correct source passages are known. Recall at k measures the fraction of relevant passages that appear in the first k results. Mean reciprocal rank measures how high the first relevant passage ranks. Both are computed per question and averaged.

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
