"""Live adapters: webhook ingestion, file watching / file drop
(.txt/.md/.json, RSS/Atom, mbox/.eml, .ics), RSS/Atom feed fetch,
mbox and calendar import, Microsoft Graph (Teams) fetch interface,
and an LLM extractor. Stdlib only. No adapter holds credentials in
the repository; tokens come from environment variables at run time.
Tests use mock transports and never touch the network. See
docs/20-connectors-deploy-backup.md for the audit and trust tiers."""
