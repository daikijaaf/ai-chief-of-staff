# multi-agent-langgraph-lab

A small, runnable LangGraph pipeline in Python: a Planner, three parallel
Workers with fixed roles, and a Judge, with explicit failure recovery.
It runs with no API key and no network access. The workers are
deterministic local functions over a small built-in corpus, so anyone can
clone the repository and reproduce the results below exactly.

Built with LangGraph 1.2.25 and langgraph-checkpoint-sqlite 3.1.3 on
Python 3.12. State is checkpointed to SQLite during CLI runs.

## Why this project

This is one of three small projects about building environments where
AI systems do careful work: deliberation (this repository), grounded
knowledge (rag-eval-lab), and safe delegation (browser-agent-lab).

The design reflects a working style: drafting, criticism, and judgment
are separate roles, premises are attacked before conclusions are drawn,
and failure is treated as a normal event with a written recovery path,
not as an exception. The Critique worker exists for the same reason a
good review process has a designated dissenter.

## What it does

Given a research task and a set of criteria, the pipeline produces a
report with cited evidence, a criteria-by-criteria analysis, a premise
check, and a Judge verdict.

```
START -> planner -> research --+
                    analysis --+--> judge --(one worker, one retry)--> that worker --+
                    critique --+        |                                             |
                                          +-------------------<-----------------------+
                                          |
                                          +--> finalize -> END
```

Worker roles are fixed. The Planner does not decompose the task into
worker assignments, because there is nothing to decompose: the roles
below are the design.

- Research: retrieves passages from the local corpus in `corpus/`
  (public AI-engineering topics) and returns them with citations.
- Analysis: structures the evidence against the task criteria, one
  section per criterion, marking gaps instead of filling them.
- Critique: attacks the premises of the task statement and of the
  criteria. It is not allowed to collect supporting evidence, and the
  Judge checks that it did not.
- Judge: scores each worker against a written rubric (completeness,
  citations present, premise check done; the full rubric is in
  `multi_agent_lab/judge.py`). A worker below full marks that has not
  been retried yet is sent back once, with the failed rubric lines as
  the reason.

Because retrieval is deterministic, Research and Analysis see exactly
the same evidence set for the same task. That shared retriever is the
contract that lets the three workers run in parallel.

## Failure recovery

Any worker can be made to fail from the command line:

```
python -m multi_agent_lab run "task text" --fail-worker critique
python -m multi_agent_lab run "task text" --fail-worker critique:always
```

The recovery policy is the same in code and in this document:

1. A failed worker is retried, and only that worker. Other workers are
   not re-run.
2. If the retry also fails, the worker runs in degraded mode: a shorter,
   simpler output that labels itself DEGRADED.
3. The Judge records the degradation in the final report and names what
   is missing. The run always completes end to end.

Real excerpt from a run with `--fail-worker critique:always` (full log
in `results/failure_run_log.txt`):

```
- worker critique: attempt 1 FAILED (injected failure in worker 'critique' (attempt 1))
- worker critique: attempt 2 FAILED (injected failure in worker 'critique' (attempt 2))
- worker critique: running in DEGRADED mode after 2 failures
- Judge: total rubric score 7/9.
- Judge: DEGRADED. Worker 'critique' ran in degraded mode. Missing: full premise attack (degraded run produced one generic premise note only).
```

With `--fail-worker critique` (fail once), the retry succeeds, the
Judge scores 9/9, and the only trace is the attempt count of 2 for that
worker.

## How to run

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

.venv/bin/python -m multi_agent_lab run "How does hybrid search improve retrieval in a RAG system, and what trade-offs does it introduce?" --criteria "hybrid search,retrieval quality,trade-offs"
.venv/bin/python -m multi_agent_lab evaluate
.venv/bin/python -m unittest discover -s tests -v
```

`evaluate` runs 6 public-information research tasks through both the
pipeline and a single-agent baseline (one function doing the whole
task; its premise check is a single fixed line, which matters for how
the comparison should be read, see the comparison section below), and
writes `results/comparison.md` and `results/comparison.json`.

## Real-model path (opt-in)

```
.venv/bin/python -m multi_agent_lab evaluate-real
```

This is the C1 real-model route, and the only command in this
repository that makes network calls. It runs only when invoked
explicitly; the default path above never calls a model. For each of
the same 6 tasks, a real model (claude-haiku-4-5, through the
registered Anthropic connector helper, which handles the credential)
answers from the passages the lab's own retriever selects, under a
prompt that requires one claim per bullet with its evidence citation,
and a second model call judges the answer's coverage, grounding and
form. The prompts are in `prompts/real_model/`.

The answers are then checked against the required-items gold in
`gold/required_items.json` (claim and evidence passage pairs, built
as described in `gold/GOLD.md`): a rule-based citation check, plus a
full review of every output by the confirmer. That gold check, not
the form scoring below, is the outcome measurement in layer 1. The
2026-12-06 run is recorded in full (prompts, outputs, token usage,
estimated cost, per-item results, the review) in
`results/real_model/`, and is reported separately from the
structural comparison, as M2 requires.

## Sample output

Real output from runs on 2026-12-06 is staged in `results/`, so the
pipeline can be inspected without running anything:

- [results/INDEX.md](results/INDEX.md): what was run, and what each
  file is.
- [results/sample-run-report.md](results/sample-run-report.md): the
  full output of one run (Judge score 9/9).
- [results/comparison.md](results/comparison.md): the 6-task
  comparison against the single-agent baseline. This is a structural
  comparison of two templates, not a measured effect of role
  separation; see the comparison section below.
- [results/failure_run_log.txt](results/failure_run_log.txt): a run
  with the Critique worker made to fail on every attempt, ending in
  degraded mode (Judge score 7/9).

## Comparison results (reproducible; a structural comparison of two templates)

Results are reported in three layers. Layer 1 is the outcome: what
the system is for. Layer 2 is the material for cost per outcome.
Layer 3 is the breakdown of intermediate metrics. The outcome
definition follows the common form used across these projects (unit
name, how one unit is counted, pass condition, who judges,
denominator, exclusions, prerequisite work, current value).

### Layer 1: outcome

Outcome unit: an output that passes gold checking.

| Item | Content |
| --- | --- |
| Unit name | Output that passes gold checking |
| How one unit is counted | One task output counts when it meets every required item in that task's gold set (claim and evidence paragraph pairs) and contains no claim without evidence |
| Pass condition | All required items met, and zero claims without evidence |
| Who judges | Rule-based citation checking against the gold in `gold/required_items.json`, plus a full review of every output by the confirmer. The pipeline Judge and the neutral scorer in `evaluate.py` still check form only, and stay in layer 3 |
| Denominator | The 6 evaluation tasks |
| Excluded from the count | None; all 6 tasks are in scope |
| Prerequisite work | Done on 2026-12-06: the per-task gold sets were built and confirmed by the owner's proxy (see below), and the gold-checking evaluation was added as the opt-in real-model path (`evaluate-real`) |
| Current value | Measured on 2026-12-06 against the gold: 2 of 6 outputs pass gold checking (achievement rate 0.333). The rule-based citation check alone passes 4 of 6; the confirmer's full review downgraded 2 outputs whose required items were only partially stated. An independent second review, acting as the owner's proxy, re-judged all 6 outputs blind and agreed with every verdict, so the value is unchanged. Per-task records and both reviews are in `results/real_model/`. With only 6 tasks this rate is descriptive, not a basis for comparing approaches: a single task moves it by about 17 points |

About the gold's confirmation: the gold was authored by an AI
agent from the corpus (method in `gold/GOLD.md`). The repository
owner has not reviewed it line by line himself; on 2026-12-06 he
instructed Muse to confirm it on his behalf and not to ask him.
An independent second review then re-judged the gold-check results
blind (gold, outputs and corpus only, existing verdicts opened
afterwards) and agreed on all 6 task outcomes and all 17 item
verdicts, with zero disagreements. The gold therefore stands as
confirmed by the owner's proxy; the limit that the owner has not
personally read every line remains on record in `gold/GOLD.md`.

### Layer 2: material for cost per outcome

For the real-model path the outcome count is now measured, so cost
per outcome can be computed: the 2026-12-06 run cost an estimated
$0.020339 in total (12 model calls, all 6 tasks including the ones
that failed) for 2 passing outputs, which is $0.010169 per outcome.
The cost is an estimate from API token usage at published
claude-haiku-4-5 rates (input $1.00/MTok, output $5.00/MTok); the
per-call usage and prompts are in `results/real_model/`.

For the deterministic comparison, cost per outcome is still not
computed: those runs make no model calls, and their call counts are
kept as the material for a calls-per-outcome figure only.

Calls are counted in model-call equivalents: planner, worker
attempts, and Judge passes for the pipeline; 1 for the baseline.

| Mode | Mean call equivalents per task | Total calls (6 tasks) |
|---|---|---|
| Multi-agent pipeline | 5.0 | 30 |
| Single agent | 1.0 | 6 |

### Layer 3: breakdown (intermediate metrics)

The numbers below reproduce exactly on every run, and they are a
structural comparison of two templates, not a measurement of the
effect of role separation. One side is the deliberation pipeline. The
other side is a single-pass template (`multi_agent_lab/single_agent.py`)
that does the whole task in one function. That template's premise
check is a single fixed line of text, written in the code, and the
rubric awards premise check points by the number of challenges
produced. Most of the score gap below is therefore decided by how the
two templates are built, before anything runs. Read the table as
"what these two constructions score against each other", not as
evidence that splitting roles improves research quality.

Two intermediate metrics are reported. Run completion rate is the
share of tasks whose run finished end to end. Structure check is a
10-point form rubric (completeness, citations, criteria coverage,
premise check, structure) scored by a neutral scorer in
`evaluate.py`, separate from the pipeline's own Judge. It checks the
shape of the output, not whether the content is right.

| Mode | Run completion rate | Structure check (mean, of 10) |
|---|---|---|
| Multi-agent pipeline | 1.0 (6 of 6) | 10.0 |
| Single agent | 1.0 (6 of 6) | 8.83 |

Honest reading of these numbers:

- Both modes completed every task. On completion, the pipeline bought
  nothing.
- The pipeline's score advantage comes almost entirely from one rubric
  area: premise check depth. The single-pass template's premise check
  is one fixed line in `single_agent.py`, so it scores 1 of 2 premise
  points by construction; the Critique worker writes several specific
  challenges and scores 2. Five of the six per-task gaps are exactly
  this one point. On the remaining task the single-pass template also
  missed a criterion, because it retrieves 3 passages where the
  pipeline's Analysis worker retrieves 4.
- The pipeline costs 5 times the calls for that advantage (30 against
  6). On tasks this simple, that trade is difficult to justify on
  score alone. What the score does not capture is the recovery
  behaviour above and the fact that the critique is structurally
  unable to soften itself, which is the actual reason to split roles.
- No Judge-ordered retry occurred during the evaluation: every worker
  passed the rubric on the first pass in all 6 tasks. The retry path
  is exercised by the smoke tests and by failure injection, not by
  the evaluation.
- The tasks were written against this corpus, and both modes score
  near the ceiling. These numbers say little about performance on
  real research tasks with an open corpus.

## Documentation (auto-generated)

This project generates its own documentation set from its actual code
and results. It is not a standalone hand-written set. The set is
regenerated automatically on every `evaluate` run, and on demand with:

```
.venv/bin/python -m multi_agent_lab docs
# or, with no dependencies installed at all (stdlib only):
python3 generate_docs.py
```

Generated files, in `docs/generated/` (do not edit them by hand):

- `BRD.md`: business objectives (BO-1 to BO-5) and scope.
- `PRD.md`: functional requirements (FR-01 to FR-12), non-functional
  requirements, and both rubrics.
- `SDD.md`: modules mapped to real files, graph topology, state,
  recovery policy, and design decisions.
- `TSD.md`: the test specification, mapped to the real tests in
  `tests/test_smoke.py`, with its gaps stated.
- `TRACEABILITY.md`: the BO -> FR -> module -> test matrix, with
  honest gaps (checkpoint resume, the evaluation harness itself, and
  this documentation set have no dedicated unit test).

`generate_docs.py` reads the code as text and AST and takes measured
numbers only from `results/comparison.json`. If documentation
generation fails during `evaluate`, evaluate prints a warning and
still completes normally.

## Making a worker an LLM worker

Each worker body is a single function in `multi_agent_lab/workers.py`
(`_research_body`, `_analysis_body`, `_critique_body`). Replace the body
of one function with a model call that takes the same inputs and
returns a string in the same format. The graph, the Judge, the rubric,
and the recovery policy do not change, because workers are only ever
called through the recovery wrapper. That is the intended extension
point; the deterministic bodies exist so the repository runs and can
be verified without any key.

## Limitations

- Retrieval is keyword overlap over 10 short corpus files. It is a
  stand-in for a real retriever, and the rubric scores reflect that
  scale.
- The Judge and the neutral scorer are deterministic checkers, not
  model graders. They verify form (citations present, sections
  present, challenges counted), not whether the content is right.
- The Critique worker's challenges are template-based. They catch
  unproven claim words and unmeasured criteria, nothing subtler.
- Checkpointing is used for state persistence and inspection. Resume
  after a process kill is supported by LangGraph but is not
  demonstrated by an automated test here.
- One Judge retry per worker per run is a hard limit by design; a
  worker that still fails the rubric after its retry is reported
  with its failing lines, not retried again.

## Next steps

- Replace the Research body with an embedding retriever and compare
  rubric scores and call counts against the keyword version.
- Add unanswerable tasks to the evaluation set and score whether each
  mode says so instead of answering.
- Grade content quality with a model grader kept separate from both
  the Judge and the workers, and re-run the comparison.

## License

MIT. See LICENSE.

---

Large generated artifacts omitted from this copy; regenerate with `python -m multi_agent_lab docs` (the checkpoint database is recreated on the first run).
