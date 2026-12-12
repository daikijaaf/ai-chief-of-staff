# 13 — Evidence and limits

What is measured, what is design, and what is unmeasured. This chapter
exists so nobody — including the system itself — quotes a design claim
as a result.

## Measured

### Example projects (synthetic or public data, results stated plainly)

| Project | Measured headline |
| --- | --- |
| rag-eval-lab | Recall@5 saturated at 1.000 for all six methods; correct refusals only 4–6 of 11 unanswerable questions; semantic search last (outcome 0.712) |
| multi-agent-langgraph-lab | Real-model run: 2 of 6 tasks passed gold verification, zero unsupported claims, about $0.01 per verified outcome |
| browser-agent-lab | 2 of 2 registered goals, 3.0 steps per outcome, 34 tests |
| autonomous-baseline-agent | 73 items, 126 connections, 26 models, 0 verified surviving |
| user-spend-model-lab | 1,376 leaves, 39 attribute groups at 100% coverage, 9,894/9,894 recomputation checks; leaf amounts are stacked assumptions |
| trading-research-agents-lab | Committee +13.19% vs buy-and-hold +30.21%; best strategy not significant after correction (deflated Sharpe 0.917); IC negative for both scorers |
| agent-ready-jp-lab | 17 checks/100 points; measured sites 56–89; URL diagnosis succeeded on 1 of 4 major sites (CORS) |

Details and caveats live in each example's README under
[../examples/](../examples/). Test suites verified locally and wired
into CI: starter 101, agent-ready-jp-lab 72, rag-eval-lab 34,
trading-research-agents-lab 93 (standard library only), plus
autonomous-baseline-agent 22 and user-spend-model-lab 24 (openpyxl
only; the spend-model tests build their generated taxonomy/model on a
clean copy via `tests/bootstrap.py`, and the baseline lab ships
trimmed fixtures so snapshot idempotency holds). browser-agent-lab
and multi-agent-langgraph-lab need third-party packages (Playwright,
LangGraph) and stay out of CI, stated here rather than hidden.

### Starter demo (synthetic, reproducible in one command)

`cd starter && python3 -m chief demo` on invented data measures:
13 items extracted from a meeting transcript plus a chat export,
9 added, 3 merged by deduplication, 1 status update applied,
1 due-date conflict surfaced (not overwritten), 1 item flagged
needs-confirmation, re-import skipped as exactly-once, extraction
recall 9/9 against the labeled demo set, market brief and evolution
review generated, stale and decision-queue counts reported. These
numbers prove the mechanics run; synthetic data does not prove field
precision on real chat.

### Extraction evaluation and pilot simulation (synthetic, labeled)

`starter/eval/extraction_eval.py`: 185 labeled synthetic lines.
After the 2026-12-12 pattern expansion it scores precision 0.981 /
recall 0.993 and is no longer the hard test.

`starter/eval/external_eval.py` (2026-12-12, external LLM-generated
labeled data under an authorized $50 API budget; actual usage
3,910 input / 11,782 output tokens, estimated about $0.31): on
natural phrasing the rule extractor's recall was 0.034 (precision
1.000) before tuning. After adding Japanese markers and natural
English/Japanese patterns, tuned on a 271-line set: precision
1.000 / recall 0.690 there, and precision 1.000 / recall 0.428 on
a 210-line held-out set generated afterward with different topics.
Audit (2026-12-12, local only): 481 external lines were 72% English;
Japanese negatives were only 7 lines; one line overlapped tuning and
held-out (removed, held-out now 209). Generic natural-form patterns
added from tuning misses raised tuning recall to 0.815 and held-out
recall to 0.682 at precision 1.000 on both. A 70-line Japanese
template supplement (balanced kinds incl. negatives) scores 1.000 /
1.000, but template lines are easy by construction and prove
coverage of those forms only, not field accuracy.
The tuning/held-out gap is the generalization estimate. An LLM
classifier blind-labeling the held-out set agreed with the
generator labels 210/210 (before the one duplicate line was removed
from the held-out set), but the same model generated and
labeled, so that is agreement, not field accuracy. Conclusion:
rules alone miss most natural phrasing; the LLM extractor or
marker discipline must close the gap. Real-chat accuracy remains
unmeasured. Hybrid extraction measured 2026-12-12 on the same
209-line held-out set: LLM alone (claude-opus-4-5, 25-line shuffled
chunks) precision 0.961 / recall 0.972; rule-first hybrid (rules
kept, LLM only where rules miss) 0.978 / 0.989, vs rules alone
1.000 / 0.682. A single unchunked 209-line batch call collapsed to
0.380 / 0.380 (alignment failure): batch size is a correctness
parameter, not just a cost one. Caveats unchanged: lines are
LLM-generated and the evaluating model family overlaps the
generator, so this is agreement on synthetic natural phrasing, not
field accuracy. Sprint API usage 7,529 input / 1,181 output
tokens, estimated about $0.07.

Multilingual coverage (2026-12-12): template sets for en/ar/zh/fr/es
(84 tuning + 84 held-out lines per language, disjoint topics and
phrasings, local generation, no API) score 1.000/1.000, coverage of
those forms only. A 140-line natural probe (28/language, external
LLM generated/labeled, markers banned, est. about $0.11) showed
pre-tuning recall en 0.458, ar 0.292, zh 0.167, fr 0.000, es 0.125
at precision ~1.000: marker patterns do not transfer to natural
phrasing in any language. Natural-form patterns tuned on that probe
raise it to recall 0.983, but that is tuning data, not held-out
evidence; per-language field accuracy remains unmeasured.

`starter/eval/pilot_simulation.py`: a four-week SIMULATION (invented
company and chat, deterministic generator) through the real import,
scheduler, metrics, and board-report paths: 28 records, 77 items
added, 28 exactly-once skips on re-import, 5 status updates, weekly
stale/decision-queue counts reported. A simulation is not a pilot and
proves composition of mechanics only. Import timing on the build
machine: 10,000 records in about 5.4 seconds (single run, indicative).

Adapters (webhook, watcher, Graph interface, LLM extractor) are
tested with mock transports and a localhost server; no live tenant,
mailbox, or model endpoint has been exercised from this repository.

## Design only (not yet proof)

- PMO at scale: the register, extraction, dedup, stale and conflict
  mechanics run in the starter; running them against a real
  organization's full chat volume, with follow-up sending under
  approval, is design ([07](07-project-management-pmo.md)).
- Always-on market monitoring and the newcomer entry pack: the brief
  generator and staleness flags run; continuous monitoring quality is
  design ([08](08-market-research-and-strategy.md)).
- Self-evolution: gap scoring, correction log, and review generation
  run; whether the loop actually improves an operation over quarters
  is design ([11](11-self-evolution.md)).
- 24-hour autonomy: scheduler, watchdog, audit, and anti-polling run;
  unattended operation inside granted scopes depends on the adopter's
  harness, sessions, and approvals ([09](09-autonomous-operations.md)).

## Unmeasured

- Core-operation outcomes: hours returned to the principal, decisions
  prepared vs taken, failure and correction rates in a live operation.
  No such numbers are claimed anywhere in this package. The starter's
  `metrics` command is the instrument: run it weekly, keep the audit
  log, and produce your own numbers. Its hours-returned figure is a
  labeled estimate with stated assumptions, never a measurement.
- Live-adapter behavior against a real tenant or model endpoint,
  and LLM extraction precision against the rule baseline on real
  records. Interfaces and mock tests exist; field numbers do not.
- Adopter ramp time. "About a week of part-time attention" is a design
  target from [../SETUP.md](../SETUP.md), not a measured result; the
  first pilot's feedback loop ([../ROADMAP.md](../ROADMAP.md)) is how
  it gets measured.

## The rule

A number in this repository is either measured (with its data and
caveats attached), an estimate (labeled, assumptions stated), or absent.
If you find one that is none of those, it is a bug; see
[../CONTRIBUTING.md](../CONTRIBUTING.md).

## First live pilot, first findings

The design entered a real operation (private register, anonymized
here). Day-one findings, stated as findings not marketing: a daily
cycle was too slow and moved to hourly; decision proxy needed an
explicit tier line from the principal; and stale/blocked metrics read
zero not because the operation was healthy but because due dates and
blockers were unfilled. The starter now reports unmeasured items
explicitly instead of letting zero imply health. Outcome numbers from
the pilot are not claimed until they cover a meaningful period.

## Solomon-distance supervisor: design, effect unmeasured

The objective supervisor reviews the actor in the third person
("what would I advise him" first), borrowing Solomon's paradox from
human judgment research. Whether third-person framing improves LLM
judgment is NOT measured here; same-model actor/supervisor errors may
correlate. The supervisor job, self-diagnosis log, and premise gate
are implemented in the starter; the framing's effect is design.
Pilot aggregates: [../PILOT-METRICS.md](../PILOT-METRICS.md).

Bulk labeled set (2026-12-12, $10 API cap): 9,829 new unique
LLM-generated/labeled natural lines (EN/JA, 16 topics, markers
banned; 393 duplicates removed; usage 6,997 input / 300,581 output
tokens, est. about $7.55). Tuning 7,210 lines, held-out 3,099.
Rules before new patterns: tuning precision 0.997 / recall 0.244,
held-out 0.997 / 0.256, far below the 209-line held-out recall of
0.682: small-set recall overstated rule coverage at volume. After
generic patterns tuned on tuning misses only: 0.989 / 0.411 tuning,
0.990 / 0.436 held-out. Conclusion strengthened: rules are a
high-precision first pass, not a natural-language extractor.
