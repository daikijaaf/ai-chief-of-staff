---
name: risk-compliance
description: Risk register with owners, dates, and evidence, not theater.
category: Company
runnable: helper: risk_score
---

# Risk and compliance

Risk register with owners, dates, and evidence, not theater.

## Workflow
1. Identify/assess/treat.
2. control mapping.
3. evidence collection.
4. incident log.
5. audit trail.
6. residual risk accepted explicitly by owner.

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
overdue treatments; audit findings.

## Standing stops
risk acceptance owner-only. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: risk_score. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
