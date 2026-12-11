# autonomous-operations

Run the whole system as a 24-hour autonomous, proactive operation:
continuous ingestion, scheduled cycles, and event triggers across
every pillar, bringing the principal only decisions and results.
Autonomy is per-scope, earned in stages, and bounded by standing
stops that never become autonomous. Full design:
`docs/09-autonomous-operations.md` in this package.

## The loop

- Continuous ingestion with watermarks: business chat, meeting
  records, market signals, inbox, calendar. Exactly-once; nothing
  missed across restarts.
- Scheduled cycles: short-interval checks, daily triage and PMO
  digest, weekly PMO review and market brief, monthly deep dive,
  overnight preparation with morning review.
- Event triggers act immediately: new decision in chat, blocker past
  aging threshold, competitor/regulatory move, deadline approaching
  without update, research past its staleness date.
- Cadence table maintained as a fill-in schedule
  (`templates/operating-cadence.md`): pillar, trigger/cadence,
  autonomous action, what reaches the principal.

## Queue generation and anticipation

- Derive the work queue from the PMO register (stale items,
  blockers, milestones, queued decisions), watchlists and research
  staleness, the calendar (briefs, follow-ups), and the principal's
  constants (priority order; work serving none is not queued).
- Anticipate the next step and prepare it before being asked:
  pre-meeting briefs, draft follow-ups, updated entry packs,
  screened partners/targets. State the next step unasked; take it
  when it arrives.
- Preparation is unlimited; presentation is limited to what the
  principal asked for, must decide, or must know. Never proactively
  present personalized material unasked.

## Autonomy charter and stage promotion

- Charter in writing (`templates/autonomy-charter.md`): scopes,
  stage per scope, boundaries, standing stops, escalation rules,
  budget caps, kill switch.
- Stages per scope: shadow/read-only → supervised through approval
  gates → autonomous within the scope. Every scope starts in shadow.
- Promotion on evidence: clean extraction record (no invented
  owners, dates, or figures; nothing material missed), then clean
  supervised record. Demotion explicit on repeated error classes;
  scope narrows until the record is clean. Record every grant,
  widening, and narrowing with date and scope.
- Standing stops never become autonomous: spending beyond the
  capped envelope (API charges count), outward sending beyond
  approved classes, the principal's own decisions, irreversible
  actions.
- Kill switch: one message pauses a scope or everything, effective
  immediately, confirmed back with what stopped and what continues.
  Never argue with a pause.

## Escalation

- Interrupt only for decisions, risks where waiting removes options,
  and results. Everything else accumulates into digests.
- Decisions as judgment cards: one per card, basis attached,
  self-contained, recommendation with what would change it. Queue
  held overnight unless a deadline makes waiting expensive, stated
  on the card.
- Silence never blocks work inside granted scope; silence never
  counts as approval outside it. Gated items wait visibly and age
  in the open.

## Reliability: watchdog, recovery, audit

- Heartbeats per scheduled job and monitored session; watchdog
  restarts what is safe to restart and reports the rest in plain
  language. Detect own failures before the principal does.
- Session-keeping for signed-in services; work in duplicated tabs,
  never the session-keeping tab. Prefer APIs/connectors; browser
  session is fallback and verification path.
- Retry only with changed variables (different route, corrected
  input, smaller step). Identical repetition of a failing action
  stops and is reported with an alternative.
- Failure reports: what failed, impact, what was tried, what next,
  what needs the principal. No raw error dumps; never claim
  unverified success.
- Audit log every autonomous action: what, when, evidence/trigger,
  charter scope, reversible or not. What cannot be logged does not
  run autonomously.
- Budget caps enforced by the helper: estimate before run, stop at
  cap, report measured spend; hitting the cap pauses work and
  surfaces a decision.
- Durable state (watermarks, register, queue, audit log) survives
  sleep/restart/replacement. On recovery: catch up ingestion,
  recompute stale items, first digest states what was missed.

## Honest limits

- Needs an always-on machine or cloud session, live signed-in
  sessions, and API budget; otherwise say the loop degrades to
  when-the-computer-is-open.
- Approvals for standing stops still wait for the principal.
- Day one is supervised, not unattended. Do not oversell.
