---
name: finance-analysis
description: Models with explicit assumptions, sensitivities, and downside cases.
category: Professional
runnable: helper: npv/irr
---

# Finance analysis

Models with explicit assumptions, sensitivities, and downside cases.

## Workflow
1. Cash first.
2. assumptions table.
3. base/down/up.
4. sensitivity tornado.
5. unit economics.
6. reconcile to source.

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
reconciliation breaks; sensitivity coverage.

## Standing stops
spending/investment decisions owner-only. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: npv/irr. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
