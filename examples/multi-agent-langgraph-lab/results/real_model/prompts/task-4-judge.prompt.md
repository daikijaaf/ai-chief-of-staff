You are the judge in a small research pipeline. A worker produced the
answer below for the task, using only the evidence passages listed
after it. Check the answer; do not rewrite it.

Task:
How does query rewriting change retrieval results, and when can it hurt precision?

Criteria the answer had to cover: query rewriting, retrieval, precision

Worker answer:
- Query rewriting transforms a user question before retrieval by expanding abbreviations, resolving references, and adding likely document terms. [source: query_rewriting.txt#0]

- Query rewriting changes retrieval results by altering which passages the retriever returns due to matching document vocabulary more closely. [source: query_rewriting.txt#0]

- Query rewriting can improve retrieval when the original question is underspecified because the rewritten query matches document vocabulary more closely. [source: query_rewriting.txt#1]

- Query rewriting can hurt precision because each added term is a guess, and wrong guesses pull irrelevant passages into the candidate set. [source: query_rewriting.txt#2]

- Rewriting with a language model adds latency and introduces one more component that can fail. [source: query_rewriting.txt#2]

- Systems that rewrite queries should log both the original and the rewritten form so failures can be attributed. [source: query_rewriting.txt#2]

- Evaluation should compare recall at k for the original and rewritten queries on the same question set, rather than assuming the rewrite helped. [source: query_rewriting.txt#1]

Evidence passages that were provided to the worker (citation strings
the worker was allowed to use):

[source: query_rewriting.txt#2] Query rewriting can also hurt precision. Each added term is a guess, and wrong guesses pull irrelevant passages into the candidate set. Rewriting with a language model adds latency and one more component that can fail. Systems that rewrite queries should log both the original and the rewritten form so failures can be attributed.

[source: query_rewriting.txt#0] Query rewriting transforms a user question before retrieval. User questions are often vague, use pronouns that refer to earlier context, or use different words than the documents. A rewriting step expands abbreviations, resolves references, and adds likely document terms, which changes which passages the retriever returns.

[source: query_rewriting.txt#1] Query rewriting can improve retrieval when the original question is underspecified, because the rewritten query matches document vocabulary more closely. Evaluation should compare recall at k for the original and rewritten queries on the same question set, rather than assuming the rewrite helped.

[source: reranking.txt#1] Reranking models, often cross-encoders, are slower than the first stage because they process the query and passage jointly. That cost is acceptable on a small candidate set and is the reason the two-stage design exists: fast retrieval for recall, slow reranking for precision at the top of the list.

[source: evaluation.txt#0] Evaluation of retrieval systems starts with a question set where the correct source passages are known. Recall at k measures the fraction of relevant passages that appear in the first k results. Mean reciprocal rank measures how high the first relevant passage ranks. Both are computed per question and averaged.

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
