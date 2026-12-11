# pmo-tracking

Run the project-management loop off business chat and meeting records:
extract what the organization already agreed, keep one register true,
follow up politely, and escalate only what needs the principal. Assumes
Microsoft Teams; the same design maps to Slack or similar. Full design:
`docs/07-project-management-pmo.md` in this package.

## Inputs and ingestion

- Monitor only designated spaces: channels, group chats, and DMs the
  principal named. Undesignated spaces are searchable context, not a
  feed.
- Ingest meeting transcripts, recordings, and notes where consent and
  policy allow; calendar for the meeting skeleton; shared files and
  trackers linked from chat, reconciled against rather than competed
  with.
- Keep a per-channel watermark (last processed message/segment). Start
  every check from the watermark: exactly-once, nothing missed across
  restarts.
- Keep a signed-in session alive so monitoring continues while the
  principal's computer is closed; work in duplicated tabs, never the
  session-keeping tab.

## Extraction rules

Extract as structured items: decisions, action items (owner, due date,
deliverable, definition of done), open questions, risks/issues/
dependencies, commitments by and to the principal, date/scope changes.

- Every item carries a source reference (channel or meeting +
  timestamp). No source, no register entry.
- Never invent an owner or due date. Ambiguous items are flagged
  "needs confirmation" and queued, not guessed.
- Record date/scope changes as changes with history, not overwrites.

## Deduplication and reconciliation

- The same action in a meeting and later in chat is one item, updated,
  with all source references attached.
- Status statements in chat ("done", "blocked on X", "slipping to
  Friday") close, block, or reschedule items, with source.
- Contradictions between sources are surfaced flagged, never silently
  resolved.

## Tracking checks (each cycle)

- Status lifecycle: proposed → confirmed → in progress → blocked →
  done / dropped with reason.
- Stale detection: no update past the project threshold → follow-up
  queue.
- Blocker aging: blockers past threshold escalate regardless of due
  date.
- Decision queue: items only the principal can decide go to the
  judgment deck with basis and source.
- RAG status only with cited evidence from the records; variance and
  slippage reported early with recorded cause; capacity per owner
  watched for overload (planning view, never a performance ranking).

## Follow-up and the approval gate

- Draft assignments and follow-ups in chat; substantive assignments,
  deadline changes, and escalations need the principal's approval
  before sending.
- Simple acknowledgements may be sent under the standing rule;
  perfunctory replies are skipped entirely.
- Escalation ladder: gentle reminder to the owner with item and source
  → summary to the principal with options. Never public shaming or
  channel call-outs. Respect working hours and time zones.
- Never commit the principal to dates, spending, or decisions beyond
  the standing stops. Never surface DM content to a group or another
  person.

## Cadence

- Short-interval chat checks (default ten minutes): extract, advance
  watermarks, surface urgent items.
- Daily triage digest: new, stale, aging blockers, decisions needed.
- Pre-meeting brief: open items, decisions needed, last commitments.
- Post-meeting follow-up drafted promptly from the transcript, sent
  after approval.
- Weekly one-page status pack; portfolio view across projects.

## Shadow mode (rollout, non-negotiable)

1. First week: extract and track only, send nothing. Compare the
   register against the principal's own list daily; fix extraction
   rules where it errs. Zero invented owners is the pass condition.
2. Then enable gentle reminders, escalations still via the principal.
3. Then drafted assignments through the approval gate, widening only
   where the record justifies it.
