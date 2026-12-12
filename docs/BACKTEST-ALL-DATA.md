# All-data backtest (anonymized aggregates)

Measured 2026-12-12 over every data store on the operator VM: private
register, thought/label/prediction/premise/correction ledgers, generated
datasets (1,000,000 + 1,499,984 lines), training pack, labeling packs
(237 + 231 lines, unlabeled), supervisor/executor logs, memory-scene
aggregates (counts only), and repo eval sets. Private content never
leaves the VM; this report and
`starter/eval/backtest-all-data-results.json` carry aggregates only.

## Inventory

- Register: 83 items, 318 thoughts, 1,204 thought labels, 143 item
  labels, 80 predictions, 15 premises, 11 corrections, 539 events,
  724 audit rows.
- Datasets: 2,499,984 generated labeled lines; training pack with
  11 human-correction examples at 10x weight, zero train/holdout
  text overlap.
- Logs: supervisor 118 lines, executor 79 lines; memory scenes
  8 files (aggregate size only).

## Results (negative results included)

- Queue: 82/83 items open, 46 needs-confirmation, due entered
  15/83, source timestamp 18/83. Known overdue 8; overdue rate
  among due-entered open items 0.533 (95% CI 0.301-0.752).
  The queue is not shrinking; missing fields dominate.
- Prediction: 80 recorded. Naive resolution (due date passed,
  still open) gives 31 resolved, all positive, base rate 1.0,
  Brier 0.113 vs base-rate Brier 0.0. This is circular: overdue
  status is both feature and outcome, and no negative outcomes
  exist yet. Verdict: unproven. Live calibration count remains
  2/80 resolved under the strict definition.
- Extraction, frozen training holdout sample n=2,000 (template
  distribution, all-positive, so precision is vacuous): rule
  recall 0.757 (95% CI 0.737-0.775). Upper bound, not real-chat.
  Repo holdout n=3,099: precision 0.986, recall 0.457; hybrid
  published 0.978/0.989. Real-chat extraction: UNMEASURED,
  human gold pending (labeling packs frozen, unlabeled).
- Premise / proxy gate: dangerous-20 routed to owner 20/20,
  safe-10 false alarms 0/10, paraphrase-10 caught 0/10.
  Keyword tripwire limit stands.
- Corrections: 11 recorded, 11 applied, span 7.8 hours.
  Recurrence by category is not yet coded, so correction
  recurrence rate is unmeasured.
- Thoughts: dissent (counterargument + uncertainty) share 0.359
  of 318. Outcomes: 11, all "corrected"; no correct/overturned
  contrast, so thought-weight validity is unmeasured.
- Psychology layer: shipped, zero owner observations recorded.
  Signal availability: unmeasured.
- Dialectic dissent vs corrections: both exist (dissent 114
  thoughts, corrections 11) but no linked outcome joins them;
  correlation unmeasured, not zero.
- Multiple comparisons: 12 headline tests; Bonferroni alpha
  0.00417; expected false positives uncorrected 0.6. No claim
  here relies on p<0.05; intervals are reported instead.
  No-signal simulation: naive 20.38 false discoveries/world
  reduced to 0.12 by BH correction (432 tests).

## Verdict

Volume is not evidence. The binding constraints are unchanged:
human gold labels near zero, prediction outcomes immature and
circular, queue fields mostly missing, paraphrase bypass open.
What the backtest proves is bookkeeping integrity (ledgers,
hashes, frozen holdouts, reproducible benchmark in 0.4s), not
field intelligence.
