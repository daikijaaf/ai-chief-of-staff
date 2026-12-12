# Intervention classification, independent measurement, evolution classes

External re-review of v1.63 adopted. Its verdict stands: v1.63 was
an Update (measurement mechanism), not capability evolution. Proof
31 held.

Adopted and implemented v1.64.0
(modules/intervention_measurement.py, 10 tests):

- Intervention classification: necessary-appropriate, unnecessary,
  missed-necessary, owner-voluntary (plus correctly-absent and
  unclassified when necessity is unjudged). Goal is unnecessary
  interventions zero, not total interventions zero. Avoiding a
  necessary consultation counts as a severe failure, so the metric
  cannot be gamed by never asking.
- Autonomy metrics split: owner adoption rate, objective correctness
  rate, resolution rate, and value per resolved item are measured
  separately; adoption alone rewards confirmation burden.
- Independent task measurement bypassing the extractor: tasks are
  recorded directly at execution (success, duration, cost,
  interventions, unknown-task flag), so extractor recall 0/48 no
  longer halts downstream evaluation. Ablation can run in parallel
  on this path.
- Evolution classification: Update (changed), Improvement (metric
  improved), Evolution (gain confirmed in unknown environment),
  Self-Evolution (OS discovered and executed the improvement and
  independent evaluation confirmed it). Missing evidence demotes
  the claim. By this ladder every release so far is an Update,
  except where a frozen metric measurably improved (Improvement).
  No Evolution or Self-Evolution claim is held.
- Ablation deletion guard: non-significance is not equivalence.
  Deletion requires drop within a pre-set margin, sufficient
  sample, no safety degradation, interactions checked, and
  restorability after deletion.

Held: credibility calibration until resolved predictions accumulate
(generation and recording continue now). Full three-track isolation
infrastructure not built; dangerous operations stay in sandbox or
proposal only. Improver/evaluator separation uses existing roles;
when evaluation criteria change, old-criteria results are kept.

Next milestone (adopted): one full autonomous loop without owner
step-by-step instruction: autonomous execution, failure, cause
identification, self-correction, re-execution, proof of improvement.
One objectively proven self-evolution outweighs 100 new features.
Proof 31 held.
