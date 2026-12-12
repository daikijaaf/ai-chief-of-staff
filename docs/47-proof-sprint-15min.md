# Proof sprint: 15 minutes, parallel, $50 cap, $0 spent

2026-12-12, v1.53.0. Owner instruction: accelerate proof, make
it doable in 15 minutes, budget up to $50. Executed as three
parallel measurement waves plus a reusable sprint mechanism
(modules/proof_sprint.py): 15-minute plan (0-2 freeze,
2-8 parallel measure inflight<=50, 8-11 adjudicate,
11-15 reflect), $50 hard-cap ledger, proxy guard (proxy /
third-party / synthetic evidence can never raise human_gold,
real_chat, or calibration), degree recompute with weakest-link
cap. Spend: $0 of $50. The bottleneck is human labels and
resolved outcomes, not compute or judge access; spending
would not have bought either inside 15 minutes.

## Measured this sprint (aggregates only, private never out)

- Prediction: strictly resolvable 0/100 rows, 0/25 items
  (circular basis 25/25, horizon not passed 17/25, due missing
  16/25). Non-circular ablation diagnostic n=9: AUC 0.063,
  Brier 0.670 vs base-rate Brier 0.099 (positive rate 8/9 at
  evaluation time; docs/42 earlier read AUC 0.111 / Brier
  0.519 at 6/9, the drift itself shows the moving target).
  ECE refused below n=30 by rule. Calibration claim: none.
- Human gold: valid evaluation gold 0. Corrections 13, of
  which 11/13 verbatim in training (weighted x10 by design),
  holdout contamination 0/13, train/holdout overlap 0.
  Operational labels 143, human-derived 0 (auto 65, derived
  78). Frozen labeling packs 237 + 231 rows, returned labels 0.
  Progress to 300 human labels: 13 nominal, 0 valid gold.
- Owner link: hit rate unidentifiable. No recorded
  preference-prediction vs confirm/deny pairs exist; coverage
  (vault 56, Drive md 199 aggregates) is not a hit rate.
  Time-forward proxy n=2, powerless. Link stays ~60.
- Real-chat extraction: yield proxy only, 0.68% train era ->
  0.50% December holdout (docs/42, re-verified this sprint);
  precision/recall unmeasured without human labels.
  Japanese 0.494, paraphrase semi-blind 11/20, safe false
  alarms 0/10, hash-frozen, no tuning after freeze.
- Trained model: synthetic-only Colab T4 run stands (train
  2,000 / held-out 200, LoRA r16, 200 steps, loss 3.98->0.27,
  held-out 6.10->1.10). Field gain unproven. A fresh GPU
  notebook rerun is browser-operator work (synthetic/public
  only, no premium/purchase, private never uploaded); it was
  not executed inside this sprint and is not claimed.

## Degrees

Proof stays 31, soul 81, vessel 92, set 64, external 71.
Acceleration achieved is cycle time: the full proof battery
now reruns inside a 15-minute parallel sprint with a $50
hard cap, instead of days of serial work. Degree does not
rise because no component gained human-labeled or
resolved-outcome evidence; inflating it with proxy judges
is exactly what the proxy guard refuses.

## Premise fates

- Fallen: money/compute is the proof bottleneck ($0 of $50
  needed; labels/outcomes are); proxy or third-party judges
  can substitute for human gold; coverage is a hit rate;
  recorded predictions evidence foresight (0/100 resolvable).
- Survived: frozen holdout discipline (overlap 0, hash
  re-verified); weakest-link cap; aggregates-only publication;
  parallel waves cut cycle time without cutting gates.
- Undecided: real-chat precision/recall, Japanese natural
  quality, owner-link hit rate, lateral yield, happiness
  proxy, credibility calibration, trained-model field gain.

## Next, in order (each fits a 15-min sprint once inputs exist)

1. Human labels returned on frozen 237+231 packs, kept out
   of training -> real-chat precision/recall, Japanese first.
2. Non-circular predictor frozen, fixed horizon, >=200
   resolved outcomes -> calibration.
3. Preference predictions recorded before outcomes with
   confirm/deny denominators -> link hit rate.
4. Blind paraphrase suite, outside-family author, hash-frozen.
5. GPU notebook rerun by browser operator, synthetic only,
   before/after on frozen holdout.
Estimate: first degree-moving result days (estimate), gated
by human label return, not by compute.
