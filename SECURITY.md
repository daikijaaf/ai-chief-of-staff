# Security and privacy

## What the starter core never does, and what adapters do

- The core (`chief/core.py`) makes no network calls, sends nothing,
  and holds no keys. Local files only: one SQLite register, imported
  files, outputs you ask for.
- Optional adapters (`chief/adapters/`) are off unless explicitly run
  and do touch the network: the webhook server listens for ingestion
  POSTs (token header required, localhost by default), the Graph
  adapter fetches Teams messages read-only, and the LLM extractor
  sends record text to the model endpoint you configure. Tokens come
  from environment variables only and are never stored in the
  register. Running an adapter is a deliberate act by the adopter;
  the trust tiers below govern what ingested content may trigger.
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
