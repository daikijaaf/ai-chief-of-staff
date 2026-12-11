# 07 — Project management and PMO from business chat and meeting records

The core agent runs the project-management function — tracking,
follow-up, status, escalation — off the records the organization
already produces: business chat and meeting transcripts. Nobody fills
in a tracker for the agent's benefit; the agent reads what was already
said, extracts what it commits people to, and keeps the register true.

This chapter assumes **Microsoft Teams** as the platform. The same
design maps to Slack or any comparable chat product; only the
connection mechanics differ.

## Inputs

- **Teams channels, group chats, and designated DMs.** The principal
  designates which spaces are monitored. Undesignated spaces are
  searchable context for a task, not a monitored feed.
- **Meeting transcripts, recordings, and notes.** Where company policy
  and consent allow transcription, every meeting the principal attends
  (and designated meetings they do not) becomes a record the agent can
  extract from.
- **Calendar.** Who met whom, when, and what recurs — the skeleton the
  records hang on.
- **Shared files and trackers linked from chat.** When a spreadsheet or
  document is the team's own source of truth for something, the agent
  reads it and reconciles against it rather than competing with it.

Ingestion is continuous and exactly-once:

- **Per-channel watermarks.** Each monitored space carries a watermark —
  the last message or transcript segment processed. Every check starts
  from the watermark, so nothing is processed twice and nothing is
  missed across restarts, weekends, or the principal's computer being
  closed.
- **Session-keeping.** A signed-in Teams session is kept alive in the
  agent's browser at all times; monitoring work happens in duplicated
  tabs, never in the session-keeping tab itself (see
  [01-architecture.md](01-architecture.md)). Where an API or connector
  exists, it is preferred for reading; the browser session is the
  fallback and the verification path.

## Extraction

From chat and meeting records the agent extracts, as structured items:

- **Decisions** — what was decided, by whom, and what it supersedes.
- **Action items** — owner, due date, deliverable, and definition of
  done, in the words the record supports.
- **Open questions** — asked and not yet answered, with who was asked.
- **Risks, issues, and dependencies** — including dependencies on people
  or teams outside the project.
- **Commitments** — made by the principal and made to the principal,
  tracked separately; the principal's own commitments are the ones most
  often lost.
- **Date and scope changes** — any movement of a deadline or a boundary,
  recorded as a change, not an overwrite.

Two rules keep extraction trustworthy:

- **Every item carries its source reference** — channel or meeting, plus
  timestamp — so any item can be traced back to the exact words that
  created it. An item without a source does not enter the register.
- **Never invent an owner or a due date.** If the record does not say,
  the item is flagged as needing confirmation and queued for the
  principal or the likely owner. A guessed owner is worse than a missing
  one: it creates false confidence and a real person blamed for work
  they never accepted.

## Deduplication and reconciliation

The same work surfaces repeatedly — assigned in a meeting, discussed in
chat, reported done in another channel. The register holds it once:

- The same action appearing in a meeting and later in chat is **one
  item, updated**, with both source references attached.
- Status changes in chat close or reopen items. "Done," "blocked on X,"
  and "slipping to Friday" in a thread are register events, captured
  with their source.
- **Contradictions between sources are surfaced, not silently
  resolved.** If the meeting said Tuesday and the chat says Thursday,
  the item shows both, flagged, until a human settles it. Silent
  resolution is how registers become fiction.

## The tracking system

One register is the single source of truth. Per item: project,
milestone, action, owner, due date, status, blocker, next step, source
link. Templates: [../templates/project-register.md](../templates/project-register.md)
and [../templates/action-tracker.md](../templates/action-tracker.md).

- **Status lifecycle**: proposed → confirmed → in progress → blocked →
  done (or dropped, with reason). Items enter as proposed when extracted
  and become confirmed when the owner or principal acknowledges them.
- **Stale-item detection.** An item with no update past a threshold
  (set per project; a week is a sane default) is flagged stale and
  enters the follow-up queue automatically.
- **Blocker aging.** Blockers carry their age. A blocker older than its
  threshold escalates regardless of the item's due date — old blockers
  are where schedules actually die.
- **Decision queue.** Items only the principal can decide are separated
  into the judgment deck (see [04-operations.md](04-operations.md)),
  each with its basis and source, never buried in a status list.

## Progress management

- **Milestone plan vs. actual**, with variance stated in days and cause,
  not adjectives.
- **Dependencies and critical path in plain form**: what waits on what,
  and which chain determines the end date. Plain form means a short
  list a non-specialist can argue with, not a diagram nobody reads.
- **RAG status backed by evidence.** Red/amber/green is assigned from
  the records — missed dates, aged blockers, stale items, unanswered
  questions — with the evidence cited. A RAG status that cannot cite
  its evidence is a vibe, and vibes are not reported.
- **Slippage called out early, with cause.** The first missed
  intermediate date is reported when it happens, with the recorded
  reason, while recovery is still cheap.
- **Capacity view per owner.** Open items, due-date clustering, and
  blocker load per person, so overload is visible before it breaks.
  This is a workload view for planning, not a performance ranking, and
  it is never published as one.

## Task instruction and follow-up

The agent drafts assignments and follow-ups in Teams; sending follows
the standing stops (see [03-rules-and-methods.md](03-rules-and-methods.md)):

- **Approval gate.** Substantive assignments, deadline changes, and
  escalations require the principal's approval before sending. The
  draft arrives with its source and context attached; approval is one
  tap in the judgment deck.
- **Standing rule for the small stuff.** Simple acknowledgements may be
  sent on the principal's behalf; perfunctory or routine replies are
  skipped entirely. Anything that commits, decides, or carries tone
  goes through the gate.
- **Escalation ladder, polite and private.** First a gentle reminder to
  the owner with the item and its source. Then, if unresolved, a summary
  to the principal with options. Never public shaming, never a channel
  call-out, never a cc-as-pressure. The ladder respects working hours
  and time zones: reminders land in the owner's working day, not the
  agent's.

## Cadence

- **Short-interval chat checks** (every ten minutes in the original):
  extraction, watermark advance, urgent items surfaced.
- **Daily triage digest**: new items, items going stale, blockers
  aging, decisions needed — one short message, one topic per section.
- **Pre-meeting brief**: open items for the attendees, decisions needed,
  last commitments made by and to the principal, contradictions
  outstanding. Delivered before the meeting, from the register.
- **Post-meeting follow-up**: drafted promptly from the transcript —
  decisions, actions with owners and dates, open questions — and sent
  after approval. Template:
  [../templates/meeting-followup.md](../templates/meeting-followup.md).
- **Weekly PMO review and one-page status pack**: milestone variance,
  RAG with evidence, top blockers by age, decisions needed. Template:
  [../templates/weekly-status.md](../templates/weekly-status.md).
- **Portfolio view across projects** for steering: every project's RAG,
  next milestone, and oldest blocker on one page, so cross-project
  contention for the same people is visible.

## Boundaries

- **Privacy.** DM content is never surfaced to a group or another
  person. What was said in a 1:1 informs the principal's context and
  the register items the principal owns; it is not quoted onward.
- **No commitments beyond the stops.** The agent never commits the
  principal to dates, spending, or decisions beyond the standing rules,
  in chat or anywhere else. A drafted commitment is a proposal until
  approved.
- **Recording and transcription consent** and company policy are
  respected absolutely. Where transcription is not permitted, the agent
  works from notes the principal provides, and the register says so.
- **Records are the audit trail.** Extractions, status changes,
  approvals, and sent follow-ups are retained with sources, so any
  item's history can be reconstructed. The register is evidence, and it
  is kept like evidence.

## Rollout: shadow mode first

Trust in this function is earned in stages, and the stages are not
skippable:

1. **Week one — shadow mode.** The agent extracts and tracks only. It
   sends nothing. The register is compared against the principal's own
   list; extraction errors, invented owners (there must be none), and
   missed items are corrected, and the rules updated.
2. **Then reminders.** Gentle owner reminders enabled, still with every
   escalation going to the principal first.
3. **Then assignments.** Drafted assignments and follow-ups through the
   approval gate, widening only where the record justifies it.

A PMO that starts by sending messages will be switched off within a
month. A PMO that starts by being demonstrably right about what was
agreed becomes infrastructure.

The register is also where strategy lands. Initiatives, partnerships,
and post-acquisition integration from
[08-market-research-and-strategy.md](08-market-research-and-strategy.md)
enter this same register with milestones, owners, and kill-criteria
checks, so research findings become tracked work instead of
presentations. And the whole PMO loop — extraction, stale detection,
follow-up, status — runs autonomously on the cadence and charter in
[09-autonomous-operations.md](09-autonomous-operations.md), bringing
the principal only approval-gated items and the weekly status.

Runnable core: the [starter](../starter/README.md) implements this
chapter's register, extraction, deduplication, conflict surfacing,
stale detection, and decision queue against file imports, with a
synthetic demo measuring the mechanics.
