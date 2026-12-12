# Backtest: all logs and data inside Muse (anonymized aggregates)

Definition (owner, 2026-12-12): "backtest" means empirical verification
using ALL logs and data inside Muse: chats, memory, registers,
thought ledger, corrections, predictions, goals/supervisor logs,
media collection, and generated data. Private data is never
published; only anonymized aggregates appear here and in
`starter/eval/backtest-all-logs-results.json`.

Measured 2026-12-12. This extends `BACKTEST-ALL-DATA.md` to the
full Muse estate.

## Inventory (counts and sizes only)

- Memory: 148 files, 42.8 MB; 84 people pages, 7 group pages,
  8 scene files. Character volume is dominated by index/bank
  stores, so it is not used as an evidence quantity.
- Goals: 1,433 files, 188.7 MB; 330 hidden log files,
  56,715 log lines.
- Pilot: 148 files, 80.9 MB. Register 83 items (44 question,
  28 action, 6 gap, 3 risk, 2 decision; 82 open, 1 done),
  318 thoughts, 1,204 thought labels, 141 item labels,
  80 predictions, 15 premises, 12 corrections (12 applied),
  543 events, 729 audit rows, 46 job runs.
- Thought types: counterargument 72, premise 62, evidence 59,
  decision 44, uncertainty 42, option 39. Dissent share
  (counterargument + uncertainty) 114/318 = 0.358.
- Datasets: 2,499,984 generated labeled lines; training pack
  54,110 train / 10,800 holdout; labeling packs 237 + 231 lines
  unlabeled; media ingest 20 items (watchlist 13, risk 5,
  none 2), X blocked by login wall, recorded as 0.
- Projects: 7,576 files, 360.4 MB across labs and this repo.
- Skills: 88 OS skills + 72 accumulated Muse skills registered.

## Time-forward results

- Decision queue: 82/83 open (0.988, 95% CI 0.935-0.998).
  Due entered 15/83 (0.181, CI 0.113-0.277); source timestamp
  18/83; needs-confirmation 46/83. Known overdue 8.
  The queue does not shrink; field missingness is the binding
  constraint, not ranking.
- Corrections: 12 recorded, 12 applied. Premise misses are
  visible only through corrections; with 15 premises seeded
  after most corrections, premise-gate recall on real misses
  is unmeasured (keyword tripwire: dangerous-20 20/20,
  paraphrase-10 0/10).
- Prediction: 80 recorded, mean score 0.533. Strict resolved
  2/80; naive resolution is circular (overdue is feature and
  outcome, all-positive, no contrast). Calibration unproven;
  Brier vs base rate not meaningful until negative outcomes
  exist. Proven threshold remains >=200 resolved.
- Extraction: template holdout recall 0.757 (CI 0.737-0.775,
  n=2,000, all-positive so precision vacuous); repo holdout
  precision 0.986 / recall 0.457; hybrid 0.978/0.989.
  Real-chat extraction UNMEASURED: human gold is 12 corrections
  plus unlabeled frozen packs. Japanese remains weakest
  (0.494 on original holdout).
- Thought weights: mean confidence 0.762; outcomes 11, all
  "corrected", no correct/overturned contrast. Weight validity
  unmeasured.
- Psychology: 13 domains / 55 variables shipped; owner
  observations recorded: 0. Signal availability unmeasured.
  Media psych labels are text-observable signals only.
- Skill coverage: registry complete by construction; usage
  frequency per skill is not instrumented, so coverage of
  real work is unmeasured, not 100%.

## Leakage and circularity audit

- Synthetic/template data can move no operational weight
  (enforced); template holdout numbers are upper bounds.
- Prediction outcome definition overlaps its features:
  circular, flagged, not claimed.
- Corrections are both training signal (10x) and evaluation
  evidence: leakage if reused as gold. Frozen labeling packs
  are the clean path and remain unlabeled.
- Memory/index volume double-counts source material; excluded
  from evidence quantities.
- Multiple comparisons: headline tests ~14; Bonferroni alpha
  0.0036; no claim rests on p<0.05, intervals reported.
  BH correction reduces no-signal false discoveries from
  20.38 to 0.12 per world (432 tests).

## Verdict

Under the owner's definition, the full-estate backtest proves
bookkeeping integrity and honest negative results, not field
intelligence. Proof gaps, in order: human gold labels,
prediction outcomes with contrast, queue field completion,
paraphrase-proof premise judgment, trained-model performance,
psych signal observations, skill-usage instrumentation.
