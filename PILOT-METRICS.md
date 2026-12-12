# Pilot metrics (anonymized aggregates)

First live pilot, in the owner's real operation. Aggregates only:
no names, no message content, no company data.

- Period: started 2026-12-11 evening; first report after ~3 hours.
  Small N, day-one numbers. Nothing here is a rate yet.
- Register items: 83
- Decision queue: 45
- Proxy decisions recorded: 3
- Owner overturns: 0 known (in ~3 hours; absence of evidence)
- Supervisor corrections applied: 5
- Overdue items made visible by backfill: 6
- Extraction precision/recall on real chat: NOT measured.
  (Generated natural-phrasing sets: precision 1.000, recall 0.682
  held-out (209 lines after dedup audit); see docs/13. LLM blind labeling agreed 210/210 with
  generator labels before dedup, same-model caveat.)

What this proves: the loop runs in a real operation and corrections
land in code the same day. What it does not prove: decision quality,
time returned, scale, or that the supervisor framing helps.

## Backtest on the day-one snapshot (2026-12-12)

Method: copied the private register, ran `auto-label` then `predict`
at a fixed timestamp (2026-12-12 02:23 JST) against the snapshot.
Aggregates only. Ground truth available in the register is the
overdue flag (open item with due date before 2026-12-12).

- Items: 82 total, 81 open, 44 in the decision queue.
- Due dates filled: 14 of 81 open items. Ground truth is therefore
  incomplete: items without a due date cannot be labeled overdue.
- Known overdue (ground truth): 6.
- Predicted high-risk (risk score >= 0.5): 7 items, of which 6 were
  the known overdue items. Precision 6/7 = 0.857, recall 6/6 = 1.000
  against the known-overdue set.
- Ranking: top 5 predictions contained 5 of 6 known overdue; top 10
  contained all 6. Decision-queue ranking by predicted risk put the
  same 5 in its top 5 and all 6 in its top 10.
- Auto-labels added in the backtest copy: 55 assertions
  (44 decision-pending, 11 overdue-risk).
- Premise rejections in the pilot register: 0 recorded (premises
  table empty in the pilot DB; the gate is tested in the starter
  test suite, not yet exercised by pilot data).
- Proxy decisions recorded: 3 (2 decision items in the register,
  1 decision-outcome audit entry); owner overturns: 0 known.
- Supervisor corrections: 5 logged, 5 marked applied.

Limits, stated plainly:

- **Leakage.** The predictor uses "overdue" as an input feature, so
  precision/recall against the overdue flag is largely circular. It
  verifies the plumbing and ranking, not predictive power. A real
  test predicts future overdue from data available before the due
  date; that requires weeks of snapshots, which do not exist yet.
- **Small N, same day.** 6 positive cases from a pilot ~3 hours old.
  These are counts, not rates with meaning.
- **Incomplete ground truth.** 67 of 81 open items have no due date,
  so false negatives outside the known set are unmeasurable.
- The value of this backtest is that data now accumulates in a form
  (events, weighted labels, outcomes) where a non-circular backtest
  becomes possible as snapshots accrue.

## Backtest over two months (2026-10-12 to 2026-12-12)

Method: reconstructed an anonymized timeline from dated records in
the owner's memory/scene files and goal files (202 dated mentions;
mentions, not items: one item can be mentioned many times), plus the
pilot register snapshot copied into synthetic items carrying only
kind/status/due/needs-confirmation/owner-presence. Ran auto-label
(55 assertions: 44 decision-pending, 11 overdue-risk) then predict.
Aggregates only; no names or content.

Timeline (dated mentions by week from 2026-10-12): week 3: 16,
week 4: 77, week 5: 35, week 6: 8, week 7: 50, week 8: 15
(201 in the listed weeks, 202 total; weeks 0-2 nearly empty in the sources, a coverage gap,
not evidence of inactivity).

Register at snapshot: 82 items (44 questions, 28 actions, 6 gaps,
2 risks, 2 decisions), 81 open, 1 done, 45 needing confirmation.
Due dates filled 14/82 (17%); source timestamps 16/82 (20%).
Missing-data rate is the dominant limit: most items cannot be
labeled overdue or aged at all.

Prediction vs known overdue (6 positives):
- Score >= 0.5: 6 items, all 6 known overdue. Precision 1.000,
  recall 1.000 against the known set.
- Score >= 0.7 (the old escalation threshold): 0 items. The
  threshold was unreachable on real data, so hourly triage would
  never have escalated anything.
- Ranking: top 5 contained 5/6 overdue; top 10 all 6.
- Non-circular check (overdue feature and overdue-risk label
  contribution removed): top 20 contained 0/6 overdue. Without
  leakage the heuristic does not rank overdue items highly, partly
  because items with a filled due date lose the missing-due weight
  that unknown items gain.

Learned change: HIGH_RISK_THRESHOLD 0.7 -> 0.5, the one change the
data justifies. Other weights kept: 6 positives, 83% missing due
dates, and circular features cannot support finer tuning; tuning
to this set would be overfitting to leakage.

Limits: mentions are not items; ground truth covers 17% of items;
precision/recall are circular (overdue is an input feature) and
verify plumbing/ranking only. Real predictive validation needs
snapshots taken before due dates, accumulating from now.

## Anonymized aggregate sync (2026-12-12 08:33 JST)

Aggregates synced from the private pilot register. Counts and rates
only: no names, titles, content, or identifiers. This section is
refreshed as the pilot accumulates; raw data never leaves the
owner's machine.

Items: 82 total, 81 open, 1 done.
- By kind (open): question 43, action 28, gap 6, decision 2, risk 2.
  Done: question 1.
- Needs confirmation: 45 of 82.
- Known overdue (open, due before today): 6.

Missing-field rates (of 82):
- due date missing: 68 (82.9%)
- source timestamp missing: 65 (79.3%)
- definition of done missing: 78 (95.1%)
- blocker missing: 1 (1.2%)
- owner missing: 0 (0.0%)

Labels (weighted assertions): 60 total, all source=auto, 0
invalidations.
- decision-pending: 44 assertions, mean weight 0.800
- overdue-risk: 9 assertions, mean weight 0.867
- predicted-high-risk: 7 assertions, mean weight 0.625

Events: 95 total (label-add 60, job 26, inbox 7, update 1,
weights-update 1).
Audit entries: 279 (add 82, update 78, label-add 60, job 37,
inbox 10, supervisor-fix 4, unmeasured-source 2,
supervisor-review 2, correction 2, vision 1,
decision-outcome 1). Job runs recorded: 37. Conflicts: 0.
Premises recorded: 0. Predictions logged before outcomes: 60.

Decision proxy: 2 decision items in the register plus 1
decision-outcome audit entry (3 proxy decisions recorded in total);
owner overturns: 0 known.
Supervisor corrections: 10 logged, 10 applied.

Prediction weights: a weight table now exists in the pilot register
with one recorded update (pre-gate, from 7 outcomes); every weight
moved less than 0.001 from its initial heuristic value (overdue
0.40, stale 0.25, due_soon 0.20, blocked 0.20, label contributions
0.15 each, missing_due 0.10, needs_confirmation 0.10,
missing_owner 0.10, no_events 0.05). Automatic updates are now
gated on 30+ outcomes with both delayed and on-time results, and
the pre-gate movement is quarantined for re-learning from initial
values at that point. The one change learned from data so far
remains the escalation threshold: 0.7 -> 0.5 (see two-month
backtest above).

Limits unchanged: day-one pilot, small N, ground truth covers
17.1% of items (due date present), extraction precision/recall on
real chat NOT measured.

## External-style capability benchmark (2026-12-12)

Original synthetic tasks only (`starter/eval/external_benchmark.py`);
no IQ/EQ test items reproduced. Scores are proxy percentages, NOT
IQ or EQ: no normed population, no standardization, and the system
under test is software components, not a person. API spend: $0
(all deterministic, local).

- Reasoning (premise deduction, 10 cases): 100%
- Context/premise reading (3 cases): 100%
- Extraction (500 held-out lines): rule-only precision 0.995,
  recall 0.458, F1 62.7%; hybrid (default when an LLM is
  configured, rules first + LLM on 374 ambiguous lines, chunked
  25) precision 0.831, recall 0.957, F1 88.9%. API about $0.07
  estimated for the hybrid measurement
  (`starter/eval/hybrid-extraction-results.json`).
- Prediction (60 synthetic items scored before due dates):
  ranking AUC 1.000. Caveat: outcomes were generated from the
  same risk factors the predictor uses, so this verifies ranking
  plumbing, not foresight.
- Social routing (4 synthetic scenarios): 100% (was 75%; the
  irreversible decision item itself now enters the owner queue,
  regression-tested). Routing discipline, not empathy.
- Mean proxy: 97.8% (was 87.5%)

Limits: tiny case counts except extraction; synthetic labels;
same-model caveat on extraction data; prediction design circular.
Real capability evidence still requires real-chat labels and
weeks of pilot outcomes.

## Strengthening pass (2026-12-12, v1.17.0, $0 API)

Label distribution was the visible weakness: execution,
verification, and premise-check labels were all 0 of 65. Derived
from register evidence (open owned work; items named by
corrections/supervisor audit), idempotently: execution 34,
verification 25, premise-check 19 added; totals decision-pending
45, execution 34, verification 25, premise-check 19, overdue-risk
13, predicted-high-risk 7. Second derivation run added 0.
Premise ledger is still empty in the pilot, so premise-scan
labeling was skipped rather than counting a vacuous check.

Decision queue 45 now ranked with per-item basis (private list;
aggregate here): tiers now 7, soon 2, backlog 36; all 7 overdue
items sit in the top 10; due date unmeasured on 35 of 45, which
is the binding limit on ranking quality.

Correction gold: 11 supervisor-labeled failures, 11 applied.
Missing-fields appears in 10 of 11; repeat rate 10/11. That is
the honest headline: corrections were recorded and applied, yet
the same failure class kept recurring. Rule extractor treats
only 3 of 11 correction texts as actionable; premise gate flags
0 of 11 because the ledger it checks against is empty. Semantic
premise judge interface shipped (tighten-only, different-family
required, fail-closed), tested with a fake judge; no live judge
has run, so semantic premise coverage is still unproven.

## Premise ledger seeded (2026-12-12)

The pilot premises table was empty (0) while the rules existed only
as a private document; the mechanical gate therefore checked
against nothing. Seeded from the owner's standing rules:
15 premises recorded (priority constants; no spending, external
sending, irreversible, or people/contract decisions without the
owner; reversible low-risk proxy permitted; unmeasured is not
healthy; completion claims need evidence timestamps; anonymized
aggregates only to GitHub; session-keeping tabs; no social posting
that notifies others; no fabricated fields; no bulk intake of
unopened lists; one person-specific dietary premise; judgment-deck
presentation). 13 carry keyword tripwires, 2 are permission/format
rules with no tripwire by design.

Verification, counts only: premise-scan over 82 open items flagged
0 (existing items are owner-decision questions, compliant by
construction). On a register copy, a violating decision was
rejected at ingestion (1) and a violating question was flagged by
premise-scan (1); compliant phrasings, including negated forms,
passed. One word-order miss and one negation-heuristic excuse were
found and fixed in the keyword sets during verification. The gate
remains a keyword tripwire, not semantic understanding; paraphrase
still evades it.

## 1,000,000 labeled lines generated locally (2026-12-12)

Template generation, $0 API spend, stored private/local only
(compressed JSONL, 10,116,644 bytes, sha256 in
starter/eval/thought-scale-1m-results.json); only the generator
(starter/eval/thought_scale_1m.py) and aggregates are published.
Exactly 1,000,000 unique lines, duplicate rate 0.000657 rejected
during generation. Six languages near-equal (166,663-166,670 each:
EN/JA/AR/ZH/FR/ES), seven types near-equal (142,857-142,858 each:
action/decision/question/risk/commitment/watch/negative), split
799,996 tuning / 200,004 holdout with disjoint template forms and
topics. Each line carries label, confidence weight (0.80-0.95),
source=template.

Rule extractor on a 5,000-line holdout sample: precision 1.000,
recall 0.746, accuracy 0.782. By language accuracy: EN 1.000,
FR 0.873, AR 0.855, ES 0.855, ZH 0.767, JA 0.353. Weakest type:
question 0.164. Caveat: template-generated holdout is template-easy
even with disjoint forms; this is an upper-bound regression layer,
not field accuracy. Real-chat extraction remains unmeasured, and
volume does not substitute for human-labeled gold data.

## Thought-level accumulation (2026-12-12, v1.18.0, $0 API)

Reasoning now accumulates at one-thought level, not only item/event
level. Backfilled from records that already existed (11 corrections,
2 decision items with why/options/premises/outcome meta, 15 seeded
premises, supervisor review log, premise ledger document); text
copied from source records, nothing invented; second backfill run
added 0. Private register only; aggregates here.

- Thoughts: 0 -> 96. By type: counterargument 36, premise 26,
  evidence 23, uncertainty 6, option 3, decision 2.
- Labels: 364 assertions (type 96, domain 176, risk 92), weighted,
  one source one vote, human > supervisor > auto. Top domains:
  decision-proxy 40, data-quality 33, premise 25, reporting 23,
  prediction 23. Top risks: missing-fields 12, evidence-claim 10,
  weights-learning 5, ungrounded-claim 4.
- Outcomes: corrected 11 (the corrections themselves), correct 0,
  overturned 0. Outcome-adjusted weights: mean 0.7336, min 0.42,
  max 0.95; mean by type premise 0.8817, uncertainty 0.7075,
  counterargument 0.7044, evidence 0.6635, option 0.5533,
  decision 0.49.
- Links: correction-linked 11, decision/item-linked 9.

Honest limits: backfill decomposition is rule-based over existing
prose, so thought boundaries are coarse; option/decision thoughts
are few because only 2 proxy decisions were journaled as items;
weights so far encode source trust and confidence priors plus 11
correction outcomes, not learned quality. New reasoning must be
recorded as thoughts by the harness going forward, or the ledger
only grows by backfill.

## Dialectic conversation (2026-12-12, v1.19.0, $0 API)

Twelve roles (executor, supervisor, premise-judge, extractor,
labeler, predictor, PMO, market-researcher, decision-proxy,
evolution-competition, data-quality, reporter) converse in
structured rounds: claim -> counterargument -> evidence -> premise
check -> uncertainty -> decision. Every turn is a labeled, weighted
thought unit. Anti-echo: premise-judge family must differ from
executor family or the run is refused; dissent quota at least one
third of turns; stops when counterarguments stop changing content,
when no new evidence arrives for 3 rounds, or at budget. Frozen
conclusions state every premise's fate and link the freeze-time
prediction backtest.

Pilot run on 6 open gaps, local deterministic participants:
36 rounds, 216 turns, 222 thoughts added (96 -> 318), 6 frozen
conclusions, all 12 roles spoken, dissent turns 72/216, novel
counterarguments 36, premise fates survived 13 / undecided 2 /
fallen 0 per conclusion, stop reason no-new-evidence-3-rounds in
all 6. Backtest at freeze: 60 predictions logged, 2 scored,
precision 1.0, recall 0.5 (small-N, not foresight proof).

Honest limits: local participants argue from register counts, gaps
and corrections, so the six conversations differ mainly by topic;
they cannot invent evidence, which is why they stop. Endless
conversation between same-family models would be an echo chamber;
the value is forced dissent plus evidence plus stopping, and live
different-family LLM participants are pluggable but unexercised.

## Hourly cycle aggregate (2026-12-12 10:29 JST)

- Items 83 (82 open, 1 done); decision queue 45;
  needs-confirmation 45; corrections 11.
- Ledger: events 539, labels 143, audit 724, job runs 43,
  predictions 80, premises 15, thoughts 318,
  thought labels 1204, thought outcomes 11.
- This cycle: no new register items, auto-labels added 0,
  high-risk escalations 0, top predicted risk 0.7002,
  unmeasured items (missing due/source timestamp) 79.
  Stale/blocked counts of 0 exclude those unmeasured items
  and are not evidence of health.

## Claude competition aggregate (2026-12-12)

- Calibration (separate scorer, pilot copy): 80 predictions
  logged, 2 resolved, 74 excluded hindsight/unknown, Brier
  0.2459, base rate 1.0, calibration error 0.4933, predictor
  trust cap 0.5, status unproven (proven requires >=200 resolved
  and calibration error < 0.1).
- Thought hash chain: 318 thoughts chained, verification ok.
- Human labels now weigh 10x in label state; human gold remains
  the scarcest signal in the system.

## Training pack aggregate (2026-12-12)

- LoRA pack built privately from labeled lines: train 54,110 rows
  (extraction 42,000; thought-type 6,000; premise-judge 6,000;
  human correction 11 examples at 10x = 110 rows), holdout 10,800
  rows hash-frozen, train/holdout text overlap 0. Dataset itself
  not published; synthetic distribution, holdout is an upper bound.

## Hourly cycle aggregate (2026-12-12 11:29 JST)

- Items 83 (82 open, 1 done); decision queue 45;
  needs-confirmation 45; corrections 12.
- Ledger: events 543, labels 141, audit 729, job runs 46,
  predictions 80, premises 15, thoughts 318,
  thought labels 1204, thought outcomes 11.
- This cycle: no new register items, auto-labels added 0,
  high-risk escalations 0, top predicted risk 0.7002,
  high-risk items (>= 0.5) 7,
  unmeasured items (missing due/source timestamp) 79.
  Stale/blocked counts of 0 exclude those unmeasured items
  and are not evidence of health.

## Media ingest aggregate (2026-12-12 11:31 JST)

- First media collection run: 20 items stored privately,
  deduplicated by URL/hash, labeled by kind/topic with weights.
  Item text and URLs are not published; counts only.
- By source: Yahoo! News Japan 14, TikTok 6, X 0
  (X redirected to a login wall; no bypass attempted).
- By kind: watchlist 13, risk 5, none 2.
- Topics span 18 categories (largest: obituary-entertainment 2,
  entertainment-family 2; all others 1).
- Labels are single-pass machine labels, unmeasured against
  human gold; counts are accumulation evidence, not accuracy.

## Human dimensions aggregate (2026-12-12)

- Registry: 10 languages, 6 religions, 173 countries, 25 academic
  disciplines, 18 domains, 13 dimensions, 8 collection source types.
- Labeled dataset generated privately: 292 rows (70 multilingual
  template lines, template accuracy 1.0 ceiling; 173 country rows;
  6 religion rows; 43 discipline/domain eval questions). Dataset not
  published; counts only.
- Non-inference: dimensions apply to individuals only as self-declared.

## Media ingest aggregate (2026-12-12 12:31 JST)

- Second media collection run: 18 items collected, 16 added after
  URL/hash/text deduplication (2 exact-text duplicates skipped);
  36 items stored privately in total. Item text and URLs are not
  published; counts only.
- Added by source: Yahoo! News Japan 6, TikTok 10, X 0
  (X returned HTTP 403 access denied; no bypass attempted).
- Cumulative by source: Yahoo! News Japan 20, TikTok 16, X 0.
- Cumulative by kind: watchlist 21, risk 7, action 5, none 3.
- Topics span 29 categories (largest: obituary-entertainment 3,
  commerce-shopping 3).
- Labels are single-pass machine labels, unmeasured against
  human gold; counts are accumulation evidence, not accuracy.

## Hourly cycle aggregate (2026-12-12 12:29 JST)

- Items 83 (82 open, 1 done); decision queue 45;
  needs-confirmation 45; corrections 13.
- Ledger: events 554, labels 143, audit 741, job runs 50,
  predictions 100, premises 15, thoughts 322,
  thought labels 1219, thought outcomes 11.
- This cycle: source check found no new actionable items
  (1 promotional message filtered, 0 registered),
  auto-labels added 2 by hourly triage and 0 by the
  standalone auto-label pass, high-risk escalations 0,
  top predicted risk 0.7002, high-risk items (>= 0.5) 7,
  unmeasured items (missing due/source timestamp) 79.
  Stale/blocked counts of 0 exclude those unmeasured items
  and are not evidence of health.

## Media ingest aggregate (2026-12-12 13:31 JST)

- Third media collection run: 8 items collected, 8 added after
  URL/hash/text deduplication; 44 items stored privately in total.
  Item text and URLs are not published; counts only.
- Added by source: Yahoo! News Japan 8, TikTok 0, X 0
  (TikTok rendered a blank screen with no explicit error;
  X returned HTTP 403 access denied; no bypass attempted for either).
- Cumulative by source: Yahoo! News Japan 28, TikTok 16, X 0.
- Cumulative by kind: watchlist 25, risk 9, action 6, none 4.
- Topics span 37 categories (largest: obituary-entertainment 3,
  commerce-shopping 3).
- Labels are single-pass machine labels, unmeasured against
  human gold; counts are accumulation evidence, not accuracy.

## Hourly cycle aggregate (2026-12-12 13:29 JST)

- Items 83 (82 open, 1 done); decision queue 45;
  needs-confirmation 45; corrections 13.
- Ledger: events 558, labels 143, audit 745, job runs 52,
  predictions 100, premises 15, thoughts 322,
  thought labels 1219, thought outcomes 11.
- This cycle: source check found no new actionable items
  (0 registered), auto-labels added 0,
  high-risk escalations 0, top predicted risk 0.7002,
  high-risk items (>= 0.5) 7,
  unmeasured items (missing due/source timestamp) 79.
  Stale/blocked counts of 0 exclude those unmeasured items
  and are not evidence of health.

## Owner-proxy labels aggregate (2026-12-12)

- Owner delegated labeling to the agent; labels recorded as proxy,
  not human gold (docs/55, modules/proxy_labels.py gate).
- Mixed pack 237 proxy labels, Japanese pack 231, disagreement
  cards 10 (prelabel 7, alternative 2, neither 1).
- Machine prediction non-null 3/237 and 0/231; recall vs proxy
  0.000 in both packs. Extractor abstains on real lines.
- Human gold for these packs remains 0; proof unchanged.

## Media ingest aggregate (2026-12-12 14:31 JST)

- Fourth media collection run: 8 items collected, 4 added after
  URL/hash/text deduplication (4 duplicates skipped); 48 items
  stored privately in total. Item text and URLs are not published;
  counts only.
- Added by source: Yahoo! News Japan 4, TikTok 0, X 0
  (TikTok rendered a blank screen with no explicit error;
  X returned HTTP 403 access denied; no bypass attempted for either).
- Cumulative by source: Yahoo! News Japan 32, TikTok 16, X 0.
- Cumulative by kind: watchlist 26, risk 10, action 6, none 6.
- Topics span 39 categories (largest: obituary-entertainment 3,
  commerce-shopping 3).
- Labels are single-pass machine labels, unmeasured against
  human gold; counts are accumulation evidence, not accuracy.

## Media ingest aggregate (2026-12-12 15:31 JST)

- Fifth media collection run: 20 items collected, 16 added after
  URL/hash/text deduplication (4 duplicates skipped); 64 items
  stored privately in total. Item text and URLs are not published;
  counts only.
- Added by source: TikTok 10, Yahoo! News Japan 6, X 0
  (X returned HTTP 403 access denied; no bypass attempted.
  TikTok Explore rendered after an initial blank/loading screen).
- Cumulative by source: Yahoo! News Japan 38, TikTok 26, X 0.
- Cumulative by kind: watchlist 35, risk 12, none 11, action 6.
- Topics span 54 categories (largest: obituary-entertainment 3,
  commerce-shopping 3).
- Labels are single-pass machine labels, unmeasured against
  human gold; counts are accumulation evidence, not accuracy.

## Media ingest aggregate (2026-12-12 16:31 JST)

- Sixth media collection run: 20 items collected, 16 added after
  URL/hash deduplication (4 duplicates skipped); 80 items
  stored privately in total. Item text and URLs are not published;
  counts only.
- Added by source: TikTok 10, Yahoo! News Japan 6, X 0
  (X returned HTTP 403 access denied; no bypass attempted).
- Cumulative by source: Yahoo! News Japan 44, TikTok 36, X 0.
- Cumulative by kind: watchlist 48, risk 13, none 13, action 6.
- Topics span 61 categories (largest: idol-dance 8,
  obituary-entertainment 3, commerce-shopping 3).
- Labels are single-pass machine labels, unmeasured against
  human gold; counts are accumulation evidence, not accuracy.

## Human gold 60 aggregate (2026-12-12 16:35 JST)

- Owner labeled 60/60 blind-sampled real lines (seed recorded,
  proxy labels sealed, answers frozen as human gold, private).
- Proxy agreement 26/60 = 0.433, Wilson 95% CI [0.316, 0.559];
  gate lower-bound >= 0.70 failed. Proxy not usable for tuning.
- Rule extractor vs human: recall 0/48 non-none, predictions
  non-none 0/60, exact 12/60. Proof 31 held. See docs/59.
