# Scorecard — honest self-assessment

Scored against the rubric the package set for itself. Evidence links
are to files, tests, or measured output. Scores are not inflated: where
a dimension is still weak, it says so.

| Dimension | Weight | Score | Evidence |
| --- | ---: | ---: | --- |
| Coverage | 15% | 96 | 13 chapters including the autonomous-company capstone (vision, diagnosis, build, operate, manage, board report) over the whole executive job: [docs/README.md](docs/README.md); office functions and self-evolution included |
| Readability / entry | 15% | 92 | [START-HERE.md](START-HERE.md) three paths (10 min / 1 hour / first week), chapter index with times, boot sequence, decision checklist, [architecture diagram](docs/architecture.svg) |
| Evidence | 20% | 88 | Seven measured examples with negative results; starter demo measured; extraction evaluation expanded to 666 labeled lines plus multilingual sets (en/ar/zh/fr/es); natural-phrasing held-out recall 0.682 at precision 1.000, marker patterns shown not to transfer; four-week simulation labeled as simulation; import timing measured; [docs/13](docs/13-evidence-and-limits.md) separates measured / design / unmeasured. Day-one live pilot aggregates and backtests in [PILOT-METRICS.md](PILOT-METRICS.md); still no real-chat labels or meaningful-period outcomes |
| Reproducibility | 25% | 93 | Runnable [starter](starter/README.md): register, exactly-once ingestion, extraction, dedup, inbox, scheduler, watchdog, brief, gap log, cost ledger, metrics, doctor; live adapters (webhook, watcher, Graph interface, LLM extractor) with mock tests; deploy units (systemd/launchd/cron/Docker); 66 tests passing; 10-minute quickstart. No live tenant exercised |
| Anonymization / safety | 10% | 93 | Zero-hit mechanical grep over the tree; standing stops, trust tiers, [SECURITY.md](SECURITY.md) threat model |
| Maintenance | 15% | 92 | [VERSION](VERSION), [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md) with release process, [ROADMAP.md](ROADMAP.md), CI running starter + five example suites, issue/PR templates, dependabot |

**Weighted total: 92 / 100 (self-assessment).** An independent external review (2026-12-12, different rubric weighting evidence and claim-implementation match more heavily) scored 55/100, then 63/100 after the first fixes; that review is the stricter read and its remaining gaps are tracked in docs/13 and PILOT-METRICS.md. Up from an honestly assessed 70 before
the starter, entry paths, evidence chapter, and maintenance layer
existed, and 89 before live adapters, the extraction evaluation, the
simulation, and the two repaired example suites. It is still not 95:
the remaining points require a real pilot and real-data measurement,
and claiming them now would break the package's own evidence rule.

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
roadmap sequences them; the score moves when evidence lands, not when
prose improves.
