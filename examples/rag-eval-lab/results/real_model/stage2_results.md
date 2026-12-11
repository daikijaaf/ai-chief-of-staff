# Real-model results (opt-in path, requirement R3)

Model: claude-haiku-4-5 via the Anthropic API (C1 route (a)). Generated on 2026-12-06.
The deterministic results in results/eval_results.md are separate and unchanged.

## Answer generation (census, not a sample)

All 41 labeled questions were answered under two modes, using each
mode's top 5 retrieved chunks as context: bm25: 41, hybrid_rewrite_rerank: 41. Total answers: 82.
Estimated generation cost: $0.0798.
Full execution records (datetime, model ID, input, output, token
usage) are in results/real_model/runs/.

## Stage 2: is the answer text supported by its citations?

Stage 1 (in results/eval_results.md) checks that the cited chunk is
in the gold set. Stage 2 checks the generated text itself: every
factual claim in the answer must be supported by the chunks the
answer cited. This is a different number from stage 1 and is
reported separately, as C12 requires.

Sampling rule: the check procedure (prompts and verdict parsing)
was fixed on the tuning split first (first 5 generated answers per
mode, 10 checks; not part of the published rate). The published
rate is measured on the confirmation split only: all generated
answers for the 20 confirmation questions, under both modes.

Each checked answer carries two verdicts: a model verdict from a
separate check call (records in results/real_model/checks/) and a
reader verdict from a read-through of the answer against its
cited chunks (results/real_model/reader_verdicts.json). The
headline rate counts an answer as supported only when both
verdicts say supported.

| Mode | Checked | Supported (both verdicts) | Model only | Reader only | Agreement |
| --- | --- | --- | --- | --- | --- |
| bm25 | 20 | 0.9 (18) | 0.95 | 0.9 | 0.95 |
| hybrid_rewrite_rerank | 20 | 0.9 (18) | 0.95 | 0.9 | 0.95 |
| all | 40 | 0.9 (36) | 0.95 | 0.9 | 0.95 |

Estimated check cost (confirmation): $0.0236; tuning pilot: $0.0063.
Estimated total real-model cost: $0.1097 (list prices: input $1.0/MTok, output $5.0/MTok).

Limits: the reader verdicts were recorded by an AI agent's
read-through, not by the project owner, and the model checker is
the same model family as the generator. The confirmation sample
is 40 answers, so differences below roughly 0.08 are within noise.
