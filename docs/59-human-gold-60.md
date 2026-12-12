# Human gold 60: first owner-labeled blind set (v1.62.0)

Protocol (pre-registered before answers, docs/55 proxy labels and the
external Duet plan): 60 lines sampled with recorded seed from the 468
proxy-labeled real lines (30 + 30 from the two packs, frame restricted
to proxy labels with an exact 4-choice counterpart:
decision/action/risk/none, 426 of 468), blind sha256 recorded before
labeling, proxy labels sealed. The owner answered all 60 in chat
(4-choice card deck) without seeing proxy labels. Answers are frozen
as human gold, private, sha256 recorded; tuning on this set is
prohibited. Success criterion was 50+ answers in 7 days; met same day
(60/60).

## Results (anonymized aggregates; line text stays private)

- Human gold: 0 -> 60. This closes the "valid human gold = 0" hole
  as a measurement hole, not as a capability claim.
- Proxy-vs-human agreement: 26/60 = 0.433, Wilson 95% CI
  [0.316, 0.559]. By pack: 12/30 and 14/30.
- Pre-registered gate: proxy labels may be used as a development
  reference only if the CI lower bound is >= 0.70. It is 0.316.
  Proxy labels therefore remain unusable for tuning or proof; they
  are a diagnostic only. (The stop rule "CI upper bound < 0.50:
  never use even for tuning" did not trigger; upper bound 0.559.)
- Distributions differ materially: human decision 16 / action 13 /
  risk 19 / none 12; proxy decision 27 / action 10 / risk 8 /
  none 15. Proxy over-labels decision, under-labels risk
  (proxy risk 8, of which 6 agreed; human risk 19).
- Rule extractor vs human gold: exact 12/60 (all 12 are human
  "none"); non-none predictions 0/60; kind recall 0/48 human
  non-none lines, Wilson 95% CI [0.000, 0.074]; detection recall
  0/48; false positives on human none 0/12. Real-line extraction
  recall is now measured, and it is zero. Abstention is total, not
  partial.

## Premise fates

- Fallen: proxy labels approximate owner judgment well enough to
  tune against (0.433 agreement, CI excludes 0.70).
- Fallen: rule extractor covers real lines at a usable rate
  (recall 0/48 on human gold).
- Survived: blind protocol with sealed proxy labels and frozen
  answers produces a usable human-gold set in one short session
  (60/60 same day, vs 0/468 returned for the long packs).
- Undecided: whether a different-family LLM extractor beats 0/48
  on this frozen set (untested; any test must not tune on it), and
  whether owner labels are stable on re-test (no repeat labeling).

## Proof reassessment

Proof degree held at 31. Composition changed, degree did not:
evidence quality rose (human gold exists, real-line recall measured,
proxy error measured) while capability claims fell (proxy invalid
for tuning, extractor recall zero on real lines). Raising the degree
for a negative result would be inflation; lowering it would punish
measurement. Remaining weakest rings: prediction calibration
(0/100 resolvable), safety blind 47/80, extractor recall 0/48,
single-owner single-session gold (n=60, no inter-rater check).
