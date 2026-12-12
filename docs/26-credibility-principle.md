# The credibility principle: one score, continuously computed

Module: `modules/credibility.py` (stdlib only, runnable demo via
`python3 modules/credibility.py`). Tests:
`modules/tests/test_credibility.py` (22 tests).

## Principle

Every datum, object, memory, thought, label, prediction and vector in
the system carries **one credibility in [0, 1]**, recomputed on every
read from five inputs, and nothing stores a rival weight:

1. **Source trust** — a Beta posterior per origin. Priors by kind
   (owner/human 0.9, supervisor/official 0.8, tool/labeler 0.7,
   auto/model 0.6, web 0.5, unknown 0.5-weak, synthetic 0.25); recorded
   outcomes and corrections move it. No source starts at 1.0 and none
   is immune: ten recorded overturns take even the owner prior below
   0.5.
2. **Freshness decay** — `0.5 ** (age / half-life)` from creation or
   last validation, half-life by kind (signal 1d, working 2d,
   prediction/data 30d, episodic 90d, vector 180d, document/thought/
   label 365d, semantic 5y, institutional/pinned: no decay).
3. **Corroboration independence** — one vote per `independence_key`.
   The origin cannot corroborate itself; two outlets repeating one
   wire story, or two accounts of one person, count once (strongest
   voice wins). Further independent voices count with diminishing
   returns (discount 0.75^k). Refutations subtract the same way.
4. **Outcome accuracy** — Beta posterior over the item's recorded
   outcomes (partial scores allowed), weighted by evidence count so
   one lucky outcome barely moves anything. Outcomes also update the
   origin source, so a source that keeps being wrong decays everywhere
   its items sit.
5. **Correction history** — severity-weighted penalty, itself decaying
   (180d half-life); a correction followed by revalidation counts at
   0.35x, because corrected-then-checked is evidence of care, not only
   of error.

Belief is a log-odds sum of the five terms (asserted confidence enters
as a deliberately weak sixth term); freshness decays belief toward a
0.02 floor. Caps apply last: superseded items score at 0.2x, synthetic
items at most 0.49 (they can never cross a decision gate), and a
derived object (embedding, summary, consolidation) can be no more
credible than the geometric mean of its parents times derivation
fidelity — the weakest parent drags hardest.

The score is a pure function of (item, sources, now). It is never
stored as truth; stored weights in older structures are demoted to
asserted-confidence inputs. Credibility therefore moves continuously
with time and evidence, with no background job rewriting weights.

## Forgetting is decay, not deletion

Bands: `active` (>= 0.45), `dormant` (>= 0.15), `archival` (>= 0.05),
`pointer` (< 0.05). Every band retains the item; `sweep()` classifies
and deletes nothing; `pointer()` returns the retained stub (id,
provenance, score, supersession) for audit or revival. Revalidation or
new independent corroboration revives a pointer in place — the same
item, with its history intact, instead of a re-created copy that has
forgotten it was ever wrong. Legal or privacy erasure remains a
separate, explicit act outside this engine; decay is not a compliance
mechanism.

Importance (value if true) and access count (popularity) are kept out
of credibility on purpose: they belong to retention policy, and
multiplying them into a truth score is how a frequently-read stale
item outranks a fresh correct one.

## Adapters: everything else derives from the one score

| Quantity | Adapter | Derivation |
| --- | --- | --- |
| Retrieval ranking | `retrieval_rank()` | `relevance^a * credibility^b`, deterministic tie-break; decayed items still rankable unless caller sets a floor |
| Label state | `label_state()`, `label_state_from_rows()` | one independence group one vote; discounted noisy-or per label; settled/contested/provisional/unresolved with margin |
| Thought weight | `thought_weight()` | weight **is** credibility; stored ledger weight ignored |
| Prediction confidence | `prediction_confidence()` | stated probability shrunk toward base rate by credibility; interval widens as credibility falls |
| Decision gate | `decision_threshold()`, `decision_gate()` | required credibility by stakes + reversibility; tighten-only — 1.0 never overrides a dangerous hard stop or expands authority |
| Cost tier | `cost_tier_selection()` | tier and escalation confidence floor from input credibility (geometric mean over inputs), stakes floor still binds |
| Memory retention | `memory_view()` | credibility replaces confidence in decay; importance/access stay in retention only |
| Psych signal state | `psych_view()` | signal half-life + shared bands replace the ad-hoc 24h decay |

## Unification map: duplicate mechanisms simplified

The engine does not delete the older mechanisms (this change is
additive); it gives each a single successor and a migration path —
adapters read the existing structures duck-typed, so callers switch
one quantity at a time. `UNIFICATION_MAP` in the module carries the
same table in code.

| Duplicate mechanism | Replaced by | Kept |
| --- | --- | --- |
| thought_ledger trust map {human 1.0, supervisor 0.8, auto 0.6}; weight = confidence x trust | Source Beta priors (0.9/0.8/0.6) moved by outcomes; `thought_weight()` = credibility | human priority as prior; synthetic isolation |
| thought_ledger outcome steps +0.10 / -0.15 / -0.25 | outcome-accuracy Beta term + source update; partial scores | weights move only on recorded outcomes |
| thought_ledger label RANK + 10x human weight + one-source UNIQUE | `label_state()` independence-group vote, noisy-or | same source counts once, now across accounts too |
| long_horizon `decay_score` = importance x confidence x half-life x access; sweep archive/forget | freshness term + forgetting bands, no delete; `memory_view()` | per-tier half-lives; pinned exemption; classify-never-delete |
| psych confidence x 0.5^(age/24h), stale < 0.2 | `psych_view()` signal half-life + shared bands | owner correction as high-trust source |
| cost fixed confidence floor 0.75; tier from complexity + stakes | `cost_tier_selection()` floor and tier from input credibility | stakes floor; small-first ladder |
| decision_safety confidence recorded, never authority | `decision_gate()` credibility threshold, tighten-only | hard stops and authority envelope untouched |
| human_gold kappa / precision-recall per labeler | feeds `Source.record_outcome` for labeler/predictor sources | blind labeling; gold stays the measurement |
| relevance-only vector retrieval; consolidation confidence = min(parents) | `retrieval_rank()`; `derived_credibility()` geometric-mean cap | provenance lists; supersede-not-delete |
| cost cache TTL as the only freshness notion | cached answer is an Item; reuse gated on its decaying score | exact-match cache mechanics |

One deliberate duplication remains: `COST_TIERS` and the stakes floor
mirror `cost.py` so the module stays copy-one-file standalone. If
cost.py changes its ladder, change both; the mirror is named in code.

## Premise attack (summary)

- Premise: one score can serve retrieval, gating and tiering.
  Attack: these want different trade-offs (retrieval tolerates stale
  hits, gating must not). Fate: survived with adapters — the score is
  shared, each adapter's threshold/exponent is its own policy.
- Premise: independence can be declared by key. Counterexample: two
  "independent" blogs both rewriting one press release with different
  keys. Fate: undecided in general; the engine enforces declared
  independence exactly and cannot detect undeclared copying. Key
  assignment is a provenance discipline, not a computation.
- Premise: decay toward a floor is forgetting. Attack: a decayed
  pointer still leaks existence and provenance. Fate: survived for
  operational forgetting; explicitly not erasure (see above).
- Premise: owner prior 0.9 with outcome feedback. Attack: owner
  corrections of taste are not factual overturns and would erode
  trust. Fate: survived as policy knob; callers record only factual
  outcomes against the owner source, or use a separate source id for
  preference signals.
- Premise: asserted confidence deserves any weight. Attack:
  self-reported confidence is poorly calibrated. Fate: survived at
  0.35 log-odds weight — enough to break ties, never to establish.

## Honest limits

Credibility is bookkeeping over declared provenance and recorded
outcomes, not a measure of truth. Priors, half-lives, discounts and
band cutoffs are policy knobs, not fitted values; calibrate against
logged outcomes (human gold, prediction resolution, escalation
results) before trusting any cutoff. A high score means "well-sourced,
fresh, corroborated, and right so far" — it cannot detect a
well-sourced, fresh, corroborated falsehood.
