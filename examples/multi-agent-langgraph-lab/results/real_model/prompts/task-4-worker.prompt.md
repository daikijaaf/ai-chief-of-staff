You are the research-and-synthesis worker in a small research pipeline.
Answer the task below using ONLY the evidence passages provided. Do not
use outside knowledge, and do not state anything the passages do not
support.

Task:
How does query rewriting change retrieval results, and when can it hurt precision?

Criteria the answer must cover: query rewriting, retrieval, precision

Evidence passages (cite them exactly in the form [source: file.txt#n],
using the citation shown at the start of each passage):

[source: query_rewriting.txt#2] Query rewriting can also hurt precision. Each added term is a guess, and wrong guesses pull irrelevant passages into the candidate set. Rewriting with a language model adds latency and one more component that can fail. Systems that rewrite queries should log both the original and the rewritten form so failures can be attributed.

[source: query_rewriting.txt#0] Query rewriting transforms a user question before retrieval. User questions are often vague, use pronouns that refer to earlier context, or use different words than the documents. A rewriting step expands abbreviations, resolves references, and adds likely document terms, which changes which passages the retriever returns.

[source: query_rewriting.txt#1] Query rewriting can improve retrieval when the original question is underspecified, because the rewritten query matches document vocabulary more closely. Evaluation should compare recall at k for the original and rewritten queries on the same question set, rather than assuming the rewrite helped.

[source: reranking.txt#1] Reranking models, often cross-encoders, are slower than the first stage because they process the query and passage jointly. That cost is acceptable on a small candidate set and is the reason the two-stage design exists: fast retrieval for recall, slow reranking for precision at the top of the list.

[source: evaluation.txt#0] Evaluation of retrieval systems starts with a question set where the correct source passages are known. Recall at k measures the fraction of relevant passages that appear in the first k results. Mean reciprocal rank measures how high the first relevant passage ranks. Both are computed per question and averaged.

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
