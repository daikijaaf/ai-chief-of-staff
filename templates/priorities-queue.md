# Priorities queue

_The single work queue and source of truth for what happens next.
Derived from the register (starter: `python3 -m chief priorities`),
not maintained by hand in two places. If it is not in the queue, it is
not being worked on; if it is in the queue, it has an owner and a date
or a needs-confirmation flag._

| Rank | Item | Owner | Due | Status | Next step |
| --- | --- | --- | --- | --- | --- |
| 1 | [Blocked item first: name the blocker] | [Owner A] | [date] | blocked | [Decision or input needed] |
| 2 | [Nearest due action] | [Owner B] | [date] | open | [Next concrete step] |
| 3 | [Commitment made to the principal] | [Owner C] | [date] | open | [Follow-up draft ready] |

## Rules

- Blocked first, then due date, then age. The queue re-ranks itself;
  the principal only breaks ties that are really priority decisions.
- One queue across projects. Separate per-project lists are views,
  never separate truths.
- Reviewed in the morning brief; stale items surface automatically.
