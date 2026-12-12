---
name: coding
description: Correct, tested, minimal code changes with evidence.
category: Professional
runnable: helper: code_review_scan (secrets/TODO/debug/print)
---

# Coding

Correct, tested, minimal code changes with evidence.

## Workflow
1. Reproduce first.
2. smallest change.
3. tests before/after.
4. type/lint.
5. diff review for secrets and scope creep.
6. commit message states evidence.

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
tests pass; regression count; diff size.

## Standing stops
no deploy/irreversible migration without owner. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: code_review_scan (secrets/TODO/debug/print). Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
