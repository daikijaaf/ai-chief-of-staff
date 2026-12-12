# Extraction coverage: abstention measured (v1.59.0)

Gap (from docs/55): the rule extractor's recall against owner-proxy
labels on real pilot lines was 0.000 in both packs, yet
`import_records` reported only what was extracted. A record the
extractor returned nothing for was marked seen and vanished from
every count: silent abstention read as "nothing happened".

## Dialectic

- Premise "recall 0 means the patterns are too narrow; widen them":
  attacked. Own-kind explicit markers are rare in the proxy-labeled
  lines (decision markers in 30/186 proxy-decision lines; action
  2/72; risk 8/55; question 0/12; watchlist 1/23; commitment 0/7,
  anonymized aggregates). The proxy labels are semantic (the line
  states a decision), the extractor is speech-act markers. Widening
  regexes toward the proxy labels would overfit the agent's own
  labels and manufacture false positives on `none` lines. Premise
  fell as the primary fix.
- Premise "sentence splitting fixes anchoring": tested, fell.
  Splitting multi-sentence records changed tp/fp/fn by zero in both
  packs.
- Premise "abstention is safe if it is measured": survived. The
  defect is not abstaining; it is abstaining invisibly, so coverage
  collapse cannot trigger the LLM/human route or an alarm.
- Competition: A widen patterns (rejected: proxy overfit), B status
  quo silent (rejected: unmeasured), C measure abstention in import
  stats + audit (adopted: no invented items, no behavior change to
  extracted items, falsifiable).

## Change

`import_records` stats now carry `extracted_records`,
`unextracted_records`, and `extraction_coverage`
(extracted_records / new records, rounded 4dp). Coverage is `None`,
not 0, when no new record was seen (unmeasured, per the
unidentifiable-returns-None rule). The stats dict is already written
to the audit log, so every import path (CLI, inbox, webhook,
watcher, Graph) inherits the measurement.

## Backtest (all-data definition, anonymized aggregates only)

Proxy packs replayed through the coverage definition: mixed pack
coverage 3/237 = 0.0127, Japanese pack 0/231 = 0.0000. That is the
number that was previously invisible. It is a coverage measurement,
not precision/recall and not human gold; proof stays 31, degrees
soul 81 / vessel 90 / proof 31 held, $0 spent.

Rollback: revert this commit; stats keys are additive.
