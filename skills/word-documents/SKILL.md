---
name: word-documents
description: Editable text documents that read as the principal's own work for a named reader.
category: Professional
runnable: helper: write_docx minimal OOXML
---

# Word documents

Editable text documents that read as the principal's own work for a named reader.

## Workflow
1. Classify deliverable and reader in one line.
2. premises/definitions inside document.
3. conclusion and basis first.
4. nested bullets max 3 levels.
5. no em-dashes/spoken phrasing.
6. handover notes.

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
reader can act without source docs; unverified lines stated.

## Standing stops
external sending needs owner approval. Spending, external sending, irreversible decisions, and
people-evaluation/contract matters stay with the owner at every
proxy tier. Private data never goes to free routes.

## Implementation status
helper: write_docx minimal OOXML. Playbook governs judgment; runnable helpers are tripwires and
bookkeeping, not understanding. Gaps stated, not papered over.
