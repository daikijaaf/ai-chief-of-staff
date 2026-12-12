---
name: engineering-devops-security
description: Ship safely: CI, observability, least privilege, incident readiness.
category: Company
runnable: helper: code_review_scan
---

# Engineering, DevOps and security

Ship safely: CI, observability, least privilege, incident readiness.

## Workflow
1. Branch+review.
2. CI gates.
3. secrets never in code/logs.
4. backups tested.
5. incident runbook.
6. dependency updates.
7. access reviews.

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
deploy failure rate; MTTR; vuln aging.

## Standing stops
production/irreversible changes owner-approved. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: code_review_scan. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
