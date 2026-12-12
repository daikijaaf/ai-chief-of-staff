# Proof backtest over all past data

2026-12-12, v1.48.0. Backtest definition (owner, standing):
prove with ALL logs and data inside the agent account. This run
executes that definition end to end. Aggregates only; private
content never published. Script:
`starter/eval/proof_backtest_all.py`, results:
`starter/eval/proof-backtest-all-results.json`.

## Inventory actually used

Daily logs 44 files / 88,073 lines, scenes 8, people 84,
groups 7, vault 56 files / 194,059 chars (hash+aggregate only),
media 36 records, generated manifest lines 1,499,984, register
83 items / 322 thoughts / 554 events / 741 audit / 13
corrections, 24 register backup snapshots. Mailbox connector is
not connected; mail aggregates exist only inside daily-log
lines already counted. No mailbox was read.

## Findings (new measurements, not repeats)

- Prediction, non-circular: removing the circular overdue
  basis components from recorded scores leaves AUC 0.111 and
  Brier 0.519 against the overdue outcome, worse than the
  base-rate Brier 0.222 (eligible n=9 of 25 distinct items,
  positive rate 0.667). The circular score shows AUC 1.0,
  which is the leak, not foresight. Verdict: the current
  predictor is anti-predictive once its circular feature is
  removed; calibration component stays 0 until a non-circular
  predictor beats base rate on >=200 resolved outcomes.
- Leakage audit: tuning/holdout overlap 0 (7,210 vs 3,099).
  But 11 of 13 human corrections appear verbatim in the
  training pack (weighted x10 by design), so correction replay
  is NOT valid evaluation gold. Human label share in
  operational labels is 0.0 (auto 65, derived 78). Human gold
  remains 13/300 and is training-contaminated for replay.
- Real-chat proxy, time-forward: rule extractor yield on real
  daily-log lines is 0.68% in the train era (365/53,641,
  Wilson95 0.61-0.75%) and 0.50% in the December holdout era
  (87/17,299, Wilson95 0.41-0.62%); Japanese share 47% -> 51%.
  Yield is a proxy only: precision/recall on real lines remain
  unmeasured without human labels. The holdout yield drop is
  consistent with Japanese weakness (0.494) but does not prove
  it.
- Queue time series across 24 snapshots: items 64 -> 83,
  due-present rate 0% -> 18.1%, source-present 0% -> 21.7%,
  both plateaued since 01:41; done stuck at 1. Completeness
  repair stopped; queue is not shrinking. This is the cheapest
  proof repair and it is stalled, recorded as a negative result.
- Correction replay: extractor produced an item on 3/13
  corrections, premise keywords flagged 11/13 (contaminated,
  see leakage; reported for failure-mode coverage only).
- Paraphrase semi-blind re-run verified hash-frozen: caught
  11/20, safe false alarms 0/10, no tuning after freeze.

## Premise fates

- Fallen: recorded predictions evidence foresight (circular
  AUC 1.0, non-circular AUC 0.111); corrections can serve as
  replay gold (11/13 in training); queue completeness is
  improving (plateau since 01:41); volume is evidence
  (1.5M generated lines, human label share 0).
- Survived: frozen holdout discipline (overlap 0, hash
  re-verified); aggregates-only publication; weakest-link cap.
- Undecided: real-chat precision/recall, Japanese extraction
  quality on natural lines, owner-link hit rate, lateral yield.

## Degrees

Proof stays 31: calibration already floored at 0, real-chat
component still 0 (yield proxy is not precision), human gold
unchanged 13/300. Evidence quality rose; the degree did not,
which is the proof phase working as designed. Soul 81, vessel
92, set 64, external 71 unchanged.

## Next proof, in order

1. Non-circular predictor that beats base rate, then >=200
   resolved outcomes.
2. Human labels 13 -> 300 on frozen packs, kept out of training.
3. Real-chat precision/recall with human labels, Japanese first.
4. Resume due/source backfill (plateau is the finding).
5. Blind paraphrase suite, outside-family author.
