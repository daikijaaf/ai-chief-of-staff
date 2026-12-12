# Cost optimization

How the OS spends less per accepted outcome without quietly spending
quality. Code: `modules/cost.py` (stdlib only, deterministic, time
injected). Tests: `modules/tests/test_cost.py` (40 tests).

This is the policy layer. It decides; it does not call providers,
count real tokens, or know real prices. Prices in the module are
illustrative placeholders the operator replaces; token counts are
caller estimates. A mechanism below only saves money when the
runtime actually consults it before spending and reports actuals
after, which is integration work, not something this module can
enforce on its own.

The order of operations is the design. For every call:
cache first (free), then throttle gate (may defer or cap the tier),
then budget hard cap (may deny), then the cheapest tier that
plausibly works, escalating only on evidence. `CostController`
composes exactly that sequence.

## Model tiering: small first, escalate on evidence

Tiers run `local < small < medium < large < frontier`.
`complexity_score` maps observable features (input size, reasoning
steps, tool count, ambiguity, novelty, constraint count) to 0..1,
and `initial_tier` picks the smallest tier for that complexity,
never below a stakes floor: low-stakes work may start local,
irreversible decisions start at large no matter how simple they
look. Cheap is not a reason to under-power a decision that cannot
be undone.

After each attempt, `escalation` accepts, escalates one tier, or
stops. Escalation triggers are explicit: confidence below the floor
(default 0.75), verification failure, or disagreement between
independent attempts. High stakes plus very low confidence jumps
two tiers, because re-trying near-identical capability wastes a
paid attempt. The attempt cap and the top tier both stop with a
named reason, never a silent retry loop.

Small-first is not automatically cheaper: if the small tier rarely
succeeds, the ladder pays twice. `expected_ladder_cost` makes the
condition a number from per-tier success probabilities, so routing
policy can be set from logged outcomes instead of slogans. Log
escalations per task type and recalibrate; the complexity weights
are a prior, not a fitted model.

## Caching and dedupe

`ContentCache` is exact-match on a normalised SHA-256 of all key
parts, with TTL expiry, an LRU bound, tag invalidation, and
hit/miss/token-saved stats. Key parts must include everything that
changes the answer: prompt, model, system-prompt version, data
snapshot id. A key that omits one serves stale answers confidently,
which is worse than a miss.

Normalisation collapses whitespace and, by default, case. That
merges prompts differing only in case, which is wrong for code and
names; `lowercase=False` exists for those callers.

Deliberately not semantic: paraphrases miss. A near-match cache
needs embeddings and a similarity threshold whose false-hit cost (a
wrong answer served as fresh) usually exceeds the miss cost. If a
semantic layer is added later, it belongs behind a verification
step, not in front of one.

`dedupe_requests` collapses duplicate requests inside one wave
before any of them is paid for, returning the index mapping so one
result fans back out to every waiter. This is the cheapest saving
in the module: identical concurrent asks from parallel agents are
common and pure waste.

## Batching

`plan_batches` groups items only within the same group (same model
and prompt template), bounded by item count and input tokens,
ordered by priority then deadline. The saving model is the shared
prefix: system prompt and template are paid per item unbatched and
once per batch batched, whether the provider mechanism is a batch
API or prompt caching. The plan reports batched vs unbatched
estimated cost so the saving is visible before committing.

An item larger than the token cap runs alone, flagged `oversized`,
never dropped or silently split. `should_flush` bounds the latency
trade: flush when full, when the oldest item has waited too long,
or when a deadline approaches. Batching without a wait cap is just
delay with a cost justification.

## Adaptive cadence

Watchers (inbox, dashboards, feeds, repos) poll on an interval that
adapts to observed change volume. `CadenceController` keeps an EMA
of change volume; quiet sources stretch toward the maximum interval
(a day by default), hot sources compress toward the minimum (five
minutes), on a log scale so mid-heat lands near the geometric mean.
The EMA is seeded at the heat reproducing the base interval, so the
first observation moves the schedule part-way instead of slamming
it to an extreme, and one burst or one quiet poll does not
whipsaw the schedule.

The saving is real only if polling itself costs model calls. A
watcher that can check a cheap signal first (ETag, hash, unread
count) should do that and invoke the model only on change; cadence
adaptation then governs the cheap check, and change volume governs
the expensive one.

## Token budgets per role and layer, hard caps

`BudgetBook` enforces caps at three levels: (role, layer), layer,
and global. A spend must fit every level that has a cap, so a judge
inside its own budget still stops when its layer is exhausted.
Caps cover tokens, cost, or both.

`authorize` checks an estimate before the call and denies rather
than warns; that is what "hard" means. Reservations hold headroom
for in-flight calls so parallel workers cannot each pass against
the same remaining budget, and `record` books the actual and
releases the reservation. An actual that lands above a cap is
recorded and flagged as a breach with the scopes named. The book
cannot unspend money; it can refuse to hide that it happened.
`reset_period` zeroes spend for a new period while caps and
in-flight reservations persist.

Estimate quality bounds everything here. Authorizing on a 500-token
estimate for a call that returns 8,000 tokens makes the cap
advisory. Reserve at a pessimistic estimate (for example the
requested max output) when the cap must truly bind.

## Local and free judge routing

`route_judge` prefers local, then free, then paid, but hard filters
run before preference: availability, remaining quota, data
sensitivity against locality, family independence from the executor,
quality floor, and latency cap. Private and internal data never go
to a free tier by default, because free tiers commonly log or train
on inputs (see `docs/14-free-provider-stack.md` for the measured
provider picture); they stay local or on a paid contract. A judge
from the executor's own model family is rejected outright: a model
grading its family's output is not an independent check.

Within a locality, higher caller-scored quality wins, then lower
latency. The result names the pick, the fallback order, and every
rejection reason, so "why did the paid judge run?" is answerable
from the log. When nothing qualifies the result is `judge: None`.
The caller then queues, relaxes a floor explicitly, or skips
judging. The router never relaxes a filter silently; a skipped
judge that looks like a passed judge is how quality gates rot.

## Compression and summarisation tiers

Tiers retain a target fraction of the original: verbatim 100%,
light 70%, medium 40%, aggressive 15%, pointer 2% (title plus where
the full text lives). `compression_plan` picks the least lossy tier
that fits a token budget and names the overage when even a pointer
does not fit, instead of truncating silently. `summarisation_tier`
decays items by age, importance, and access count: recent,
important, or frequently read material stays detailed in context;
old, unimportant, unread material becomes a pointer. This tiers
active context, not retention; the full text stays in storage.

`compress_text` is extractive: it keeps whole sentences scored by
word distinctiveness (IDF-style, so boilerplate repeated in every
sentence scores near zero), favouring the opening, sentences with
numbers, and decision/risk markers, in original order. Every kept
word is the author's, but a dropped sentence can carry the caveat
that mattered. Do not use it on text whose omissions would mislead
(contracts, medical, safety) without human review. Abstractive
summarisation by a small model is the natural next tier and costs
a call; it pays when the compressed text is re-read many times,
not once.

`estimate_tokens` is a chars-per-token heuristic (denser for CJK).
It is for budgeting, never billing; real tokenizers differ by model
and content.

## Cost per outcome

Cost per call rewards volume. `OutcomeLedger` joins spend to
outcomes and reports cost per success, wasted cost on failures,
success rate, and cost per unit of caller-defined value, broken
down by role, tier, and outcome type. A tier that is cheap per
call and expensive per accepted outcome shows up immediately, which
is the signal that feeds back into tiering thresholds and judge
quality floors. The value unit is only meaningful if recorded
consistently; the ledger cannot fix inconsistent bookkeeping.

## Auto-throttle on budget burn

`burn_assessment` compares spend pace with time pace. Burn ratio is
fraction of budget spent over fraction of period elapsed: 1.0 is on
pace, 2.0 spends twice as fast as the period allows. Levels:

| Level | Trigger | Max tier | Cadence | Batch only | Min priority |
|---|---|---|---|---|---|
| normal | burn < 1.25 | frontier | x1 | no | 0 |
| watch | burn >= 1.25 | large | x1.5 | no | 0 |
| throttle | burn >= 2 or 75% spent | medium | x3 | yes | 1 |
| severe | burn >= 3 or 90% spent | small | x8 | yes | 2 |
| halt | 100% spent | local | paused | yes | 3 |

Priority 3 is reserved for work that must run even at halt (safety,
owner-direct); everything else defers. `throttle_gate` applies a
level to one unit of work: defer below the priority floor, cap the
tier, flag batch-only. The assessment also projects the exhaustion
time at the current pace, so "we run out on Thursday" arrives
before Thursday.

`BurnThrottle` adds hysteresis: escalation is immediate,
de-escalation needs the burn ratio below the entry threshold minus
a margin plus a cooldown, and levels entered on absolute fraction
spent only release at period reset. Flapping between tiers
mid-task costs more in retries than it saves. Throttling degrades
latency and capability, in that order, and says so in the returned
policy; it never silently drops work, it defers with a reason.

## Honest limits

- Complexity, confidence, quality, and importance are caller
  estimates. The module routes on them consistently; it cannot make
  them true. Calibrate against logged outcomes or the thresholds
  are decoration.
- Prices and token estimates are placeholders and heuristics. Wire
  real provider prices and usage reporting before trusting any
  absolute number; ratios and comparisons are usable sooner.
- The cache is exact-match and in-process. Shared or persistent
  caching, semantic matching, and provider prompt-cache management
  are operator infrastructure outside this module.
- Budget caps bind only callers who authorize before spending and
  record actuals after. A code path that calls a provider directly
  bypasses every mechanism here.
- Compression is extractive and lossy in the specific way described
  above. Throttling trades latency and capability for solvency.
  Neither is free; both report what they did.
- Nothing here measures quality. Cost per outcome is only as honest
  as the success flag recorded with each call.
