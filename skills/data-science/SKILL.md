---
name: data-science
description: Analysis whose conclusions survive holdout and multiple-comparison discipline.
category: Professional
runnable: helper: describe/correlation/linear_regression stdlib
---

# Data science

Analysis whose conclusions survive holdout and multiple-comparison discipline.

## Workflow
1. Define estimand and leakage paths.
2. EDA with missingness.
3. frozen holdout.
4. baseline first.
5. effect sizes with intervals.
6. correction for multiplicity.
7. negative results reported.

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
holdout metric vs baseline; interval width; leakage checks.

## Standing stops
no causal claim from observational fit alone. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: describe/correlation/linear_regression stdlib. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
