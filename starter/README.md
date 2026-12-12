# Starter — the runnable minimal core

The design chapters describe the operating system. This directory is the
smallest working piece of it: a local register, file ingestion with
exactly-once watermarks, rule-based extraction, deduplication, a cadence
scheduler with a watchdog, a market-brief generator, a self-evolution gap
log, and a metrics scorecard. Python standard library only. The core
makes no network calls and holds no keys; optional adapters
(`chief/adapters/`) add webhook ingestion, a file watcher, a read-only
Microsoft Graph (Teams) fetch interface, and an LLM extractor, all
configured by environment variables and tested with mock transports.

## 10-minute quickstart

```bash
cd starter
python3 -m chief demo          # synthetic end-to-end run, measured counts
python3 -m chief doctor        # environment check with plain-language fixes
python3 -m chief --db chief.db init
python3 -m chief --db chief.db import demo/meeting.md
python3 -m chief --db chief.db import demo/chat.json
python3 -m chief --db chief.db priorities
python3 -m chief --db chief.db decisions
python3 -m chief --db chief.db metrics
```

Import your first real file the same way: a meeting transcript or chat
export as `.txt`/`.md` (timestamped lines), a generic JSON list
(`[{timestamp, author, text}]`), or a Teams-export-like JSON shape
(`{messages:[{createdDateTime, from:{displayName}, body:{content}}]}`).
Marked lines are extracted: `Decision:`, `Action: @Owner by YYYY-MM-DD:`,
`TODO: ... (@Owner, due YYYY-MM-DD)`, `Question:`, `Risk:`,
`Commitment: @Owner will ... by YYYY-MM-DD`, `Watch:`, `Done:`,
`Reopen:`. Anything without an owner or date is flagged
needs-confirmation and tagged `confidence: guessing`; explicitly marked
items are tagged `confidence: observed`. The system never guesses an
owner or a date.

Drop directive files into `inbox/`; the next `run-due` imports them and
moves them to `inbox/processed/`.

Schedule the loop with your OS scheduler (cron, Task Scheduler, launchd):

```bash
python3 -m chief --db chief.db run-due --schedule config/schedule.json --out out/
python3 -m chief --db chief.db status   # watchdog: last runs, failures, overdue
python3 -m chief --db chief.db audit    # audit log as JSONL event stream
```

## Architecture in one diagram

```text
chat/meeting files ─┐
directive inbox ────┤  import (exactly-once, watermarks)
research notes ─────┘        │
                             v
                    extraction (rules; LLM adapter
                    plugs in behind Extractor)
                             │
                             v
              SQLite register ── dedup / conflicts / stale
              (actions, decisions, questions, risks,
               commitments, watchlist, gaps, audit)
                    │            │             │
              priorities   decision queue   metrics
                    │            │             │
              scheduler (run-due) + watchdog + audit JSONL
```

## Commands

`init`, `add`, `list`, `update`, `close`, `import`, `inbox`, `stale`,
`decisions`, `conflicts`, `priorities`, `decision-add` (records the WHY),
`decision-outcome`, `premise-add`, `premise-list` (premise ledger;
decisions violating a premise keyword are rejected), `diagnosis-log`
(supervisor self-diagnosis from register evidence), `label-add`,
`label-state`, `label-vector` (weighted label ledger: append-only
assertions with confidence, source trust, freshness decay, and
invalidation instead of deletion), `run-due`, `status`, `import-research`, `brief`,
`gap-add`, `gaps`, `correction-add`, `review`, `metrics`, `doctor`,
`screen` (partner/target scoring), `cost-add`, `costs` (per-role cost
ledger vs budgets), `audit`, `demo`, `vision-set`, `vision`, `diagnose-add`,
`diagnose`, `board-report` (autonomous-company core: vision record,
evidence-bound diagnosis scorecard, one-page board report).
`dashboard` (read-only local UI: register/metrics/queue/traces/health
on 127.0.0.1:8792), `metrics-export` (Prometheus/JSON, read-only),
`doctor --full` (core checks plus dashboard/observability checks).
Install as a command with `./install.sh` (entry point `chief`;
see [../docs/21-dashboard-observability-packaging.md](../docs/21-dashboard-observability-packaging.md)).

## Tests

```bash
python3 -m unittest discover -s tests   # 184 tests, stdlib only
```

## What it deliberately does not do

- No live Teams/Slack/email connection. Adapters are yours; the import
  shapes and the `Extractor` interface are the seams. An LLM extractor
  implements `extract(text) -> list[Extracted]` behind your own adapter;
  the starter ships a rule extractor and a fake for tests, and makes no
  API calls.
- No sending of any kind. Follow-ups are prepared in the full system
  ([../docs/07-project-management-pmo.md](../docs/07-project-management-pmo.md))
  and held for approval; the starter only tracks.
- No required daemon. `run-due` executes what is due and exits; your OS
  scheduler provides the clock. An opt-in resident scheduler
  (`chief scheduler`, lockfile + heartbeat + backoff) exists for hosts
  where that is simpler; run one or the other, not both.
- No multi-user permissions. One register, one principal, local file.
  See [../SECURITY.md](../SECURITY.md).

## Demo output (captured, synthetic data)

```text
$ python3 -m chief demo
SYNTHETIC DEMO (invented company and people)
  import: 7 records, 13 extracted, 9 added, 3 merged,
          1 status update, 1 needs-confirmation
  reimport_skipped: 2 (exactly-once)
  conflicts: 1 (surfaced, not overwritten)
  decision_queue: 2
  ... market brief, evolution review, board report follow
```

## Adapters and deployment

```bash
CHIEF_WEBHOOK_TOKEN=... python3 -m chief serve --port 8791   # POST /ingest
python3 -m chief watch --dir inbox --interval 30             # file watcher
CHIEF_GRAPH_TOKEN=... python3 -m chief graph-import --team <id> --channel <id>
python3 -m chief import-feed https://example.com/feed.xml    # RSS / Atom
python3 -m chief import-mbox ~/mail/export.mbox              # email export
python3 -m chief import-ics ~/calendar.ics                   # calendar export
python3 -m chief filedrop --dir inbox                        # all formats, processed/failed
python3 -m chief scheduler --interval 60                     # resident daemon (lock+heartbeat)
python3 -m chief backup --out backups/                       # checksummed, verified
python3 -m chief backup-verify backups/chief-backup-....zip
python3 -m chief restore backups/chief-backup-....zip --force
```

Connector audit, trust tiers, scheduler and backup semantics:
[../docs/20-connectors-deploy-backup.md](../docs/20-connectors-deploy-backup.md).

Graph setup (least-privilege read-only scopes) is documented in
`chief/adapters/graph.py`. Ingestion defaults to the hybrid
extractor (rules first, LLM only for missed/ambiguous records)
whenever `CHIEF_LLM_BASE_URL` and `CHIEF_LLM_MODEL` are set
(`CHIEF_LLM_API_KEY`, OpenAI-compatible, strict JSON validated,
fallbacks counted, in `chief/adapters/llm.py`). With no LLM
configured, ingestion is rule-only: that fallback is documented
low-recall (0.436-0.458 natural held-out vs hybrid 0.957 on the
500-line sample), so configure an LLM for real chat. Always-on deployment units (systemd,
launchd, cron, Docker) are in [deploy/](deploy/README.md).

## Measured evaluation

```bash
python3 eval/extraction_eval.py   # 185 labeled synthetic lines
python3 eval/pilot_simulation.py  # 4-week SIMULATION + import timing
```

Rule extraction: template set precision 0.987 / recall 0.993;
externally generated natural-phrasing sets (eval/external_eval.py)
precision 1.000 / recall 0.690 tuning, 0.428 held-out. Rules alone
miss most natural phrasing; see docs/13. The simulation is labeled as a
simulation everywhere; it is not a pilot. Import timing on the build
machine: 10,000 records in about 5.4 seconds. Results JSON sits next
to each script. Real-chat accuracy and field usefulness remain
unmeasured until an adopter labels their own data.
