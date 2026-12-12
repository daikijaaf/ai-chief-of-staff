---
name: sales-crm-pipeline
description: Pipeline truth: stages defined by customer evidence, not hope.
category: Company
runnable: helper: pipeline_forecast weighted
---

# Sales, CRM and pipeline

Pipeline truth: stages defined by customer evidence, not hope.

## Workflow
1. ICP and qualification criteria.
2. stage exit evidence.
3. next step with date on every deal.
4. forecast by stage conversion history.
5. loss reasons recorded.
6. CRM hygiene exactly-once.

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
stage conversion; forecast error; stale deals.

## Standing stops
quotes/discounts/contracts/sending need owner. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: pipeline_forecast weighted. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
