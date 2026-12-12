# Multi-agent hierarchy

Explicit org layers, delegation, and the remaining multi-agent
mechanisms. Code: `starter/chief/hierarchy.py`, standalone copy
`modules/hierarchy.py`. CLI: `hierarchy-show`, `delegate-check`,
`escalate`.

## Layers (authority order)

| Layer | Mandate | Delegates to | Writes | Budget share |
|---|---|---|---|---|
| owner | vision/constants; final on spending, external sending, irreversible, people/contract | supervisor, coordinator, executor, judge | vision, premise, decision, label, item, correction, budget | 0% |
| supervisor | objective third-person evaluation/correction (Solomon distance); never executes | coordinator, judge | correction, gap, risk, question, counterargument, label | 10% |
| coordinator | decomposes, delegates, integrates, arbitrates branches, owns synthesis | executor, worker, judge | task, handoff, synthesis, item, decision-proposal | 15% |
| executor | the 12 roles, reversible work inside role write permissions (`identity.ROLE_WRITE_PERMISSIONS`) | worker | item, thought, evidence (role-restricted) | 25% |
| worker | subagents: one bounded task, evidence-backed report | worker only below depth limit | evidence, artifact, report | 40% |
| judge | different-family verification; veto on claims; no execution/delegation | nobody | verdict, counterargument | 10% |

Depth limit: `MAX_DEPTH = 2` (coordinator -> worker -> worker).
Upward delegation is refused; supervisor delegates evaluation,
never execution; judges delegate nothing.

## Handoff contract

Every delegation carries: task, outcome, context, constraints,
deliverable, verification, budget, stop_conditions. Missing any
field = refused handoff. Workers never guess outcome or stop
rules. Child agents do not inherit parent context: everything
needed travels inside the contract.

## Verification of subagent claims

A claim is unverified until evidence is attached and a judge
outside the author and attacker families accepts
(family-counting: same-family agreement is one vote, not
independence). Coordinator synthesis must restate the full
deliverable, not narrate child updates.

## Branch competition arbitration

Safety veto first (any safety violation disqualifies), then
evidence score. Ties preserve both branches (minority
preservation); never coin-flip a winner.

## Failure / retry / stop

Identical failure twice without a changed variable stops the
loop. Retry only with one material variable changed; retry
budget is finite. Unknown-outcome irreversible actions are
never repeated.

## Escalation

Standing stops (spending, external sending, irreversible,
people/contract) escalate to the owner from any layer.
Operational triggers (premise conflict, budget, judge veto,
deadlock, starvation, missing evidence, depth) resolve at the
lowest competent layer, rising one layer per unresolved cycle.

## Remaining mechanisms (runnable vs design)

Runnable (stdlib, tested): message bus/handoff queue
(publish/claim/ack/nack, dead-letter), shared-memory versioned
store with optimistic concurrency and downward-overwrite
refusal for premise/decision keys, per-layer resource/cost
allocator, per-agent tracer spans, live evaluation harness
(per-layer success/evidence/cost/latency, unmeasured named),
deadlock cycle detection, starvation aging detection.

Design-only (honest): no live multi-process runtime is bundled.
The operator harness spawns real agents and must enforce these
contracts at spawn/handoff time; policy code cannot stop a
harness that ignores it. Durable distributed queue, cross-host
shared memory, and automatic branch execution remain operator
infrastructure.
