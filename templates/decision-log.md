# Decision log

_Every significant decision with its premises and a review date, so
decisions are revisited when premises break, not when someone
remembers. Forecasts recorded here are scored when outcomes land.
See [../docs/10-executive-office-functions.md](../docs/10-executive-office-functions.md)._

| ID | Date | Decision | Why (reasoning) | Premises (what must stay true) | Options considered / rejected | Forecast | Review date | Outcome (updated when known) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [D-001] | [date] | [Enter market via partner, not subsidiary] | [Channel access beats control at this stage] | [Partner covers channel X; regulation Y unchanged] | [Subsidiary: too slow; acquisition: no target at price] | [First revenue in 2 quarters] | [date] | [pending] |
| [D-002] | [date] | [Hire country lead before sales team] | [Trust is the bottleneck, not coverage] | [Relationships precede pipeline in this market] | [Sales first] | [Pipeline in 90 days] | [date] | [scored: partly right] |

## Rules

- Premises are stated so they can break visibly; a broken premise
  resurfaces the decision automatically.
- Forecasts carry a date and a measurable outcome; calibration is
  reported monthly.
- The log records who decided. The agent prepares and tracks; it
  does not decide.

- The WHY is recorded at decision time, in the decider's terms. A log
  that records what but not why cannot teach the system anything.
- Outcomes are updated when they land (nightly review checks for due
  review dates); an outcome left blank past its review date is itself
  surfaced in the decision queue.
- Starter: `decision-add --why ... --options ...` and
  `decision-outcome <id> <outcome>` keep the same fields in the register.
