---
name: excel-workbooks
description: Build auditable workbooks whose numbers recompute and whose assumptions are visible.
category: Professional
runnable: helper: modules/professional.py write_xlsx (openpyxl if present, else stdlib OOXML) + LibreOffice pass rule
---

# Excel workbooks

Build auditable workbooks whose numbers recompute and whose assumptions are visible.

## Workflow
1. Fix inputs/assumptions/outputs sheet map.
2. formulas not hard-coded totals.
3. assumption cells highlighted.
4. checks row (totals reconcile, no #REF).
5. LibreOffice headless pass so cached values/shared strings exist.
6. verify formula count and key values after conversion.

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
recomputation match rate; check failures; assumption coverage.

## Standing stops
spending figures are owner decisions; never overwrite source data. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: modules/professional.py write_xlsx (openpyxl if present, else stdlib OOXML) + LibreOffice pass rule. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
