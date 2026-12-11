# Pilot metrics (anonymized aggregates)

First live pilot, in the owner's real operation. Aggregates only:
no names, no message content, no company data.

- Period: started 2026-12-11 evening; first report after ~3 hours.
  Small N, day-one numbers. Nothing here is a rate yet.
- Register items: 81
- Decision queue: 44
- Proxy decisions recorded: 3
- Owner overturns: 0 known (in ~3 hours; absence of evidence)
- Supervisor corrections applied: 5
- Overdue items made visible by backfill: 6
- Extraction precision/recall on real chat: NOT measured.
  (Generated natural-phrasing sets: precision 1.000, recall 0.682
  held-out (209 lines after dedup audit); see docs/13. LLM blind labeling agreed 210/210 with
  generator labels before dedup, same-model caveat.)

What this proves: the loop runs in a real operation and corrections
land in code the same day. What it does not prove: decision quality,
time returned, scale, or that the supervisor framing helps.

## Backtest on the day-one snapshot (2026-12-12)

Method: copied the private register, ran `auto-label` then `predict`
at a fixed timestamp (2026-12-12 02:23 JST) against the snapshot.
Aggregates only. Ground truth available in the register is the
overdue flag (open item with due date before 2026-12-12).

- Items: 82 total, 81 open, 44 in the decision queue.
- Due dates filled: 14 of 81 open items. Ground truth is therefore
  incomplete: items without a due date cannot be labeled overdue.
- Known overdue (ground truth): 6.
- Predicted high-risk (risk score >= 0.5): 7 items, of which 6 were
  the known overdue items. Precision 6/7 = 0.857, recall 6/6 = 1.000
  against the known-overdue set.
- Ranking: top 5 predictions contained 5 of 6 known overdue; top 10
  contained all 6. Decision-queue ranking by predicted risk put the
  same 5 in its top 5 and all 6 in its top 10.
- Auto-labels added in the backtest copy: 55 assertions
  (44 decision-pending, 11 overdue-risk).
- Premise rejections in the pilot register: 0 recorded (premises
  table empty in the pilot DB; the gate is tested in the starter
  test suite, not yet exercised by pilot data).
- Proxy decisions recorded: 3 (2 decision items in the register,
  1 decision-outcome audit entry); owner overturns: 0 known.
- Supervisor corrections: 5 logged, 5 marked applied.

Limits, stated plainly:

- **Leakage.** The predictor uses "overdue" as an input feature, so
  precision/recall against the overdue flag is largely circular. It
  verifies the plumbing and ranking, not predictive power. A real
  test predicts future overdue from data available before the due
  date; that requires weeks of snapshots, which do not exist yet.
- **Small N, same day.** 6 positive cases from a pilot ~3 hours old.
  These are counts, not rates with meaning.
- **Incomplete ground truth.** 67 of 81 open items have no due date,
  so false negatives outside the known set are unmeasurable.
- The value of this backtest is that data now accumulates in a form
  (events, weighted labels, outcomes) where a non-circular backtest
  becomes possible as snapshots accrue.

## Backtest over two months (2026-10-12 to 2026-12-12)

Method: reconstructed an anonymized timeline from dated records in
the owner's memory/scene files and goal files (202 dated mentions;
mentions, not items: one item can be mentioned many times), plus the
pilot register snapshot copied into synthetic items carrying only
kind/status/due/needs-confirmation/owner-presence. Ran auto-label
(55 assertions: 44 decision-pending, 11 overdue-risk) then predict.
Aggregates only; no names or content.

Timeline (dated mentions by week from 2026-10-12): week 3: 16,
week 4: 77, week 5: 35, week 6: 8, week 7: 50, week 8: 15
(201 in the listed weeks, 202 total; weeks 0-2 nearly empty in the sources, a coverage gap,
not evidence of inactivity).

Register at snapshot: 82 items (44 questions, 28 actions, 6 gaps,
2 risks, 2 decisions), 81 open, 1 done, 45 needing confirmation.
Due dates filled 14/82 (17%); source timestamps 16/82 (20%).
Missing-data rate is the dominant limit: most items cannot be
labeled overdue or aged at all.

Prediction vs known overdue (6 positives):
- Score >= 0.5: 6 items, all 6 known overdue. Precision 1.000,
  recall 1.000 against the known set.
- Score >= 0.7 (the old escalation threshold): 0 items. The
  threshold was unreachable on real data, so hourly triage would
  never have escalated anything.
- Ranking: top 5 contained 5/6 overdue; top 10 all 6.
- Non-circular check (overdue feature and overdue-risk label
  contribution removed): top 20 contained 0/6 overdue. Without
  leakage the heuristic does not rank overdue items highly, partly
  because items with a filled due date lose the missing-due weight
  that unknown items gain.

Learned change: HIGH_RISK_THRESHOLD 0.7 -> 0.5, the one change the
data justifies. Other weights kept: 6 positives, 83% missing due
dates, and circular features cannot support finer tuning; tuning
to this set would be overfitting to leakage.

Limits: mentions are not items; ground truth covers 17% of items;
precision/recall are circular (overdue is an input feature) and
verify plumbing/ranking only. Real predictive validation needs
snapshots taken before due dates, accumulating from now.
