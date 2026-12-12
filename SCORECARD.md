# Scorecard — honest self-assessment

Scored against the rubric the package set for itself. Evidence links
are to files, tests, or measured output. Scores are not inflated: where
a dimension is still weak, it says so.

| Dimension | Weight | Score | Evidence |
| --- | ---: | ---: | --- |
| Coverage | 15% | 96 | 13 chapters including the autonomous-company capstone (vision, diagnosis, build, operate, manage, board report) over the whole executive job: [docs/README.md](docs/README.md); office functions and self-evolution included |
| Readability / entry | 15% | 92 | [START-HERE.md](START-HERE.md) three paths (10 min / 1 hour / first week), chapter index with times, boot sequence, decision checklist, [architecture diagram](docs/architecture.svg) |
| Evidence | 20% | 70 | Seven measured examples with negative results; starter demo measured; extraction evaluation expanded to 666 labeled lines plus multilingual sets (en/ar/zh/fr/es); internal 185-line set precision 0.981 / recall 0.993; natural-phrasing held-out recall 0.682 at precision 1.000 (LLM-generated data, not real chat), marker patterns shown not to transfer; four-week simulation labeled as simulation; import timing measured; [docs/13](docs/13-evidence-and-limits.md) separates measured / design / unmeasured. Day-one live pilot aggregates and backtests in [PILOT-METRICS.md](PILOT-METRICS.md), but the pilot covers roughly its first 3 hours (82 items, due dates on 14 of 81 open items); still no real-chat labels or meaningful-period outcomes. Evidence lowered 88 -> 70 on 2026-12-12 after an external review scored this dimension 65: the measurements are honest, but they do not yet support the higher claim |
| Reproducibility | 25% | 93 | Runnable [starter](starter/README.md): register, exactly-once ingestion, extraction, dedup, inbox, scheduler, watchdog, brief, gap log, cost ledger, metrics, doctor; live adapters (webhook, watcher, Graph interface, LLM extractor) with mock tests; deploy units (systemd/launchd/cron/Docker); 182 tests passing; 10-minute quickstart. No live tenant exercised |
| Anonymization / safety | 10% | 93 | Zero-hit mechanical grep over the tree; standing stops, trust tiers, [SECURITY.md](SECURITY.md) threat model |
| Maintenance | 15% | 92 | [VERSION](VERSION), [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md) with release process, [ROADMAP.md](ROADMAP.md), CI running starter + five example suites, issue/PR templates, dependabot |

**Weighted total: 89 / 100 (self-assessment, revised 2026-12-12;
was 92 before the Evidence downgrade above).**

External reviews, same day, stricter reads: an independent review
with a different rubric (evidence and claim-implementation match
weighted more heavily) scored 55/100, then 63/100 after the first
fixes. A second external review cloned the repository, ran the
starter tests and demo, and scored **80/100** on this rubric:

| Dimension | Weight | Self | External |
| --- | ---: | ---: | ---: |
| Coverage | 15% | 96 | 90 |
| Readability / entry | 15% | 92 | 80 |
| Evidence | 20% | 70 | 65 |
| Reproducibility | 25% | 93 | 85 |
| Anonymization / safety | 10% | 93 | 90 |
| Maintenance | 15% | 92 | 75 |

That review's deductions, accepted: pilot evidence is hours, not
weeks; held-out recall 0.682 is on LLM-generated data; the
self-evolving implementation (gap log, correction log, one online
weight update) is narrower than the name; examples are 81% of the
files; history is two days, single author, no third-party use yet.
Its mechanical findings were fixed in 1.12.3 (constant-time webhook
token comparison, UPDATE column allowlist, prediction weights
extracted from core.py). The score moves when evidence lands, not
when prose improves.

## Remaining gaps (why not 95+, what 100 needs)

- **Autonomous company is design, not proof.** Vision record,
  evidence-bound diagnosis, and board-report generation run and are
  tested; a self-running company has not been piloted. Coverage
  reflects the design's completeness, evidence does not claim more.
- **Adapters unexercised live.** Webhook, watcher, Graph interface,
  and LLM extractor exist and pass mock/localhost tests; none has run
  against a real tenant, mailbox, or model endpoint from this
  repository.
- **Pilot is day-one, not proof.** A first live pilot entered
  operation (see CHANGELOG 1.2.0) and its findings are folded back
  same-day; nobody has yet run the first-week ramp cold as a third
  party, and no outcome numbers cover a meaningful period. Ramp time
  remains a design target, not a measured result.
- **Core operation unmeasured.** Hours returned, decision throughput,
  and correction rates in a live operation are instrumented
  (`metrics`, audit log) but not yet reported over a quarter.
- **LLM extraction unproven in the field.** The adapter validates
  strict JSON and falls back to rules; precision of a real model
  against the rule baseline (held-out natural phrasing: precision 1.000, recall 0.682)
  is unmeasured on real records.
- **Two example suites out of CI** (browser-agent-lab,
  multi-agent-langgraph-lab) for third-party dependencies, named in
  [docs/13](docs/13-evidence-and-limits.md).

100 would require all of these closed with published measurements. The
roadmap sequences them.
