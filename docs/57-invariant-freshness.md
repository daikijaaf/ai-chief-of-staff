# Invariant freshness: expected jobs + same-cycle predictions (v1.60.0)

Evolution cycle 2026-12-12. Gap: the last two checks from
supervisor correction #13 (expected-job presence, same-cycle
prediction freshness) were recorded unimplemented in docs/51.

## Dialectic

- Premise attacked: "every open item is predicted each cycle."
  Counterexample in code and data: predict_all caps at the top 20
  by risk; live register had 20 items with a prediction in the last
  2h out of 82 open. Premise fell. Competition: (A) raise the cap
  (unmeasured cost, changes ranking semantics), (B) count open
  items without a fresh prediction as missing/unmeasured and make
  only the same-cycle break a violation, (C) stay silent. B won.
- Premise attacked: "a job that ran recently is healthy / a job
  that never ran is broken." A failed run is not an ok run (only
  status='ok' counts), and never-run on a fresh install breaks
  nothing, so never-run is missing, not a violation. Stale means
  last ok older than twice cadence (watchdog convention).
- Premise survived with a scar: the 2x-cadence rule flags the two
  15-minute-cadence jobs when the runner ticks hourly (live ages
  1.01h vs 0.5h threshold). Whether the declared cadence or the
  runner is wrong is undecided; the gate reports the mismatch
  instead of hiding it.

## Implemented

check_invariants(register, now, schedule, prediction_fresh_hours)
adds violations stale_expected_jobs and
predictions_stale_vs_last_triage (newest prediction older than the
last ok hourly-triage run beyond 60s), missing
expected_jobs_never_run_ok and open_without_fresh_prediction, and
a freshness block (per-job ok age hours, newest prediction age).
CLI: invariants --schedule.

## Backtest (all-logs definition, anonymized aggregates)

Live register copy, read-only: stale_expected_jobs=2 (the two
15-minute jobs above), predictions_stale_vs_last_triage=0,
expected_jobs_never_run_ok=0, open_without_fresh_prediction=62/82
(the top-20 cap, now measured instead of assumed). Also newly
visible since the 13:29 run: duplicate_label_assertions_7d=2
(was 0); append-only, counted, not deleted. 280 starter tests
pass (3 new). Proof 31 held; human gold / real-chat / calibration
holes untouched. $0 spent.
