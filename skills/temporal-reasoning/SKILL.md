---
name: temporal-reasoning
description: Deadlines, durations, and sequences handled explicitly.
category: Fundamental
runnable: register integration; helper schedule_conflicts
---

# Time and temporal reasoning

Deadlines, durations, and sequences handled explicitly.

## Workflow
1. Timezone discipline.
2. due-date extraction with source timestamps.
3. aging queues.
4. forecast with base rates.
5. calendar conflict checks.

## Quality gates
- Preflight spec first (facts in owner's words, governing preferences,
  which constant it serves: user P00 > Revenue P0 > transaction P1,
  authorship/premises, output shape) for substantial work.
- Premise check: list premises incl. agent-created definitions, attack
  each with counterargument + counterexample, state fate
  (survived/fallen/undecided) in conclusion.
- Evidence: primary sources, dates, scale numbers; observed vs
  estimate labeled; unmeasured is not healthy.
- Deliverable in editable format (docx/xlsx/pptx, never PDF as the
  deliverable) with handover notes: choice made and why, one thing
  left out, numbers that will move, what reader may change directly,
  intended reader in one line.
- Record thoughts/labels/weights and prediction where outcome is
  checkable; corrections become human gold.

## Metrics
overdue count; forecast calibration.

## Standing stops
commitments owner-approved. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
register integration; helper schedule_conflicts. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
