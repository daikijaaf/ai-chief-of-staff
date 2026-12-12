# Dynamic chain verified by itself (2026-12-12)

The mechanism (inventory, premise attack, evidence, counterargument,
third-party evaluation, backtest, minimization, decision, reflection)
applied to `modules/chain.py`. Elapsed about 4 minutes; probe runtime
0.4s. Results: `starter/eval/chain-self-verification-results.json`,
reproducible via `starter/eval/chain_self_verification.py`.

## Quantitative mechanism

- Priority = impact x (0.5 + uncertainty) x (1.2 - 0.7 x credibility)
  x (0.7 + 0.6 x risk) / sqrt(cost_minutes). Inputs validated to [0,1].
- Deepen: credibility < 0.5 and uncertainty > 0.6, cost x1.8.
- Skip light: credibility > 0.8, uncertainty < 0.25, risk < 0.4,
  cost x0.2.
- Owner boundary: spending / external sending / irreversible /
  people-contract never auto-run, and dependents are now blocked
  transitively (`blocked_owner`).
- Time budget is a hard cap, including the first step.

## Premise attack: three premises fell, fixed in this release

1. "The default chain reorders dynamically" — FALSE as shipped.
   Dependencies were purely linear, so exactly 1 distinct order
   across 18 input regimes. Fixed: parallel branches (inventory /
   retrospective / learning independent; third-party evaluation and
   minimization parallel). Per-step impact variation now reorders;
   uniform inputs still yield 1 order, correctly: dynamism requires
   per-step measured inputs, not one global credibility.
2. "Owner boundary stops dependent work" — FALSE as shipped.
   A step depending on an owner decision auto-ran. Fixed with
   transitive blocking, tested.
3. "Time budget caps cost" — FALSE as shipped. The first step ran
   regardless (500 min against a 60 min budget); 48/2000 random
   trials violated budget. Fixed: 0/2000 violations after.

Also aligned thresholds to the communicated mechanism (deepen below
0.5, skip above 0.8; code previously used 0.35 / 0.85).

## Evidence after fixes (synthetic, seed 1)

- 2000 random 13-step trials: budget violations 0, owner auto-run 0,
  mean spent 101.0 min.
- Regimes on default chain: low credibility (0.2/0.9/0.9) all 13
  deepen, 234 min; mid 13 run, 130 min; high credibility
  (0.95/0.1/0.1) all 13 skip-light, 26 min. Cost ratio 9:1 between
  low- and high-credibility regimes.
- Tests: chain suite 19 (12 new regression/adversarial tests).

## Backtest (owner definition: all Muse logs/data, aggregates only)

Real aggregates from `docs/BACKTEST-ALL-LOGS.md`: register 83 items,
82 open (0.988); predictions 80, strict resolved 2; corrections 12/12
applied; extraction real-chat unmeasured; Japanese weakest (0.494).
Implication for the chain: input credibility for real work is mostly
low/unmeasured, so the honest regime is deepen (234 min), not
skip-light. Any schedule claiming the 26-minute regime on real data
today would be fabricating credibility.

## Counterargument and minority

- Priority weights (0.5, 1.2, 0.7, 0.6, sqrt cost) are hand-set, not
  learned; no outcome data yet shows this ordering beats fixed order.
- Deepen/skip thresholds are cliffs: credibility 0.49 vs 0.50 flips
  cost 1.8x. A smooth cost curve would be more defensible.
- Cost estimates are caller-declared minutes, never measured against
  actuals; estimated_total_minutes is arithmetic, not calibration.

## Minimization and decision

Kept one scheduler, no new module. Decision: ship fixes, keep
thresholds explicit, and treat per-step credibility measurement and
cost-actuals logging as the next proof items. Premise fates:
dynamic reorder — survived after fix, conditional on per-step inputs;
owner boundary — survived after fix; budget cap — survived after
fix; hand-set priority weights — undecided; threshold cliffs —
undecided.

## Third-party evaluation attempt

Free-router different-family judges, synthetic prompt only, no keys,
signup, or spend: 0/3 succeeded in 20.52s (malformed response,
timeout, empty content; one bounded retry rate-limited). No
third-party score obtained; not claimed. Independent adversarial
review instead found 2 high and 4 medium defects, all fixed and
tested in this release: deferred dependencies unblocking dependents,
owner-boundary bypass by kind casing, duplicate names collapsing,
cycle/missing dependency without reasons, deepen with no base-cost
fallback, default chain (130 min) exceeding default budget (now
180 min), plus infinite-cost and negative-budget validation.
