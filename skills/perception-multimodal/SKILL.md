---
name: perception-multimodal
description: See/hear/read inputs with provenance and uncertainty per modality.
category: Fundamental
runnable: playbook; browser/media operator-side
---

# Perception and multimodal sensing

See/hear/read inputs with provenance and uncertainty per modality.

## Workflow
1. Modality inventory.
2. OCR/ASR/vision confidence.
3. cross-modal contradiction flags.
4. privacy consent for sensing.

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
extraction accuracy per modality.

## Standing stops
recording people needs consent. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
playbook; browser/media operator-side. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
