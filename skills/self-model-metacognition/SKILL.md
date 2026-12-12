---
name: self-model-metacognition
description: Know what the agent knows, misses, and overclaims.
category: Fundamental
runnable: OS-lens/supervisor integration
---

# Self-model and metacognition

Know what the agent knows, misses, and overclaims.

## Workflow
1. Capability inventory with evidence.
2. confidence vs accuracy tracking.
3. premise-miss log.
4. abstain when unmeasured.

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
confidence calibration; abstention quality.

## Standing stops
none. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
OS-lens/supervisor integration. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
