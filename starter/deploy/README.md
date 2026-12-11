# Deployment

The starter is one Python package and one SQLite file. Any always-on
machine works: a small VM, a home server, or the owner's laptop.
Pick one mechanism; all of them run the same commands.

- `chief.service` + `chief-run-due.timer` (systemd): webhook server
  always on, due jobs every 15 minutes.
- `com.example.chief.plist` (launchd, macOS): due jobs every
  15 minutes; run `serve` separately if you want the webhook.
- `crontab.example`: the same on any Unix.
- `Dockerfile` + `docker-compose.yml`: container with a named volume
  for the register and inbox.

Before exposing the webhook beyond localhost: set
`CHIEF_WEBHOOK_TOKEN`, terminate TLS at a reverse proxy, and keep the
register file backed up (it is the system of record). Tokens for
Graph and LLM adapters come from environment variables only; never
commit them.
