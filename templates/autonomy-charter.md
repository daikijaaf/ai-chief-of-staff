# Autonomy charter

_Autonomy is granted per scope, in writing, and earned in stages:
shadow/read-only, then supervised through approval gates, then
autonomous within the scope. Promotion is on evidence; demotion is
explicit. See
[../docs/09-autonomous-operations.md](../docs/09-autonomous-operations.md)._

**Principal:** [name] · **Set:** [date] · **Last revised:** [date]

## Scopes and stage per scope

| Scope | Stage (shadow / supervised / autonomous) | Boundaries of the scope | Evidence for promotion | Granted / revised |
| --- | --- | --- | --- | --- |
| Business-chat replies | [Supervised] | [Simple replies only; perfunctory skipped; substantive gated] | [Shadow week: zero wrong extractions] | [Date] |
| PMO follow-up | [Shadow] | [Extract and track; send nothing] | [Register matches principal's list] | [Date] |
| Market research | [Autonomous] | [Public sources; briefs on cadence] | [Figures sourced, dated, scaled] | [Date] |
| Inbox drafts | [Supervised] | [Drafts prepared; sending gated] | [Classification corrections near zero] | [Date] |
| Document drafting | [Supervised] | [Staged review; delivery with handover] | [Reviews actually ran, reported truthfully] | [Date] |

## Standing stops (never autonomous, any stage)

- Spending beyond the pre-approved envelope: [amount/month], hard
  cap [amount]. API charges count as spending.
- Outward sending beyond approved classes: [list approved classes;
  everything substantive, committing, negotiating, or carrying tone
  is gated].
- The principal's own decisions: [strategy, hiring, investment,
  dates and money commitments].
- Irreversible actions: [always explicit approval, consequences
  stated].

## Escalation rules

- Interrupt only for: decisions, risks where waiting removes
  options, and results.
- Everything else accumulates into digests: [daily / weekly cadence].
- Decision items arrive as judgment cards with basis attached;
  queue held overnight unless [deadline rule].
- Silence never blocks work inside granted scope; silence never
  counts as approval outside it.

## Budget caps

| Budget | Envelope | Hard cap | On hitting cap |
| --- | --- | --- | --- |
| Specialist-model API | [Amount/month] | [Amount] | [Pause affected work; surface decision] |
| Data / research subscriptions | [Amount] | [Amount] | [Propose; principal approves] |

## Kill switch and pause

- Pause one scope: "[pause + scope]" — takes effect immediately,
  confirmed back with what stopped.
- Stop everything: "[stop everything]" — all autonomous action
  halts; read-only ingestion [continues / also stops, decide here].
- Resume: "[resume + scope]".
- Pausing needs no justification and is never argued with.

## Audit and review

- Audit log location: [path]. Every autonomous action: what, when,
  evidence/trigger, charter scope, reversible or not.
- Charter review cadence: [monthly], plus after any repeated error
  class (scope narrows until the record is clean).

## Per-role budgets and outbound limits

| Role | Daily budget cap | Per-call cap | Outbound messages/day | On hitting cap |
| --- | --- | --- | --- | --- |
| [researcher] | [amount] | [amount] | 0 | [stop role, notify] |
| [drafter] | [amount] | [amount] | 0 | [stop role, notify] |
| [core agent] | [amount] | [amount] | [limit] | [stop sending, notify] |

- Cost is recorded per call in the ledger (starter: `cost-add`,
  `costs`); caps are hard stops, not alerts.
- Outbound limits count every message sent on the principal's behalf,
  including approved classes. Substantive sending still needs approval
  regardless of remaining limit.
