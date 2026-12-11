"""Live adapters: webhook ingestion, file watching, Microsoft Graph
(Teams) fetch interface, and an LLM extractor. Stdlib only. No adapter
holds credentials in the repository; tokens come from environment
variables at run time. Tests use mock transports and never touch the
network."""
