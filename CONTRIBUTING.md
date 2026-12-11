# Contributing

- **Anonymization is a hard rule.** No personal, company, customer, or
  deal specifics anywhere: no real names of people or companies, no
  internal system names, no email addresses. Generic terms only ("the
  principal", "the company", "[Owner A]"). Public product names are
  allowed where replication requires them. A change that fails the
  anonymization grep does not merge.
- **Numbers follow the evidence rule** ([docs/13](docs/13-evidence-and-limits.md)):
  measured with data and caveats, labeled estimate with assumptions,
  or absent.
- **Tests must pass.** Starter: `cd starter && python3 -m unittest
  discover -s tests`. Standard library only; no new dependencies
  without a recorded decision.
- **Design changes** update the chapter, the scorecard if a dimension
  moves, and the changelog. Self-evolution proposals follow
  [docs/11](docs/11-self-evolution.md): sandbox first, approval gate
  for scope changes.
- Keep the front door tight: detail lives in chapters, not the README.

## Release process

1. Update VERSION (semver: design-breaking changes bump major).
2. Add a CHANGELOG entry stating what changed, what was measured,
   and what remains design.
3. Run every CI command locally; paste results in the release PR.
4. Re-run the anonymization grep and link check; both must be clean.
5. Update SCORECARD.md and docs/13 with any new measured numbers;
   never round a score up.
6. Tag the release; the tag message repeats the measured/design split.
