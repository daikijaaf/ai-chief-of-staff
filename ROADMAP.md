# Roadmap

Next, in order:

1. **Live adapters** — Teams/Slack/email/calendar ingestion behind the
   starter's import shapes and `Extractor` interface, read-only first,
   with the same exactly-once watermarks and trust tiers.
2. **Pilot feedback loop** — first adopter runs the first-week ramp;
   every place they stall becomes a capability gap with evidence, and
   the setup docs are fixed at the stall point, not around it.
3. **Measured-operation report** — one live operation publishes its
   starter metrics over a quarter: items tracked, stale aging,
   decision-queue age, correction rate, hours returned with the
   estimate validated against a time log.
4. **Fix excluded example suites** — autonomous-baseline-agent snapshot
   idempotency failures and user-spend-model-lab clean-copy test error,
   then add them to CI.
5. **LLM extractor reference adapter** — behind the existing interface,
   with precision measured against the rule extractor on a labeled set
   before anyone relies on it.
