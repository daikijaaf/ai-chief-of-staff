# Capability gap log

_One log for every missing function, role, and tool the system
detects. Nothing enters without evidence; nothing leaves without a
recorded decision. Score = leverage x frequency x risk / effort,
used for ranking only. See
[../docs/11-self-evolution.md](../docs/11-self-evolution.md)._

**Owner:** [core agent] · **Reviewed:** [weekly] · **Last review:** [date]

| ID | Gap | Evidence | Freq. | Cost (hours/wk or risk) | Score | Status | Decision / date |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [G-001] | [Contract clauses checked by hand each time] | [3 contracts in 2 weeks; principal corrected 2 missed renewal clauses] | [Weekly] | [2 h/wk; missed-notice risk] | [High] | [Trialing] | [Shadow triage approved, date] |
| [G-002] | [No owner for vendor renewals] | [Renewal found 5 days before notice deadline] | [Monthly] | [Auto-renewal cost risk] | [High] | [Open] | [Decision card pending] |
| [G-003] | [Meeting notes not distilled to decisions] | [Principal re-reads transcripts before reviews] | [Daily] | [1.5 h/wk] | [Medium] | [Adopted] | [Function enabled, date] |

## Entry rules

- Evidence is mandatory: failed task, correction, unanswered
  question, manual residue measured in hours, or work fitting no
  role. "A tool exists" is not evidence.
- Status moves: open, trialing (shadow first), adopted, rejected
  with reasons and revisit date, deferred with a date, retired.
- Bottom of the backlog is pruned quarterly; deletions recorded.
