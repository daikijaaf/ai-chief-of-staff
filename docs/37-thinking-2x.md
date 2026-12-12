# Thinking 2x: vertical 14 x horizontal 10, gates at every transition

Owner direction: thinking at twice the human layer count, gates
included. Splitting layers alone is not depth; the gate at each
transition is what makes the split earn its cost. Frame v3 extends
docs/35 (vertical 7 x lateral 5 x procedure 10 x chain 22).

## Vertical 14 (each cognition layer split in two)
1 raw_capture 生信号捕捉 / 2 signal_validation 信号検証 (signal)
3 affect_detection 感情検出 / 4 affect_appraisal 感情評価 (affect)
5 attention_selection 注意選択 / 6 perception_framing 知覚枠組み
  (perception)
7 episodic_recall 記憶想起 / 8 belief_prior 信念・事前確率 (memory)
9 inference 推論 / 10 falsification 反証可能性 (cognition)
11 confidence_calibration 確信較正 / 12 value_judgment 価値判断
  (metacognition)
13 self_model 自己モデル / 14 will_commitment 意志・決定 (identity)
Each sublayer names its question and failure mode in
modules/thinking_harness.py VERTICAL_14. The split separates acts
humans fuse: capturing vs validating a signal, detecting vs
appraising affect, recalling episodes vs the prior doing the seeing,
inferring vs falsifying, calibrating confidence vs judging value,
self-model vs will. A claim names its sublayer; mixing sublayers
(e.g. raw_capture argued as signal_validation) is a defect.

## Horizontal 10 (each lateral move split in two)
premise_replace / premise_relax (premise_shift);
analogy_domain / analogy_scale (analogy);
inversion_outcome / inversion_process (inversion);
random_stimulus / random_persona (random_entry; persona = third-
person advice, Solomon distance); constraint_remove /
constraint_add (constraint_removal; adding a hard constraint is the
dual move: what survives is core). Same trigger and budget as v2:
credibility < 0.5, uncertainty > 0.6, stuck >= 2, or unanimity;
premise_replace minimum in deep work; lateral budget <= 30% of time.

## Gates at every transition (the point)
transition_gate() guards vertical moves, lateral jumps, and lateral
returns. Vertical and return gates require all of: evidence,
premise fate (survived/fallen/undecided), counterargument,
credibility in [0,1], cost/risk/time_estimate. Missing any: blocked,
named in `missing`. Empty spin: >= 2 cycles without new evidence
blocks the transition. Lateral jump is lighter (premise must be
named) and its output status is hypothesis only; conclusion
eligibility comes only from the lateral_return gate passing in full.
traverse_plan_2x() emits procedure-10 steps landed on named
sublayers, lateral variants when triggered, and the gate spec on
every step. frame_coverage_2x(): vertical x/14, lateral x/10,
procedure x/10, gate pass rate, lateral yield; 0 survivors in >= 5
lateral candidates stops lateral work.

## Premise fates
- "More layers = deeper thinking": fallen as stated. Doubling
  labels without transition gates only doubles vocabulary; depth
  comes from gates forcing evidence/fate/counter at each crossing.
- "Each human layer splits cleanly in two": survived as a working
  split (capture/validate, detect/appraise, recall/prior,
  infer/falsify are real separable acts), undecided whether these
  are the optimal cuts; field traces decide.
- "Lateral variants are distinct moves, not renames": undecided.
  premise_relax vs replace and constraint_add vs remove differ in
  operation; yield per variant is unmeasured (0 field traces).
- "Gates at every transition slow thinking too much": undecided;
  chain-22 pricing (credibility/impact/uncertainty/risk/time)
  decides depth per transition, cost is measured, not assumed.

## Degree and proof limits
Mechanism: implemented and unit-tested (shape 14/10 with parent
counts, gate block/pass, credibility range, cost/risk/time fields,
empty-spin block, hypothesis-only jump, traversal, coverage).
Proof: no field data yet that 14x10+gates beats 7x5 on real deep
answers; gate checks are artifact-field level, gameable by filling
fields with weak content; audit_answer remains keyword level.
Next proof: trace real deep answers, report coverage x/14, x/10,
gate pass rate, lateral yield per variant, blind human rating
frame-2x vs frame-v2 vs no frame.
