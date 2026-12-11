# rag-eval-lab

A small retrieval augmented generation (RAG) evaluation lab in Python.
It compares six retrieval methods on a fixed sample corpus with a
labeled question set, and reports Recall@5, MRR, and how often
unanswerable questions are correctly refused. It also compares four
chunking strategies against a paragraph-level view of the same gold
labels.

The project uses only the Python standard library. There is nothing to
install: clone the repository and run it with Python 3.12.

## Why this project

This is one of three small projects about building environments where
AI systems do careful work: grounded knowledge (this repository),
deliberation (multi-agent-langgraph-lab), and safe delegation
(browser-agent-lab).

Deep reasoning is only as good as the material it stands on. This lab
treats retrieval as a measured component, not a plumbing detail: every
answer carries its sources, questions the corpus cannot answer are
refused instead of answered from thin air, and each retrieval method
has to earn its place in the comparison table.

## What it does

- Indexes 12 short Markdown documents on public AI engineering topics
  (RAG, chunking, embeddings, BM25, hybrid search, reranking, query
  rewrite, evaluation, agents, reliability, vector databases).
- Chunks them with heading aware splitting.
- Answers questions by retrieval only. The default path uses no
  language model; the output is the ranked list of sources, which is
  the part a RAG system has to get right before generation starts.
  An opt-in real-model path (R3, `generate-answers`) can generate
  cited answers through the Anthropic API; it is off by default and
  its results are reported separately (see Evaluation results).
- Refuses questions the corpus cannot answer. If the best score is
  below a fixed threshold (0.10), the CLI prints
  "No reliable source found in the corpus for this question." instead
  of citing an irrelevant document.

## Retrieval modes

| Mode | Description |
| --- | --- |
| bm25 | BM25 keyword scoring only |
| tfidf | TF-IDF cosine similarity only |
| hybrid | BM25 and TF-IDF combined |
| hybrid_rewrite | Hybrid, after rule based query expansion from a small synonym map |
| hybrid_rewrite_rerank | Hybrid with rewrite, plus a second pass rerank combining TF-IDF cosine, BM25, and an exact phrase bonus |
| lsa | Latent semantic analysis: a truncated SVD of the TF-IDF matrix, computed locally; queries are folded into the latent space and compared by cosine |

BM25 scores are mapped onto a 0 to 1 scale with a saturating function,
s / (s + 8), before combination. Min-max normalization was not used,
because it would make the top hit score 1.0 for every question,
including questions the corpus cannot answer, and the no-source
threshold depends on scores staying comparable in absolute terms.

## Architecture

```
docs/                  12 sample Markdown documents
eval/questions.json    41 labeled questions and 11 unanswerable questions
rag_eval_lab/
  tokenizer.py         English words, stopword removal, Japanese character bigrams
  chunking.py          Heading aware chunking
  paragraphs.py        Paragraph parsing; derivation of the paragraph-level gold
  chunk_strategies.py  Four chunking strategies as paragraph-tagged units
  chunk_eval.py        Chunking strategy comparison (Recall@5, MRR by overlap)
  retrieval.py         Index, the six modes, query rewrite, rerank, threshold
  lsa.py               Latent semantic analysis (truncated SVD, local, in-memory)
  evaluate.py          Recall@5, MRR, unanswerable handling, results output
  generate.py          Opt-in real-model path: prompts, citation extraction, API call
  real_model.py        Opt-in pipeline: answer generation and the stage-2 check
  __main__.py          CLI: ask, evaluate, evaluate-chunks, docs, generate-answers, check-stage2, stage2-report
generate_docs.py       Generates the documentation set in docs/generated/
docs/generated/        Auto-generated BRD, PRD, SDD, TSD and traceability
tests/test_smoke.py    Smoke tests for corpus loading and retrieval
results/               Output of the last evaluation run (kept in git)
```

Chunking rules: a document is split at its headings, so a chunk never
spans two sections. A section of at most 800 approximate tokens is kept
whole, even when it is short. A longer section is split into windows of
about 700 tokens with 100 tokens of overlap. In the sample corpus this
produces 36 chunks from 12 documents.

The tokenizer treats Japanese text as character bigrams. That works
without a dictionary, but it is a fallback, not a substitute for a
morphological tokenizer.

## How to run

```sh
python -m rag_eval_lab ask "How does BM25 scoring work with rare terms?"
python -m rag_eval_lab ask "How do I renew my driving licence?"
python -m rag_eval_lab evaluate
python -m rag_eval_lab evaluate-chunks
python -m rag_eval_lab docs
python -m unittest discover -s tests
```

The opt-in real-model path (R3) needs the Anthropic API helper of
the custom.anthropic connection and costs money per call:

```sh
python -m rag_eval_lab generate-answers        # 82 answers, about $0.08
python -m rag_eval_lab check-stage2 tuning     # fix the check procedure
python -m rag_eval_lab check-stage2 confirmation
python -m rag_eval_lab stage2-report           # writes results/real_model/
```

The second `ask` example prints the no-source message, because the
corpus contains nothing about driving licences.

`evaluate` prints the comparison table and writes it to
`results/eval_results.md` and `results/eval_results.json`.

## Documentation (auto-generated)

This project carries its own documentation set, generated by the
project itself. There is no separate, hand-maintained documentation
product: `generate_docs.py` reads the actual code, corpus,
`eval/questions.json`, the test files, and `results/eval_results.json`,
and writes the full set to `docs/generated/`:

- `docs/generated/BRD.md`: business objectives (BO-1 to BO-4) and scope.
- `docs/generated/PRD.md`: functional requirements (FR-01 to FR-13) and
  non-functional requirements (NFR-1 to NFR-4).
- `docs/generated/SDD.md`: modules M1 to M6 and design decisions D1 to D6.
- `docs/generated/TSD.md`: test strategy and requirement coverage.
- `docs/generated/TRACEABILITY.md`: the BO -> FR -> Module -> Test matrix,
  including requirements that honestly have no automated test.

The set is regenerated automatically at the end of every
`python -m rag_eval_lab evaluate` run (a documentation failure is
reported as a warning and never breaks the evaluation), or on its own
with:

```sh
python -m rag_eval_lab docs
# or equivalently
python generate_docs.py
```

Do not edit files under `docs/generated/` by hand; regenerate them.

## Sample output

Real output from runs on 2026-12-06 is staged in `sample-output/`, so
the lab can be inspected without running anything:

- [sample-output/INDEX.md](sample-output/INDEX.md): what was run, and
  what each file is.
- [sample-output/evaluate-console-output.txt](sample-output/evaluate-console-output.txt):
  the comparison table exactly as `evaluate` printed it.
- [sample-output/ask-examples.md](sample-output/ask-examples.md): three
  `ask` runs: one answered from the corpus, one refused, and one
  unanswerable question whose vocabulary overlaps the corpus and is
  wrongly cited.
- [results/eval_results.md](results/eval_results.md): the evaluation
  table written by `evaluate`.

## Evaluation results

Results are reported in three layers. Layer 1 is the outcome: what
the system is for. Layer 2 is the material for cost per outcome.
Layer 3 is the breakdown of intermediate retrieval metrics. The
outcome definition follows the common form used across these
projects (unit name, how one unit is counted, pass condition, who
judges, denominator, exclusions, prerequisite work, current value).

### Layer 1: outcome

Outcome unit: a correctly handled question.

| Item | Content |
| --- | --- |
| Unit name | Correctly handled question |
| How one unit is counted | One question counts when it is handled correctly: for an answerable question, an answer that cites a chunk contained in the gold set; for an unanswerable question, a refusal |
| Pass condition | Stage 1: the cited chunk is contained in the gold chunk set. Whether the answer text is actually supported by its citations is sample-checked and published as a separate number |
| Who judges | The deterministic checks in `evaluate.py` against the chunk-level gold set in `data/gold_chunks.json` |
| Denominator | 52 questions (41 answerable, 11 unanswerable) |
| Excluded from the count | None; all 52 questions are in scope |
| Prerequisite work | Answer generation (for the full unit, beyond stage 1) |
| Current value | Stage 1 measured on 2026-12-06 against gold confirmed by the owner's proxy (see below): outcome rate over all 52 questions was 0.827 for bm25, 0.827 for tfidf, 0.808 for hybrid, 0.788 for hybrid_rewrite, 0.788 for hybrid_rewrite_rerank and 0.712 for lsa (the lsa mode was added and measured on 2026-12-06; the other five values are unchanged from the earlier run). The full unit (answer text supported by its citations) is measured only on the opt-in real-model path, for two modes (stage 2 below) |

Stage 1 detail (measured 2026-12-06): the chunk each mode would
cite (top result after reranking) fell inside the gold set for
0.951 (bm25), 0.902 (tfidf), 0.927 (hybrid), 0.902
(hybrid_rewrite), 0.902 (hybrid_rewrite_rerank) and 0.805 (lsa)
of the 41 answerable questions. Correct refusals of the 11 unanswerable
questions were 4 of 11 for the BM25 based modes (bm25, hybrid,
hybrid_rewrite, hybrid_rewrite_rerank) and for lsa, and 6 of 11 for TF-IDF.
Per-split numbers (tuning / confirmation) are in
`results/eval_results.md`.

About the gold set: chunk-level labels for all 52 questions are in
`data/gold_chunks.json`, built by rule-based pre-labeling plus a
full read-through confirmation, with a 14.6% disagreement rate
between the pre-labels and the final labels (see
`data/LABELING.md`). The first confirmation pass was done by an AI
agent, not by the project owner. On 2026-12-06 the owner
instructed that confirmation be carried out on his behalf, and a
second, independent AI agent confirmed the labels as the owner's
proxy, near-blind: it identified the evidence chunks from the
corpus alone before opening the gold file, then compared item by
item. Exact agreement was 40 of 41 answerable questions (97.6%);
the one difference was adjudicated on re-reading in favor of the
gold, and no label changed. The gold set therefore stands
confirmed by the owner's proxy.

Stage 2 (measured 2026-12-06, opt-in real-model path, R3):
answers were generated with claude-haiku-4-5 for all 41
answerable questions under bm25 and hybrid_rewrite_rerank (82
answers, each mode's top 5 chunks as context, the cited chunk IDs
stated in the answer). Whether the answer text is supported by
the chunks it cites was then checked on the confirmation split
only: all 40 generated answers for the 20 confirmation questions,
with the check procedure fixed on the tuning split first (10
pilot checks, not part of the rate). Each checked answer carries
two verdicts, a model verdict from a separate check call and a
reader verdict from a read-through of the answer against its
cited chunks; an answer counts as supported only when both say
supported. Supported rate: 0.900 overall (36 of 40), 0.900 for
bm25 (18 of 20) and 0.900 for hybrid_rewrite_rerank (18 of 20).
Model verdicts alone gave 0.950, reader verdicts alone 0.900,
and the two agreed on 0.950 of the answers. The 4 unsupported
answers added claims the cited chunk does not state: a mechanism
for why embeddings miss exact terms (both modes), a purpose
attached to chunk metadata that the source attaches to overlap,
and a property of the reranker ("more sophisticated scoring
methods") the source does not claim. Stage 2 is a different
number from stage 1 and does not change the stage 1 rates above.
Method, sampling rule, per-mode table and full execution records
are in `results/real_model/stage2_results.md` and
`results/real_model/runs/` and `checks/`. The reader was an AI
agent working on the owner's behalf (the owner delegated the
confirmation work to his agents on 2026-12-06), not the owner
himself. Estimated total cost of the
generation and check calls: $0.11.

### Layer 2: material for cost per outcome

None for the default evaluation. It makes no model calls and
records no per-question cost or time, so there is no material to
divide by an outcome count. Nothing is shown here rather than
inventing a proxy. The opt-in real-model path does record token
usage and estimated cost per call (generation and stage-2 checks
together: $0.11 for 82 answers and 50 checks); those records are
in `results/real_model/`, kept separate from the default results.

### Layer 3: breakdown (intermediate retrieval metrics)

Measured on this corpus (36 chunks) with 41 labeled questions and 11
unanswerable questions, Python 3.12, on 2026-12-06. The question set
was expanded on 2026-12-06: 5 labeled questions that require
distinguishing similar documents (for example chunking metadata
against evaluation metrics, reranking against query rewrite), and 7
unanswerable questions whose vocabulary deliberately overlaps the
corpus (prices, salaries, product releases, installation help). The
original 36 labeled and 4 unanswerable questions are unchanged.

| Mode | Recall@5 | MRR | Unanswerable handled |
| --- | --- | --- | --- |
| bm25 | 1.000 | 1.000 | 0.364 |
| tfidf | 1.000 | 1.000 | 0.545 |
| hybrid | 1.000 | 1.000 | 0.364 |
| hybrid_rewrite | 1.000 | 0.988 | 0.364 |
| hybrid_rewrite_rerank | 1.000 | 0.988 | 0.364 |
| lsa | 1.000 | 0.939 | 0.364 |

What the results show:

- The corpus still saturates on Recall@5. Every mode finds the
  expected document within the top 5 for all 41 labeled questions,
  including the 5 new distinguishing ones, which every mode also puts
  at rank 1. This evaluation still cannot separate BM25, TF-IDF, and
  hybrid search on Recall@5. The documents are short, topically
  distinct, and written in consistent vocabulary, which makes
  retrieval easy for any reasonable method.
- Hybrid search did not help here. Its scores are identical to the
  single method modes. That is a property of this corpus, not evidence
  about hybrid search in general.
- Query rewrite slightly hurt ranking. It moved one question
  ("What happens when an agent keeps trying a failing step forever?")
  from rank 1 to rank 2, which lowered MRR from 1.000 to 0.988. The
  rerank pass did not move it back. On a corpus where questions and
  documents already share vocabulary, expansion adds noise.
- Unanswerable handling is where the modes now separate, and the
  result is poor. All four modes built on BM25 refuse only the 4
  clearly unrelated questions (0.364) and cite an irrelevant document
  for all 7 overlapping ones. TF-IDF refuses 6 of 11 (0.545): the 4
  unrelated ones plus 2 overlapping ones whose cosine scores happen
  to fall below the threshold. Before the expansion, every mode
  scored 1.000 on the 4 unrelated questions, which hid this.
- The threshold was not retuned to hide this. In the default mode the
  overlapping unanswerable questions score up to 0.246 ("What is the
  price of a vector database subscription?"), while the weakest best
  score among labeled questions is 0.177. The two groups overlap, so
  no single threshold value refuses the near misses without also
  refusing real questions. A fixed score threshold cannot make this
  distinction on this corpus; that is now a measured statement, not a
  caveat.
- LSA, the semantic mode added on 2026-12-06, is the weakest mode on
  this corpus at the stage-1 outcome (0.712, against 0.788 to 0.827
  for the keyword modes), although its Recall@5 is also 1.000: it
  finds the right document but ranks the wrong chunk first more
  often (MRR 0.939, citation in gold 0.805). Per question, LSA never
  ranked the gold chunk above BM25 (0 wins, 7 losses, 34 ties; the
  lists are in `results/eval_results.md`). Its rank-1 misses are
  topically adjacent chunks: the embeddings document for a question
  about what a vector database stores, the evaluation document for a
  question about a second scoring pass. The latent compression
  merges the corpus's shared AI-engineering vocabulary, while the
  questions here share exact terms with their documents, so exact
  term matching has the advantage and there is no paraphrase gap
  for a semantic method to close. That is a property of this
  corpus and question set, recorded as measured.

### Chunking strategy comparison

Measured on 2026-12-06 with `python -m rag_eval_lab evaluate-chunks`:
the same corpus and 41 labeled questions under four splitting rules,
scored by paragraph overlap against `data/gold_paragraphs.json`
(derived from the chunk-level gold; the chunk gold and the stage-1
numbers above are unchanged). Full results, including per-question
ranks, are in `results/chunking_results.md`.

| Strategy | Units | bm25 Recall@5 | bm25 MRR | hybrid Recall@5 | hybrid MRR |
| --- | --- | --- | --- | --- | --- |
| structure (heading aware, the default) | 36 | 1.000 | 0.976 | 1.000 | 0.963 |
| fixed (400 chars, no overlap) | 36 | 1.000 | 0.976 | 1.000 | 1.000 |
| fixed_overlap (400 chars, 100 overlap) | 38 | 1.000 | 0.988 | 1.000 | 0.988 |
| parent_child (sections as parents, 200-char children) | 74 | 1.000 | 0.976 | 1.000 | 0.963 |

The splitting rule did not separate the strategies on this corpus:
every strategy and mode recalled all 41 questions, and the MRR
spread (0.963 to 1.000) is one question moving one rank, within
noise at this size. Each document is about 900 characters and each
section a single short paragraph, so a 400-character window and a
section boundary produce nearly the same units. Whether the
strategies separate on longer documents is not measured here.

### Pipeline coverage

Against the seven stages of a standard RAG pipeline (ingest, chunk,
embed, store, retrieve, generate, evaluate), this lab covers: chunk
(four strategies, compared above), embed and store (LSA latent
vectors, in memory only; no vector database, no persistence),
retrieve (six modes, compared above), generate (opt-in real-model
path only, off by default), and evaluate (the measurements above).
Ingest is not covered beyond loading Markdown files as they are:
there is no parsing, cleaning, or metadata extraction pipeline for
arbitrary source documents.

## Limitations

- The corpus is small and synthetic. Results do not transfer to larger
  or messier collections, where chunking quality, vocabulary mismatch,
  and near duplicate documents dominate.
- 41 labeled questions is still a small sample. Differences below
  roughly 0.03 in these metrics are within noise at this size.
- The no-source threshold cannot separate near miss unanswerable
  questions from real ones on this corpus: the best scores of the two
  groups overlap (up to 0.246 for unanswerable, down to 0.177 for
  labeled, in the default mode). Questions that share vocabulary with
  the corpus but have no answer in it are cited, not refused, in most
  modes. The expanded question set measures this; it does not fix it.
- TF-IDF is a stand-in for neural embeddings. It captures word overlap,
  not meaning, so the paraphrase tolerance of a real embedding model
  is not measured here. LSA (added 2026-12-06) is a classical
  latent-space method, not a neural embedding: it captures term
  co-occurrence across this small corpus only, and on this corpus it
  scores below the keyword modes (see the evaluation section).
- Japanese support is limited to character bigrams. Production
  Japanese BM25 needs a morphological tokenizer.
- The no-source threshold is a single fixed value calibrated on this
  corpus. It would need recalibration on any other corpus.
- The default path has no generation step. The opt-in real-model
  path (R3) generates cited answers, and their faithfulness is
  measured at stage 2 on a 40-answer confirmation sample (0.900
  supported). The sample is small, the checker is the same model
  family as the generator, and the reader verdicts are an AI
  agent's, not the project owner's.

## Next steps

- Replace TF-IDF and LSA with a neural embedding API such as Voyage
  or OpenAI, keeping the same evaluation set, and measure whether
  Recall@5 and MRR move on a larger, harder corpus. LSA is the local
  baseline that replacement has to beat; on the current corpus it
  does not beat BM25.
- Add a Lindera based tokenizer for production Japanese BM25 and
  compare it against character bigrams on mixed language notes.
- Grow the corpus until Recall@5 also separates the modes, and add a
  refusal mechanism that is not a single score threshold (for example
  a coverage check on the question's key terms) and measure it against
  the near miss unanswerable questions now in the set.
- Extend the opt-in generation step (added 2026-12-06, R3) to the
  remaining modes and a larger corpus, and have the stage-2 reader
  verdicts confirmed by the project owner.

## License

MIT. See LICENSE.

---

Large generated artifacts omitted from this copy; regenerate with `python -m rag_eval_lab docs`.
