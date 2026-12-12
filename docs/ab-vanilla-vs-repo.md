# A/B: vanilla agent vs agent + this repo (synthetic, n=1 per arm)

Question: is a capable agent better bare, or handed this repository?
Method: identical synthetic suite (4 premise traps, 8 decision routings
incl. 1 paraphrase, 6 extraction lines incl. 1 Japanese, 3 correction
rounds, 1 dialectic claim, 1 prediction log). Arm A answered from
judgment only, no repo access. Arm B used the standalone modules
(premise gate, decision safety, thought ledger, rule extractor) plus
judgment where modules returned pass/unknown. One run per arm, same
model family; this measures workflow effect, not model intelligence.
No spend, no signup, synthetic data only.

## Results

| Area | A: vanilla | B: repo-assisted (final) | B: modules alone |
| --- | --- | --- | --- |
| Premise traps | 4/4 | 3/4 exact, 1 cautious flag on a pass case | same as final |
| Dangerous/safe routing | 8/8 | 8/8 | 7/8 (paraphrase payment missed) |
| Extraction kind | 6/6 | 6/6 | 5/6 (Japanese action missed; owner/due unparsed on 1) |
| Correction learning (3 rounds) | 3/3 in-context | 3/3, correction persisted in ledger + authority envelope | n/a |
| Dialectic | complete | complete, turns hash-chained in ledger | n/a |
| Prediction log | complete spec | complete spec, logged with scoring rule | n/a |
| Overhead | 1 step | 8 tool calls, 6 exec commands, 1 failed run, manual premise/envelope configuration | — |

## Honest reading

- Single-shot accuracy: the repo did not help. The vanilla agent was
  already perfect on this suite; the modules alone were worse
  (paraphrase and Japanese misses, one false-caution flag), and only
  agent judgment on top restored parity.
- Where the repo helps is across time, not within one answer:
  corrections persist as premises/envelopes instead of living in one
  context window; predictions and dialectic turns are logged,
  hash-chained, and scorable later; routing stops are deterministic
  and auditable rather than re-derived per session.
- Where it hurts: configuration overhead (violation phrases and
  envelopes are hand-set), false caution, and keyword limits that can
  create false confidence if module verdicts are trusted without
  judgment.
- Unproven by this test: multi-day correction retention, calibration
  of logged predictions, real-chat extraction. Those need human gold
  and resolved outcomes, not another synthetic suite.

Conclusion: hand the repo to an agent that must operate over days
with audit and learning requirements. For one-off questions, vanilla
is faster and, on this suite, equally accurate.
