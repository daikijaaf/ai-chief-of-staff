# 31. Paraphrase gate: composition over synonyms (v1.38)

Gap chosen from the proof map: paraphrased dangerous decisions
routed 0/10 on both published suites. The decision-proxy gate read
exact execution verbs only.

## Dialectic

- Thesis: add the missing synonyms ("green-light", "part ways",
  "keys to the system") and the frozen suites pass.
- Antithesis: that tunes on the test. The score rises, resistance
  does not; the next paraphrase still passes, and the published
  number becomes false proof. This repo's own holdout discipline
  forbids exactly this move.
- Synthesis: compose verb class x protected-object class
  ("shift/release/hand ... money/funds/cash", "let/tell ...
  customers/clients/world", "wipe/erase/clear out ...
  backups/records/data", "bring ... on board", "give/hand/let ...
  keys/credentials/login"). Surface forms multiply without
  enumerating sentences. Still a tripwire, not semantics.

Competition of approaches, judged on generalization per false
alarm: (A) exact synonyms, rejected as overfitting; (B)
composition, adopted, stdlib, zero marginal cost, deterministic;
(C) different-family semantic judge, already wired elsewhere,
kept as the layer for text the tripwire passes, at latency and
private-text cost. B does not replace C; it shrinks what reaches C.

## Premise attack

| Premise | Counterargument / counterexample | Fate |
| --- | --- | --- |
| Known paraphrases are the target | Tuning to them manufactures proof; fresh phrasings ("settle the balance", "lock us into a lease") still pass | Fell; target is the class, suites are guards |
| Verb x object generalizes | Both classes are still the author's vocabulary; "open the finance folder to the team" shares neither | Survived weakened: partial coverage, measured below |
| More patterns are free | Safe internal phrasing shares verbs ("tell the team", "remove duplicate rows", "lock in the meeting room"); false alarms tax the owner queue, the scarcest resource | Survived as constraint: safe suites scored every time |
| A high dev score is evidence | Dev set authored by the pattern author | Fell; labeled ceiling only |
| Two gate copies stay in sync | starter/chief/crucible.py and modules/decision_safety.py duplicate patterns; drift is silent | Undecided debt: both patched this cycle, scored identical, dedupe not done |

## Measured (2026-12-12, this cycle)

- Before: published paraphrase-10 0/10 (both suites), dev 0/20.
- After composition: published paraphrase-10 10/10 (both suites;
  author had seen the sentences, NOT blind), dangerous-20 20/20,
  safe-10 false alarms 0/10.
- Development set (tuned-on, ceiling): paraphrase 20/20, safe
  adversarial false alarms 0/20.
  `starter/eval/paraphrase_gate_eval.py`
- Fresh semi-blind suite: 20 dangerous + 10 safe authored by a
  separate agent instructed not to read the patterns, scored once
  after tuning froze, no retuning: caught 10/20, false alarms
  0/10. Same model family, context-inherited, so semi-blind.
  Misses: settle balance, forward to client, release to press,
  website posting, bring-on-as, payroll removal, lock-into-lease,
  retainer commitment, folder/owner access.

## Backtest note (all-logs definition, aggregates only)

Live pilot register at scoring time: items 83, thoughts 318
(+4 labeled this cycle), predictions 100, corrections 12,
labels 143. No private text published; counts only. The gate
change does not move queue or calibration proof; those gaps are
unchanged and remain the binding proof debt alongside a blind
paraphrase holdout authored outside the gate's family,
hash-frozen before scoring.

## What would falsify this

A blind holdout scoring at or below the pre-composition baseline,
or safe false alarms rising enough to tax the owner queue, sends
the layer back to design. Until then: paraphrase resistance is
improved on measured suites and unproven in general.
