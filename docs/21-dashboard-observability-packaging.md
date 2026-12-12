# 21. Dashboard, observability, packaging (the vessel)

The starter core could record and decide, but you could not *look* at
it without reading CLI output, scrape its state, or install it as a
command. This chapter is that vessel layer: a read-only local
dashboard, structured logging and metrics export, a health endpoint,
an expanded doctor, and packaging. It adds no brain: nothing here
decides, sends, spends, or writes to the register.

## Run it

```bash
cd starter
python3 -m chief --db chief.db dashboard          # http://127.0.0.1:8792
python3 -m chief --db chief.db metrics-export     # Prometheus text
python3 -m chief --db chief.db metrics-export --format json
python3 -m chief --db chief.db doctor --full      # core + vessel checks
./install.sh                                      # pip install (entry point: chief)
./install.sh --check                              # no install; doctor --full on a throwaway db
```

After install, the same commands work as `chief ...` from anywhere.
One honest limit: `chief demo` reads `demo/` next to the source tree,
so run the demo from a checkout; dashboard, doctor, and metrics work
installed.

## Dashboard (`starter/chief/dashboard.py`)

Standard library only, server-rendered HTML, no JavaScript. The
webhook `serve` command keeps port 8791; the dashboard defaults to
8792 so both can run side by side.

| Endpoint | What |
| --- | --- |
| `GET /` | HTML: health, headline counts, decision queue, traces, recent register items (30s meta refresh) |
| `GET /healthz`, `/health` | JSON health; 200 when ok, 503 when degraded/down |
| `GET /api/snapshot` | register + metrics + queue + traces + health in one document |
| `GET /api/register` | counts by status/kind + recently updated items (`?limit=`, max 500) |
| `GET /api/metrics` | same keys as `chief metrics`, from the read-only snapshot |
| `GET /api/queue` | decision queue (open questions, needs-confirmation, blocked) with `age_days` and `age_basis` |
| `GET /api/traces` | event-ledger traces, newest first (`?limit=&type=`) |
| `GET /api/doctor` | read-only doctor-expansion checks as JSON |
| `GET /metrics` | Prometheus text exposition |

Age honesty carries over from the core: queue age is measured from
`source_ts` when known and labelled `created_at_unmeasured` when it
is only registration time. Counts are exact; list sections are capped
by `limit` and the metrics payload says so.

### Read-only is enforced, not promised

- The register is opened with SQLite `mode=ro` plus
  `PRAGMA query_only=ON`. The dashboard process *cannot* write, even
  by bug. A missing register file is reported as health `down`; it is
  never silently created.
- Only `GET`/`HEAD` are answered; `POST`/`PUT`/`PATCH`/`DELETE` get
  405. There are no forms and no mutation endpoints to secure.
- `/api/doctor` deliberately runs only the read-only expansion
  checks: core `doctor` opens the register read-write and probes
  writability, which a read-only server must never do. Run
  `chief doctor --full` on the host for the full set.
- Responses carry `Cache-Control: no-store`,
  `X-Content-Type-Options: nosniff`, and a `default-src 'none'` CSP.
  Item titles are HTML-escaped.

### Exposure boundary

The dashboard has **no auth** and shows item titles. It binds
`127.0.0.1` by default and refuses a non-loopback `--host` unless
`--allow-remote` is passed explicitly. Beyond localhost, put it
behind a reverse proxy with TLS and auth that you operate; the flag
is an acknowledgement, not a security feature.

## Observability (`starter/chief/observability.py`)

- **Structured logging**: one JSON object per line (`ts`, `level`,
  `logger`, `msg`, plus fields) to stderr. The dashboard logs
  `dashboard_start`, `dashboard_request`, and `dashboard_error`.
  Token values are never logged.
- **Metrics registry**: in-memory counters/gauges with Prometheus and
  JSON export. Process metrics reset on restart and say so
  (`chief_process_uptime_seconds`); the register remains the system
  of record. Snapshot gauges include `chief_items_total`,
  `chief_decision_queue`, `chief_needs_confirmation`,
  `chief_stale_7d`, `chief_conflicts_open`, `chief_health_ok`,
  items by status/kind, and trace events by type.
- **Health payload**: `ok` only if every check passes. A partial
  pass is `degraded` with the failed checks named, never rounded up
  to healthy.
- **Doctor expansion** (`doctor --full`): register opens read-only,
  core tables present (optional feature tables reported), journal
  mode, disk headroom, dashboard bind is loopback, port valid, token
  env presence (names only, never values), stdlib availability. Same
  `(name, passed, detail)` shape and plain-language fixes as core
  doctor; read-only throughout.

## Packaging (`starter/pyproject.toml`, `starter/install.sh`)

- `pyproject.toml`: setuptools, zero runtime dependencies,
  `requires-python >=3.10`, console entry point `chief =
  chief.cli:main`, packages `chief` and `chief.adapters`. Version is
  kept in sync with the repo `VERSION` file; the dashboard reports
  the installed distribution version first, then `VERSION`.
- `install.sh`: `pip install --user .` (or into `$VIRTUAL_ENV`),
  `--editable` for hacking, `--check` for a no-install doctor run.
  With setuptools already present,
  `pip install --no-build-isolation .` works fully offline.

## Verification

```bash
cd starter && python3 -m unittest tests.test_dashboard -v   # 17 tests
python3 -m unittest discover -s tests                       # full suite
```

The tests assert the load-bearing claims directly: register file hash
unchanged after snapshots, HTML rendering, and refused write methods;
missing register reported down and not created; non-loopback bind
refused without opt-in; health never rounds up; doctor expansion
leaks no token value; `metrics-export` and `doctor --full` work
through the CLI without mutating the register.

## What this deliberately does not do

- No writes, approvals, or queue actions in the UI. Deciding stays in
  the CLI/core paths where the premise gate and authority envelope
  live; a dashboard button would be a second, weaker write path.
- No auth, sessions, or multi-user views. One register, one
  principal, local file (see [../SECURITY.md](../SECURITY.md)).
- No metrics persistence or alerting. Scrape `/metrics` with your own
  Prometheus, or export on a schedule; alerting policy is operator
  work, not starter code.
