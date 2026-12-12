# Proof micro cycles: split the 15-minute sprint

2026-12-12, v1.54.0. Owner instruction: one evolution cycle
is too long; make smaller proof loops. The 15-minute sprint
(docs/47) is split into micro cycles (modules/proof_micro.py):
one named proof hole per cycle, hard budget tiers 1/5/10/15/30/60s
(default)/180s, chosen by choose_tier() from measured p95
job latency + 20% headroom, stages freeze (hash) -> measure (parallel,
inflight<=50) -> gate -> record, stage shares 10/55/20/15%.
That is 900 down to 5 gated cycles per old 15-minute sprint.
Human-labeled / resolved-outcome holes return tier None:
no budget compresses external wait, so the hole is parked
and the loop runs the next hole instead of blocking.

## Gates (never cut to fit the budget)

- Proxy guard inherited: proxy/third-party/synthetic evidence
  never raises human_gold, real_chat, or calibration.
- Evidence delta must be > 0 and errors empty, else no claim.
- Overrun past the hard budget = recorded failure, claim=False.
  Gate-skipping speed is invalid, not fastest (docs/44).
- Two consecutive cycles with zero evidence delta stop the
  loop (empty-spin guard).
- Degree moves only via proof_sprint recompute on a
  gate-passing score; weakest-link cap unchanged.

## Measured cycle time

Benchmark (simulated I/O, 50 jobs x 20ms, parallel50):
one micro cycle 0.032s end-to-end (freeze 0.0004s, measure
0.032s, gate 0.0001s, record ~0s), serial estimate 1.0s,
31.1x on this simulated workload. Five back-to-back cycles:
mean 0.030s, fastest gate-passing 0.029s, evidence delta 250.
Honest limit: mechanism overhead is ~1ms; a real cycle is
bounded by its slowest job (judge latency, label return,
resolved outcomes), which no budget tier can compress. The
tiers bound and expose that wait instead of hiding it inside
a 15-minute block: a hole that cannot produce evidence in
its tier is parked with a recorded failure, and the loop moves
to the next hole.

## Degrees

Proof stays 31, soul 81, vessel 92, set 64, external 71.
What shrank is cycle granularity: proof work now runs as
1-180s gated micro cycles, pipelined back-to-back, instead
of one 15-minute block. No component gained human-labeled
or resolved-outcome evidence in this change; degree is not
inflated. Spend $0.

## Premise fates

- Fallen: a proof cycle must be one long block; smaller
  cycles need weaker gates (same gates, hard budget).
- Survived: proxy guard, weakest-link cap, empty-spin stop,
  fastest = smallest measured gate-passing cycle.
- Undecided: optimal tier per hole type (needs field cycle
  traces), real judge/label latency distribution.

Floor measured: cycle = slowest job + ~3-11ms mechanism
overhead (50-job pool spawn paid once per loop; first cycle
0.050s, steady ~0.023s at 20ms jobs). Shortest useful cycle
is therefore job-bound: ~1s tier for local compute gates,
5s for judge/API jobs. Shorter budgets than job latency only
manufacture recorded failures.

Estimate: first degree-moving result still days (estimate),
gated by human label return, now visible per micro cycle
instead of per sprint.
