# Roadmap

Done since first publication: live adapters (webhook with trust-tier
enforcement, watcher, Graph interface, LLM extractor), premise gate
on all creation paths, supervisor job + self-diagnosis log, first
live pilot with anonymized aggregates ([PILOT-METRICS.md](PILOT-METRICS.md)),
excluded example suites repaired into CI.

Next, in order:

1. **Pilot duration** — weeks, not hours: proxy-decision count, owner
   overturn rate, correction rate, decision-queue age trend.
2. **Real-chat extraction labels** — human-labeled sample; precision /
   recall against the rule baseline before anyone relies on it.
3. **Third-party ramp** — one adopter runs the first-week setup cold;
   every stall becomes a gap with evidence, docs fixed at the stall.
4. **Live tenant read** — one real Graph/mailbox read through the
   adapter, recorded with its failure modes.
5. **Supervisor effect test** — owner corrections with vs. without
   third-person supervisor review; publish either result.
6. **core.py split** — ~1,900-line single file. First extraction done
   (1.12.3): prediction weights + pure update math to
   `chief/prediction.py`, re-exported from core. Next, in order of
   isolation: label ledger, scheduler, extraction. Each step keeps
   core re-exports so callers do not break, and lands only with the
   full starter suite green.
