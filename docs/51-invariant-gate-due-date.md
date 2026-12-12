# Invariant gate + date-only due semantics (v1.55.0)

Evolution cycle 2026-12-12. Gap chosen from the proof map:
supervisor correction #13 (invariant gate recorded in a ledger
file, never implemented) and its sibling defect found the same
day: a date-only due was read as start-of-day UTC, so items were
marked overdue (auto-label weight 0.7 -> 0.95) on the morning of
their due date.

## Dialectic

- Premise attacked: "due = the instant the due string parses to."
  Counterexample: every due in the live register was date-only
  (15/15), and a calendar day named as a deadline means "by that
  day", not "before it starts". Premise fell.
- Competition: (A) change `parse_dt` globally, (B) add
  `due_deadline()` used only at overdue-semantics sites
  (auto-label, prediction features, similar-overdue, outcome,
  calibration outcome moment, queue ranking). B won: A would
  shift created/updated timestamps and ordering for a deadline
  rule. Datetime dues keep their exact instant; date-only dues
  get the following midnight (exclusive). Internal times are UTC,
  so for an owner east of UTC the error direction is a few hours
  of grace, never a false overdue. That trade is stated, not
  hidden; a timezone-aware variant is future work, unmeasured.
- Premise survived: append-only labels. The two historical false
  overdue assertions stay in the ledger as evidence; the gate
  counts them instead of deleting them.

## Backtest (all-logs definition, anonymized aggregates)

Live register, read-only: 15 items with due, all date-only;
2 auto overdue-risk assertions at weight >= 0.95 dated on/before
their due date (the defect, observed, not simulated). After the
fix the same state yields due-soon (0.7) on the due date and
overdue (0.95) only from the next day; regression tests pin both.

## Invariant gate

`starter/chief/invariants.py`, CLI `invariants`: read-only checks
that must be zero (duplicate label assertions within 7 days at
same item/label/source/weight, empty normalized titles, orphan
labels, false overdue on a date-only due date) plus missing-field
counts reported as unmeasured state (due/source_ts/
definition_of_done), never as health. First run on the live
register copy: violations 0/0/0 except false_overdue=2 (the
historical rows above); missing 67/64/78. A cycle may not report
"ok" while a violation is non-zero. Expected-job presence and
same-cycle prediction freshness from correction #13 remain
unimplemented and are not claimed.

## Verification

276 starter tests + 324 module tests pass (7 new). Proof degree
unchanged at 31: one defect class closed mechanically, human
gold / real-chat / calibration holes untouched. $0 spent.
