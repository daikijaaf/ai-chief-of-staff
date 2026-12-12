# Deployment

The starter is one Python package and one SQLite file. Any always-on
machine works: a small VM, a home server, or the owner's laptop.
Pick one mechanism; all of them run the same commands.

- `chief.service` + `chief-run-due.timer` (systemd): webhook server
  always on, due jobs every 15 minutes.
- `chief-scheduler.service` (systemd, alternative to the run-due
  timer; run one or the other): resident scheduler daemon with
  lockfile, heartbeat file, exponential backoff on tick failure, and
  systemd watchdog notifications (`WatchdogSec=180`). Check it with
  `python3 -m chief scheduler-status --heartbeat <path>`.
- `chief-backup.service` + `chief-backup.timer` (systemd): daily
  checksummed backup of the register (plus schedule config) into
  `/opt/chief/backups`, verified immediately after writing. Copy that
  directory off-host; same-disk backups do not survive disk loss.
- `com.example.chief.plist` (launchd, macOS): due jobs every
  15 minutes; run `serve` separately if you want the webhook.
- `crontab.example`: the same on any Unix, plus a daily backup line.
- `Dockerfile` + `docker-compose.yml`: container with a named volume
  for the register and inbox; the `scheduler` compose profile adds
  the resident daemon sharing the same volume.

Before exposing the webhook beyond localhost: set
`CHIEF_WEBHOOK_TOKEN`, terminate TLS at a reverse proxy, and keep the
register file backed up (it is the system of record). Tokens for
Graph and LLM adapters come from environment variables only; never
commit them.

Connectors, scheduler, and backup/restore in full:
[../../docs/20-connectors-deploy-backup.md](../../docs/20-connectors-deploy-backup.md).
