# 64. Stale-job attribution: structural vs stopped (v1.67.0)

Gap: stale_expected_jobs=2 persisted across cycles as a bare count.
Which jobs, and whether the schedule or the runner was wrong, was
undecided and unattributable from the gate output.

## Dialectic

- Premise "relax cadence to match the runner" fell: the 0.25h
  cadence encodes an owner intent (check roughly every 10-15 min);
  relaxing it greens the gate by deleting the requirement.
- Premise "stale count alone is actionable" fell: a count cannot
  distinguish a job that stopped from a cadence the observed runner
  can never satisfy.
- Competition: relax cadence / leave count / name + classify.
  Name + classify won.

## Backtest (live register copy, anonymized aggregates)

- chat-check and directive-inbox: 18 ok runs each, median interval
  1.0h, min interval 0.73h, stale threshold 0.5h (2 x 0.25h). Even
  the fastest observed cycle exceeds the threshold, so staleness in
  the tail of every cycle is guaranteed: structural, not stopped.
- hourly-triage median interval 1.97h vs threshold 2.0h and
  watchdog 1.87h vs 2.0h: near-structural, flagged only if stale.

## Change

freshness.stale_jobs names each stale job with age_hours,
cadence_hours, threshold_hours, median_interval_hours (ok runs),
and structural=true when the median interval alone exceeds the
threshold. The violation count is unchanged; a structural stale is
still a violation, now attributable to a schedule/runner mismatch
whose fix (faster runner or owner-approved cadence change) stays an
owner decision. 2 tests: structural runner mismatch, and stopped
job at matched cadence (not structural). 285 starter tests pass.

Classification: Update (measurement attribution). Proof 31 held.
Spend $0.
