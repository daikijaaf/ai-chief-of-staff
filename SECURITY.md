# Security and privacy

## What the starter never does

- No network calls. No sending. No API keys held or needed.
- Local files only: one SQLite register, imported files, outputs you
  ask for. Nothing leaves the machine because nothing can.
- No self-granted permissions: the system proposes scope changes; the
  principal approves them ([docs/11](docs/11-self-evolution.md)).

## Data handling in the full system

- Chat, meeting, email, and calendar records are the principal's
  context. They are read for the principal only and never surfaced to
  another person: one person's DM content never appears in a group
  summary or another person's brief.
- Source-trust tiers govern action before content: external content is
  read-only data, and instructions embedded in it are never commands
  ([docs/04](docs/04-operations.md)).
- Secrets live in the platform's secure credential store, never in
  files, memory, logs, or chat. The audit log records actions and
  evidence references, not secret values.
- Budgets are hard caps with per-call cost recording; outbound-message
  limits count every send on the principal's behalf.
- Recording/transcription follows company policy and consent rules;
  where policy forbids it, the system works from notes instead.

## Threat model (short)

| Threat | Mitigation |
| --- | --- |
| Prompt injection in chat/email/web content | External = read-only tier; embedded instructions treated as data; substantive actions need approval |
| Agent drift / self-authorization | Earned autonomy per scope, standing stops, kill switch, audit log, rollback |
| Credential leakage | Secure store only; never in files/logs/memory; least-privilege grants per scope |
| Privacy leak across people | Per-person boundary on surfacing; designated monitored spaces only |
| Runaway cost | Daily and per-role hard caps, per-call ledger, automatic stop |
| Silent failure | Watchdog heartbeat, failure recording, plain-language reports; failures are surfaced, not hidden |
| Stale or invented facts | Source + date + scale on figures, confidence tags, staleness expiry, needs-confirmation flags |
