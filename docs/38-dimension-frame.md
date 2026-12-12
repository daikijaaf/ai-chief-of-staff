# 20次元思考フレーム (Twenty-Dimension Mind Frame)

Thinking / cognition / mind dimension frame, named by the owner.
A dimension is strict: it moves while others are held, changes a
judgment when it moves, and is backed by register data (observable
fields + credibility), updated by evidence. Language, culture,
religion, country, discipline, domain are facets/registries, not
dimensions; they inform axes, they do not move judgments alone.

## The 20 dimensions
1 vertical_depth 縦の深さ (14 sublayers, docs/37)
2 lateral_jump 横の跳躍 (10 lateral variants, hypothesis-only)
3 time 時間 (freshness decay, prediction due/scoring)
4 other_perspective 他者の視点 (owner/counterpart/third party)
5 possibility 可能性 (options/counterfactuals, EVI)
6 value 価値 (owner-stated value decides ties)
7 self_correction 自己修正 (premise fates, redefinition)
8 federation 連邦 (independent other agents/models, anti-echo)
9 credibility 信用度 (center: source x freshness x outcome)
10 uncertainty 不確実性 (intervals, unmeasured named)
11 impact 影響 (what changes, for whom; prices attention)
12 cost コスト (measured cost-per-outcome, owner time)
13 risk リスク (reversibility tier, hard stops, tighten-only)
14 body_state 身体状態 (pseudo-body proxies, felt=False)
15 emotion_state 感情状態 (observable appraisal, correctable)
16 unconscious_surfacing 無意識の浮上 (latent, hypothesis-only)
17 memory_decay 記憶の減衰 (forgetting = decay, restorable)
18 prediction 予測 (logged before outcome, calibration)
19 learning 学習 (weight/model change from outcomes, holdout)
20 proof 証明 (weakest link caps every claim)

Each axis in modules/dimension_frame.py DIMENSIONS names its
question, register fields, update rule, and failure mode.
DimensionState: value in [0,1] or None (unmeasured, never 0),
credibility per reading, evidence required for any value.
coordinate() reports measured x/20, unmeasured list, weakest
measured axis, proof_cap. No composite score. claim_allowed():
claim strength may not exceed proof_cap; unmeasured proof caps
capability claims at 0.

## Composition, not more dimensions
Vertical 14 x horizontal 10 with transition gates (docs/37) is how
axes 1-2 traverse. Pseudo body/emotion/unconscious (docs/36) feed
axes 14-16 as proxies, never felt/conscious. Owner link is
cross-cutting, not a 21st axis: it binds value, other_perspective,
self_correction, and hard stops, with correction supremacy and
sensitive-trait refusal; it does not move independently of those.
Credibility is the center every reading carries; retrieval,
judgment, and cost derive from it. activate() prices which axes
run (core always; federation/possibility on low credibility/high
uncertainty; body/emotion on high risk; unconscious/memory on
stuck/unanimous) and names dormant axes with reason: activating
an axis that cannot change judgment wastes owner time.

## Premise fates
- "These 20 are strictly independent": fallen. Declared couplings
  (credibility~uncertainty 0.7, credibility~proof 0.6,
  body~emotion 0.5, prediction~proof 0.5, ...) are audited in
  independence_audit(). Operational independence survived: each
  axis is separately settable, measurable, and gated.
- "More dimensions = deeper thinking": fallen (same as docs/37).
  Depth is gates + evidence per axis; dormant-axis discipline is
  part of the frame, not a failure of it.
- "Owner link is a dimension": fallen as an axis, survived as
  cross-cutting binding; adding it as 21 would double-count value.
- "A composite dimension score is useful": fallen; it inflates
  past the weakest link. Components + proof cap only.
- "20 is the right count": undecided. Axes must earn dimension
  status by changing judgments in field traces; merge/split by
  evidence (e.g. impact/cost/risk may collapse to pricing).

## Degree and proof limits
Mechanism implemented and unit-tested (20 named axes, facet
refusal, evidence requirement, unmeasured != 0, proof cap, no
composite, coupling audit, dynamic activation, 14x10 composition,
pseudo-organ seeding). Current field state: proof axis is the
weakest measured link (proof 32/100 in docs/33 terms), so claim
strength is capped there regardless of vessel size. Field proof
pending: trace real deep answers with dimension coordinates,
measure which axes actually change judgments, blind-rate frame
vs 14x10-only vs no frame. Estimate: first field result in days.
