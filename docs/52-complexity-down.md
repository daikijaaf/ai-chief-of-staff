# Complexity down, effectiveness up (v1.56.0)

External opinions judged. Winners implemented in
`modules/evolution_kernel.py` (one module, stdlib):

- Strict evolution definition: change alone is not evolution,
  accumulation is not learning, self-evaluation is not improvement.
  Adoption requires independent-family evaluation on unknown tasks;
  equal performance adopts only if simpler/cheaper (deletion counts);
  regression rolls back to a hashed snapshot.
- Action capability envelope: routing by static tool schema
  (send/spend/delete/permission = IRREVERSIBLE -> owner queue);
  an LLM claiming "reversible" is ignored. Text scanning stays
  only as the zero-cost fast path. Paraphrase can no longer bypass
  the execution layer structurally.
- Before/after benchmark compare (higher-better and lower-better
  metrics). Measured this change: benchmark.py 0.44s before,
  0.41s after; dangerous 20/20, paraphrase 10/10, safe false 0/10,
  extraction holdout P0.986/R0.457 unchanged. No performance claim
  beyond unchanged-with-gates.
- Memory hygiene: exact dedupe, stale weight decay (half-life
  90d, forgetting as decay), contradiction surfacing by key.
- Japanese error classification: FP/FN dominance first; ambiguous
  business phrases (検討します etc.) route to a classifier, rules
  keep deterministic patterns only. Consistent with measured
  external holdout P0.967/R0.250: FN dominates.
- Short-horizon predictions only (1-7 days admissible); long-span
  predictions were why calibration stayed unresolvable.
- Model abstraction: family is data; judge must differ from author.

Rejected with reasons:
- Wholesale module deletion / root slimming / README rewrite:
  modules with zero imports still carry tested mechanisms and
  inbound doc links; deleting without equal-performance evidence
  violates the adopted definition itself. Freeze + deletion
  criterion adopted instead; deletion proceeds per-module only
  with benchmark parity.
- pyproject: already exists in starter/; duplicating at root
  adds complexity, rejected.
- Synthetic stop: already frozen (synthetic floor, human gold
  pending); human gold 100 remains the bottleneck, not code.
- Architecture rename (kernel/cognition/...): adopted as the
  mapping below, not as a file reshuffle.

Architecture mapping: Core Kernel = evolution_kernel envelope +
opinion_gate freeze; Cognition = premise/thinking modules;
Memory = thought ledger + hygiene; Execution = hierarchy/parallel;
Evaluation = holdout/human_gold/benchmark; Evolution = adopt/
rollback above; Model layer = router + ModelAdapter.

Premise fates: fallen = more features = evolution, text gate
suffices, accumulation = learning. Survived = independent
evaluation, deletion as evolution, schema routing. Undecided =
whether kernel gates change field outcomes (needs human gold).
Degrees held: soul81 vessel90 proof31 (demoted indices).
