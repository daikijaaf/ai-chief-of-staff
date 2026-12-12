# Vessel runtime harness

The live multi-process runtime that [17](17-multi-agent-hierarchy.md)
listed as design-only. Code: `starter/chief/runtime.py`, tests:
`starter/tests/test_runtime.py` (24 tests). Stdlib only; no network,
no keys, no LLM bundled.

An "agent" here is a vessel the operator registers: either a builtin
run in a thread, or an argv run as a real subprocess. The harness
spawns it only if the hierarchy contract allows the spawn, carries
the handoff through a persistent message bus, enforces timeout /
retry / stop, and records a trace span per attempt. What the agent
*thinks* is the operator's argv or callable; the harness governs
whether and how it runs.

## CLI

```bash
cd starter
python3 -m chief runtime-demo                 # synthetic vessel, JSON out
python3 -m chief runtime-demo --bus bus.db --trace trace.jsonl
python3 -m chief runtime-run --plan plan.json --bus chief-bus.db
```

Exit code is 0 only when every agent ends `ok`; a refusal, failure,
timeout, skip, or stop exits 1 with the full JSON report still
printed. A structurally invalid plan (duplicate names, unknown or
cyclic dependencies, unknown fields) is refused before anything
spawns.

The demo vessel: a coordinator decomposes, two worker subprocesses
(`python3 -m chief.runtime --worker count_words`) execute in
parallel, a judge evaluates their evidence, and the coordinator
synthesizes. All demo data is synthetic and labeled as such.

## Plan format

```json
{
  "budget": 100,
  "timeout_s": 30,
  "max_parallel": 4,
  "max_wall_s": 600,
  "agents": [
    {
      "name": "worker-a",
      "layer": "worker",
      "kind": "subprocess",
      "argv": ["python3", "-m", "chief.runtime", "--worker", "count_words"],
      "payload": {"text": "user revenue transaction"},
      "depends_on": ["coordinator"],
      "writes": ["evidence"],
      "timeout_s": 10,
      "max_retries": 1,
      "retry_changes": ["increase_timeout"],
      "handoff": {
        "task": "count words in text A",
        "outcome": "count with evidence",
        "context": "everything the child needs; no inherited context",
        "constraints": "stdlib only; no external sending",
        "deliverable": "JSON result with evidence",
        "verification": "judge checks evidence attached",
        "budget": 10,
        "stop_conditions": "timeout or identical failure twice",
        "from_layer": "coordinator",
        "to_layer": "worker",
        "depth": 0
      }
    }
  ]
}
```

Thread agents use `"kind": "thread"` plus a `builtin` (`echo`,
`count_words`, `sleep`, `fail`, `synthesize`, `evaluate`, `verify`);
via the Python API a thread agent may instead carry a `handler`
callable receiving the context dict. Dependencies form a DAG:
ready agents run in parallel up to `max_parallel`, and a dependent
whose dependency did not succeed is `skipped`, never spawned on
guessed inputs. Dependency results are handed to the dependent in
its envelope, so synthesis and judging work on evidence, not on
narration.

## Subprocess protocol

- `argv` is a list, executed without a shell, in its own session
  (process group), cwd defaulting to `starter/` with `PYTHONPATH`
  set so `chief.runtime` worker entrypoints resolve.
- Stdin: one JSON envelope `{agent, layer, attempt, payload,
  dependencies, run_id, handoff}`. Environment adds `CHIEF_AGENT`,
  `CHIEF_LAYER`, `CHIEF_RUN_ID`, `CHIEF_ATTEMPT`.
- Stdout: exactly one JSON object. Non-JSON, a non-object, or a
  nonzero exit is a failed attempt with the stderr tail recorded.
- `python3 -m chief.runtime --worker NAME` runs a builtin as a
  subprocess agent, so a plan can spawn vessel agents with no
  shell code of its own.

## Contract enforcement (before spawn, never after)

A refused agent is not spawned (verified by a side-effect test),
its dependents are skipped, and every reason is reported:

| Check | Rule (source: `chief/hierarchy.py`) |
|---|---|
| Handoff completeness | all of task, outcome, context, constraints, deliverable, verification, budget, stop_conditions present |
| Delegation direction | downward, role-scoped only (`DELEGATION`); `to_layer` must equal the agent's layer |
| Depth | `depth <= MAX_DEPTH`; a worker at max depth delegates no further |
| Layer mandates | owner is human and never spawned; supervisor/judge run evaluation builtins only, never arbitrary subprocesses or handlers |
| Write surfaces | `writes` must sit inside `LAYER_WRITES` (executor also role-checked) |
| Budget | handoff budget within the layer's `BUDGET_SHARES` slice, and cumulative layer spend within that slice (`ResourceAllocator`, plan order) |

## Message bus persistence

`PersistentMessageBus` is SQLite (WAL) with the same semantics as
the in-process `hierarchy.MessageBus`: publish -> claim -> ack on
success, nack on failure, dead-letter after the attempt budget
(`max_retries + 1`). Claims are atomic (`BEGIN IMMEDIATE`), so
several harness processes can share one bus file; the runtime
claims by message id so parallel agents on one topic can never
take each other's handoff. Messages left `inflight` by a crashed
process are requeued on open: unacked work is not done work.
Terminal failures and stops drain their message to dead-letter,
so no zombie work stays queued after a run. The run report carries
bus stats and dead-letter ids.

## Timeout, retry, stop

- Per-attempt `timeout_s` (agent overrides plan). A subprocess that
  exceeds it has its whole process group killed (SIGTERM, then
  SIGKILL). A thread cannot be killed: the attempt is abandoned,
  marked `timeout`, and its late result discarded; builtins
  cooperate with the stop event. This asymmetry is real and named.
- Retry follows `hierarchy.RetryPolicy`: a retry requires a new
  declared changed variable (`retry_changes`, one per retry;
  `increase_timeout` doubles the attempt timeout, other names are
  recorded declarations the operator's agent can read from the
  attempt number). No new change, or an identical failure with no
  change, stops the loop. `max_retries` bounds the total.
- `VesselRuntime.stop()` (also triggered by `max_wall_s`) kills
  running subprocess groups, wakes cooperative thread builtins,
  and blocks every further spawn; unspawned agents report
  `stopped` or `skipped` with zero attempts.

## Trace spans

One root span per run; one child span per attempt (plus `refused`
/ `skipped` spans), carrying agent, layer, kind, attempt, pid for
subprocesses, duration, outcome, and failure signature. Spans are
returned in the run report and optionally appended as JSONL
(`--trace`) for any external backend.

## Honest limits

- Not a sandbox. A subprocess argv is operator-trusted code running
  with the operator's privileges. Contract checks gate whether it
  spawns, not what it can do once running; isolation (containers,
  seccomp, network policy) is operator infrastructure.
- No model is bundled and no claim is verified by spawning: a judge
  agent checks evidence attachment and family independence
  (`hierarchy.verify_claim`), not truth.
- Single host. The bus file can be shared by processes on one
  machine; cross-host execution, a distributed queue, and durable
  exactly-once delivery across hosts remain operator
  infrastructure, as in chapter 17.
- Thread timeouts abandon rather than kill (above); long-running
  work that must be stoppable belongs in a subprocess.
