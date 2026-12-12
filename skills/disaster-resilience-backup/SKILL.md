---
name: disaster-resilience-backup
description: Survive device, account, and provider loss with tested restores.
category: Governance
runnable: gap: drills operator-side
---

# Disaster resilience and backup

Survive device, account, and provider loss with tested restores.

## Workflow
1. Backup inventory.
2. 3-2-1 copies.
3. restore drills.
4. credential recovery via vault.
5. provider exit plans.
6. offline essentials.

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
restore drill success; RTO/RPO.

## Standing stops
credential changes owner-only. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
gap: drills operator-side. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
