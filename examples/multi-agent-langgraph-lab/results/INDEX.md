# Sample output index

Everything in this folder is the real output of runs executed on
2026-12-06 with Python 3.12, LangGraph 1.2.25 and
langgraph-checkpoint-sqlite 3.1.3. Nothing here is illustrative.

## What was run

```
python -m multi_agent_lab run "How does hybrid search improve retrieval in a RAG system, and what trade-offs does it introduce?" --criteria "hybrid search,retrieval quality,trade-offs"
python -m multi_agent_lab run "What stopping conditions should a browser agent have, and why do they matter for cost?" --criteria "stopping conditions,browser agent,token budget" --fail-worker critique:always
python -m multi_agent_lab evaluate
```

## Files

| File | What it is | Headline result |
| --- | --- | --- |
| `sample-run-report.md` | Full console output (run log and final report) of the first command above | All three workers succeeded on attempt 1; Judge score 9/9 |
| `failure_run_log.txt` | Full console output of the second command, with the Critique worker made to fail on every attempt | Critique ran in degraded mode after 2 failures; Judge score 7/9 and the report names what is missing |
| `comparison.md` | Human readable output of `evaluate`: the pipeline against a single-agent baseline on 6 tasks | Multi-agent mean score 10.0 of 10 at 5.0 call equivalents per task; single agent 8.83 of 10 at 1.0. A structural comparison of two templates: the single-agent baseline's premise check is a single fixed line in its code, so most of the gap is decided by construction, not measured |
| `comparison.json` | The same comparison in machine readable form, per task | Same figures as `comparison.md` |
| `real_model/summary.md` | The opt-in real-model run (`evaluate-real`): the same 6 tasks answered by claude-haiku-4-5 and checked against the required-items gold in `gold/` | 2 of 6 outputs pass gold checking (rule check alone: 4 of 6); total estimated cost $0.020339; cost per outcome $0.010169. Kept separate from the structural comparison above (M2) |

## Headline results

- Single run: Judge 9/9, no retries needed.
- Failure run: the run still completed end to end, with the Critique
  worker degraded and the Judge recording the degradation (7/9).
- Comparison (6 tasks, neutral scorer): multi-agent completion 1.0,
  mean score 10.0, total 30 call equivalents; single agent completion
  1.0, mean score 8.83, total 6 call equivalents. The numbers
  reproduce exactly, and the comparison is structural: the
  single-agent template's premise check is one fixed line in
  `single_agent.py` and the rubric scores premise checks by count,
  so the gap reflects how the two templates are built. It is not a
  measured effect of separating roles.
