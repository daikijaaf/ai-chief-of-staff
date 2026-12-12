---
name: health-support
description: Non-clinical support: routines, tracking, questions for clinicians.
category: Human
runnable: playbook-only, non-clinical
---

# Health, sleep, nutrition, exercise support

Non-clinical support: routines, tracking, questions for clinicians.

## Workflow
1. Track sleep/activity/meals as owner reports.
2. routine design.
3. red-flag symptoms route to professional.
4. no diagnosis or treatment claims.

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
adherence; owner-reported energy.

## Standing stops
medical decisions owner+clinician. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
playbook-only, non-clinical. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
