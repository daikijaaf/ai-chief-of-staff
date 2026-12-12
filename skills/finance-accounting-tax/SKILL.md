---
name: finance-accounting-tax
description: Books that reconcile; tax questions routed, not guessed.
category: Company
runnable: helper: npv/irr; playbook for close
---

# Finance, accounting and tax basics

Books that reconcile; tax questions routed, not guessed.

## Workflow
1. Chart of accounts.
2. monthly close checklist.
3. reconcile bank/AR/AP.
4. cash forecast 13 weeks.
5. tax calendar by jurisdiction.
6. CPA review gate.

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
close days; reconciliation breaks; forecast error.

## Standing stops
payments/filings owner+CPA. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: npv/irr; playbook for close. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
