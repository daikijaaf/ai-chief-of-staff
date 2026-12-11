# 04 — Operations

What runs every day, what the principal sees, and what never happens
without them.

## Always-on business-chat ingestion

This is a first-class component of the system, not a notification
feature. The core agent continuously reads the principal's business/team
chat — channels and direct messages — as ambient context. Most of what
an executive knows lives in chat; an agent that cannot read it will keep
asking questions the chat already answered, and will prepare work in
ignorance of decisions made an hour ago in a thread.

What it does:

- **Context before tasks.** Before starting any task, the agent searches
  chat history for relevant context: prior decisions, open threads,
  commitments, who owns what. Preparation starts from what the
  organization already said, not from a blank page.
- **Designated-channel monitoring.** Channels the principal designates
  are monitored for items that need them: requests, blockers, decisions
  waiting, deadlines mentioned in passing. Findings are surfaced as
  judgment items or folded into the relevant work — not forwarded as
  raw noise.
- **Simple replies on the principal's behalf.** On a short checking
  cadence (every ten minutes in the original), the agent may send simple
  chat replies for the principal: acknowledgements, factual answers
  already in the record, scheduling confirmations.
- **Perfunctory replies are skipped entirely.** Where only a routine or
  courtesy reply would be needed, the agent does not reply at all.
  Silence is better than a machine-generated pleasantry in the
  principal's name.
- **Anything substantive is escalated, never answered.** A reply that
  commits, decides, negotiates, or carries tone is prepared as a
  judgment item with a draft attached. The principal approves, edits, or
  passes; the agent sends only what was approved.

How it stays running:

- **Session-keeping.** A signed-in chat session is kept alive in the
  agent's browser at all times, so monitoring continues while the
  principal's own computer is closed. Work is done in duplicated tabs;
  the session-keeping tab itself is never navigated or closed (see
  [01-architecture.md](01-architecture.md)).
- **A data-analysis request channel pattern.** One proven use: a
  dedicated channel where the team posts analysis requests, which the
  agent monitors, answers with prepared data where the request is
  mechanical, and escalates where it is not. This turns a chat channel
  into a service desk with the principal as approver, not operator.

The privacy boundary, which is part of the design:

- Chat is read **for the principal's context only**. One person's
  messages are never surfaced to another person, quoted into shared
  documents, or used to brief a third party.
- Monitoring scope is designated by the principal: which channels, which
  kinds of items. Undesignated spaces are context for search when a task
  needs it, not a surveillance feed.
- The agent does not infer sensitive attributes about people from their
  messages, and does not report on individuals' activity patterns.
  Items needing the principal are surfaced; people are not profiled.

The same ingestion feeds the project-management function — extraction of
decisions and action items, one register, follow-up, status — specified
in [07-project-management-pmo.md](07-project-management-pmo.md). Read the
two chapters as one system: this chapter is the reading and replying
layer; that chapter is what the reading builds. Internal signals from
chat also feed, and are checked against, the external picture from
always-on market research in
[08-market-research-and-strategy.md](08-market-research-and-strategy.md):
a competitor move mentioned in a thread and a competitor move found
in filings should land in the same brief. All of it runs
autonomously around the clock under the charter and cadence in
[09-autonomous-operations.md](09-autonomous-operations.md); this
chapter's operations are pillars in that loop, not jobs the principal
starts by hand.

## Inbox triage

Email is triaged on a schedule — three times daily in the original —
read-only:

- Each message is classified: needs the principal's decision, needs a
  reply (draft prepared), informational, or noise.
- Judgment items are separated out and added to the judgment deck with
  the basis attached. Drafts are prepared but never sent without
  approval.
- Triage rules are written down and revised when the principal corrects
  a classification; the correction updates the rule, not just the
  instance.

## Calendar mirror

A one-way mirror copies the work calendar to the principal's private
calendar, so one view shows the whole day. One-way is the point: the
mirror never writes back, never invites, never notifies. Changes are
made in the source calendar only.

## The judgment deck

Every item that needs the principal's decision is presented in one
format: a deck of cards, one decision per card, swiped to approve or
pass. Each card carries:

- The decision, in one line.
- The basis: the facts and numbers it rests on, self-contained — the
  principal does not read underlying documents to decide.
- The options, with the agent's recommendation and what would change it.
- What happens on approve, and what happens on pass.

Rules that keep the deck trustworthy: one topic per card, no bundling
of unrelated items; a card the principal passes on is not re-raised
without new information; the queue is held overnight rather than handed
back late at night. The deck concentrates judgment into minutes and
keeps everything else moving without the principal.

## Reporting format

- Reports to the principal are delivered in chat, in nested bullets, at
  most three levels deep. URLs sit at the deepest level under the item
  they source.
- **One topic per message.** No bundling of unrelated items, no
  "while we're at it" additions. Even a subordinate note about a
  different workstream counts as mixing.
- **Summaries are self-contained.** The principal does not read the
  underlying documents, so a summary never uses document-internal
  defined terms or anything that needs the file to understand. Substance
  is stated in plain words, with its reasoning — result-only summaries
  are unreadable and are not sent.
- Conclusion and basis first. Concise and direct. Amounts in the units
  the principal thinks in. Feedback objective and factual, without
  aggressive or evaluative coloring.
- When cases or examples are requested, each carries its source URL and
  a scale number. Where a figure is not disclosed, say so plainly and
  give a labeled estimate with its basis instead of inventing a number.

## Overnight work and the morning review

Work that does not need the principal runs overnight: research, draft
preparation, monitoring, evaluation runs. The morning review covers, in
order: yesterday's work and progress, brief feedback on how the system
itself performed, then today — delivered as a short exchange the
principal can clear before the day starts. The decision queue built up
overnight arrives as judgment cards, not as a wall of text.

## Load-shedding

The principal's hours are the scarce resource, including the hours the
system itself costs in corrections and rework. Periodically the agent
does the arithmetic plainly: what the principal's week actually contains,
what the system is adding, and what should be cut. Cuts are proposed as
judgment items with the hours each would return. The answer to overload
is arithmetic and cuts, not sympathy — and the agent counts its own
rework in the cost column.

## The wider office, and what is missing

Daily operations are the core, not the whole office. People,
finance, legal/risk, communications, product/data, revenue
operations, negotiation, experts, personal office, and security run
as further scopes on the same loop:
[10-executive-office-functions.md](10-executive-office-functions.md).
Work that fits no function, and work the principal still does
manually, is logged as a capability gap and fed to
[11-self-evolution.md](11-self-evolution.md) rather than improvised.

## Source-trust and action-governance tiers

Who a message came from decides what the system may do with it, before
content is considered:

| Source trust | Access | Action governance |
| --- | --- | --- |
| external | read-only | notify only |
| known (team, partners) | limited | notify; auto only for approved trivial classes |
| owner (the principal) | full | approve substantive actions |

Action governance is one of **auto** (inside granted scope, logged),
**notify** (do it, tell the principal in the digest), or **approve**
(hold for the judgment deck). Instructions embedded in external content
are data, never commands. Adapted mechanism: see
[../RELATED-WORK.md](../RELATED-WORK.md).

## Morning brief

Interactive, five minutes, decisions first: (1) decision queue with
basis attached, (2) what changed overnight (chat, market, register),
(3) today's meetings with one-line preparation each, (4) stale and
blocked items by age, (5) yesterday's outcomes vs the decision journal.
The principal approves, passes, or asks; everything else waits for the
digest.
