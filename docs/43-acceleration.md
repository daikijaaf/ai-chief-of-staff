# Acceleration: all speed methods, proof-gated

2026-12-12, v1.49.0 (with v1.48.0 all-data backtest, docs/42).
Freeze rule: acceleration is vessel work, so each method names
the proof hole it closes. Speed claims require measured elapsed,
yield, or accuracy delta; unmeasured speedup is not claimed.

## The twelve methods (modules/acceleration.py)

1. Parallelization: independent branches fan out in waves,
   dependencies respected, merge through evidence gates.
   Closes: serial waiting. Claim only from measured elapsed.
2. Credibility depth allocation: deep (1.8x cost) only where
   credibility <0.5 and uncertainty >0.6; light (0.2x) where
   credibility >0.8, uncertainty <0.25, risk <0.4. Priority =
   impact x (0.5+uncertainty) x (1.2-0.7xcredibility)
   x (0.7+0.6xrisk). Closes: uniform depth waste.
3. Small fast proof loops: proof holes ordered by evidence per
   minute; one loop, one evidence artifact, then re-rank.
   Closes: long loops with no intermediate evidence.
4. Competition: duplicate proposals, evidence picks the winner,
   minority kept alive, ties do not force a winner.
5. Generation/label mass production: budget-capped, synthetic
   isolated from operational labels; volume is not evidence,
   frozen holdout decides. (1.5M lines already; human label
   share still 0, docs/42.)
6. Trained model: promote only on frozen-holdout gain >=0.02
   with n>=200. Synthetic loss drop alone never promotes.
7. Cache/dedupe: identical credibility inputs computed once,
   hash-keyed; hit/miss counted.
8. Adaptive frequency: interval = base/change-rate, clamped
   5-360 min; silence lengthens, change shortens, no empty spin.
9. Fast failure discard: decisive counterproof (>=0.8) kills a
   branch immediately; minority record kept; no unchanged retry.
10. Parallel third-party evaluation: judges scored in parallel,
    valid only with >=2 independent families; spread reported.
11. Immediate correction learning: owner correction updates
    credibility weight at once (correct +0.10, corrected -0.15,
    overturned -0.25); owner correction always wins.
12. Measure unmeasured first: unmeasured degree components are
    measured before optimizing measured ones, by weight.

## Soul / vessel / proof evolution

- Soul 81 unchanged: acceleration serves the same purpose;
  stop rule and evidence gate bind speed itself. Added to the
  living soul: accelerate only through proof gates.
- Vessel 92 unchanged: twelve methods implemented and tested,
  offset by complexity debt; field speedup unmeasured is the cap.
- Proof 31 unchanged: backtest (docs/42) raised evidence
  quality, not the degree; non-circular prediction AUC 0.111,
  corrections training-contaminated, real-chat yield proxy
  0.50% holdout, queue completeness plateaued.
- Set 64, external 71 unchanged.

## Premise fates

- Fallen: faster loops alone raise proof; volume is evidence;
  parallel judges of one family are independent.
- Survived: evidence-per-minute ordering; credibility-priced
  depth; owner correction supremacy; synthetic isolation.
- Undecided: measured speedup factor in field operation;
  optimal adaptive interval; lateral yield under acceleration.

## Next measured acceleration

Record elapsed/yield per loop in field traces; first claim of
speedup requires before/after elapsed on the same task class.
Estimate: days (estimate).
