# 20. Connectors, scheduler daemon, backup/restore

The vessel layer: how outside material gets in, how the loop stays
running, and how the register survives disk loss. Everything here is
Python standard library only, and every connector funnels into the
same exactly-once import path (`core.import_records`): record hashes
make re-import a no-op, watermarks advance per source, and trust tiers
decide whether extracted items need owner confirmation before they
become work.

## Audit: what existed, what was missing

| Capability | Before | Now |
| --- | --- | --- |
| Generic webhook receiver | Yes: `chief serve`, token auth (constant-time compare), trust-tier header, localhost by default | Unchanged; it was already the generic receiver |
| Microsoft Graph (Teams) fetch | Yes: read-only, token from environment, injectable transport | Unchanged |
| LLM extractor | Yes, behind the `Extractor` interface | Unchanged |
| File watcher | `.txt/.md/.json` only, parse error killed the pass | Dispatches every format below; failures counted, pass continues |
| Directive inbox (`process_inbox`) | `.txt/.md/.json`, moved to `processed/`, name collisions could overwrite | Unchanged (scheduler job); file drop below is the general path |
| File drop (all formats) | Missing | `chief filedrop` |
| RSS / Atom | Missing | `chief import-feed <url>` |
| Email mbox / .eml | Missing | `chief import-mbox <path>` (+ `.eml` via file drop) |
| Calendar .ics | Missing | `chief import-ics <path>` |
| Scheduler | One-shot `run-due` only; OS timer provided the clock | `chief scheduler` resident daemon, plus the one-shot path unchanged |
| Backup / restore | "Keep the register backed up" (advice only) | `chief backup`, `chief backup-verify`, `chief restore` with checksums |
| Deploy units | systemd webhook + run-due timer, launchd, cron, Docker | + scheduler service (systemd watchdog), daily backup service/timer, compose `scheduler` profile |

## Connectors

All commands run from `starter/` with `--db <register>` as usual.

```bash
# RSS 2.0 / Atom: entries land as watchlist items
python3 -m chief import-feed https://example.com/feed.xml

# Email export: one record per message, attachments listed, not opened
python3 -m chief import-mbox ~/mail/export.mbox

# Calendar export: one record per event, cancelled events skipped
python3 -m chief import-ics ~/calendar.ics

# File drop: every format by suffix, moved to processed/ or failed/
python3 -m chief filedrop --dir inbox --settle-seconds 5
```

File-drop suffixes: `.txt .md .json .xml .rss .atom .mbox .eml .ics`.
A file that fails to parse moves to `failed/` with an `.error.txt`
sidecar and the scan continues; name collisions in `processed/` are
disambiguated by content hash, never overwritten. `--settle-seconds`
defers files modified more recently than the window, so a file still
being copied is not imported half-written. `.part`/`.tmp`/hidden
files are ignored. The watcher (`chief watch`) uses the same parser
dispatch but never moves files.

### Trust tiers

Default tier for feed, mbox, ics, and file drop is `external`:
extracted items are forced to needs-confirmation, because senders,
feed authors, and calendar organizers are not the owner. Pass
`--tier owner` only where the source is solely the owner's own
material (a drop directory only the owner can write to, a mailbox of
the owner's own directives). `--tier known` is the middle tier.
This mirrors the webhook's `X-Chief-Tier` handling.

### Limits, stated plainly

- Feed fetch requests the URL the operator passes (http/https only,
  5 MB cap, no embedded credentials). It does not block private
  addresses: only configure feed URLs you chose, the same rule as any
  cron `curl`. DOCTYPE/ENTITY documents are rejected.
- mbox import reads an export you already hold. There is no IMAP
  connection, no sending, and attachments are named, never opened.
  HTML-only mail is reduced to text; scripts and styles are dropped.
- .ics recurrence (RRULE) is recorded in the record text, not
  expanded. A weekly event imports once, at its first start, and says
  so. Timezones convert to UTC when a TZID is present; floating times
  are kept as written rather than assigned an invented zone; all-day
  events keep date precision.
- Feed/calendar entries become watchlist items (`Watch: <title>`).
  Marked lines inside email bodies and event descriptions
  (`Action:`, `Decision:`, `Risk:` ...) extract as usual.

## Scheduler daemon

```bash
python3 -m chief scheduler --schedule config/schedule.json \
  --out out/ --inbox inbox --filedrop-dir inbox \
  --interval 60 --lockfile chief-scheduler.lock \
  --heartbeat chief-scheduler-heartbeat.json
python3 -m chief scheduler-status --heartbeat chief-scheduler-heartbeat.json
```

Each tick optionally scans the file-drop directory, then runs due
jobs (`core.run_due`, unchanged). The daemon adds:

- **Lockfile** with pid/host/token. A second daemon is refused; a lock
  left by a dead pid on the same host is taken over. Release removes
  only a lock still owned by this process.
- **Heartbeat** JSON rewritten atomically every tick (tick count, last
  status, consecutive failures, next sleep). `scheduler-status`
  judges liveness by heartbeat age and exits non-zero when stale, so
  any external monitor can alarm on it.
- **Backoff**: consecutive tick failures sleep exponentially
  (interval x 2^n, capped at 900s) instead of hammering a broken
  register. Failures are counted in the heartbeat, never swallowed.
- **systemd watchdog**: under `Type=notify`, READY=1 and WATCHDOG=1
  go to `NOTIFY_SOCKET` each tick; `deploy/chief-scheduler.service`
  sets `WatchdogSec=180` so a hung daemon is restarted.
- SIGTERM/SIGINT finish the current tick, release the lock, exit.

Run either the daemon or the OS timer (`chief-run-due.timer`, cron,
launchd), not both against one register. The webhook server may run
alongside either, as before; SQLite serializes writers, and ticks are
short.

`--filedrop-tier` defaults to `external`. The systemd unit passes
`owner` with a comment asserting only the owner writes to the inbox;
remove it if that assertion is false on your host.

## Backup, verify, restore

```bash
python3 -m chief --db chief.db backup --out /opt/chief/backups \
  --include config/schedule.json
python3 -m chief backup-verify /opt/chief/backups/chief-backup-....zip
python3 -m chief --db chief.db restore <archive> --force \
  --extract-dir /opt/chief/restored-files
```

- A backup is a zip: a consistent SQLite snapshot (sqlite3 backup
  API, safe against a live register), any `--include` files/dirs
  (symlinks skipped, never followed), and `manifest.json` with a
  SHA-256 and size per member, the snapshot integrity result, and
  table counts. A `.sha256` sidecar covers the archive itself.
  `--out` a directory generates a timestamped archive name inside it.
  Backup refuses to archive a register that fails integrity_check.
- `backup-verify` recomputes every checksum, rejects unlisted or
  unsafe members, checks the sidecar, and runs integrity_check on
  the snapshot. Exit code is non-zero on any failure, so timers and
  monitors can alarm on it. `deploy/chief-backup.timer` runs backup
  plus verify daily.
- `restore` verifies first and refuses a bad archive. It refuses to
  overwrite an existing register without `--force`; with `--force`
  the replaced register is kept beside it as
  `chief.db.pre-restore-<timestamp>`. The swap is `os.replace`, so a
  crash mid-restore cannot leave a torn register. Extra files extract
  only with `--extract-dir`, under the same overwrite protection.
- Copy backups off-host. A backup on the same disk as the register
  does not survive the failure it exists for. Retention/pruning is
  the operator's policy; nothing here deletes old backups.

## Tests

`starter/tests/test_connectors_deploy_backup.py` covers RSS/Atom
parsing (including DOCTYPE rejection), mbox decoding and HTML
reduction, .ics folding/timezones/cancelled/all-day events, file-drop
move/quarantine/settle/collision behaviour, scheduler lock takeover,
backoff, heartbeat watchdog, the sd_notify datagram, and the full
backup/verify/tamper/restore cycle through both the library and the
CLI. No network: feed fetch is tested through an injected transport.
