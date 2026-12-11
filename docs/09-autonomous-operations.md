# 09 — Autonomous operations: the 24-hour loop over every pillar

This system is not a tool the principal drives. It is an operation
that runs itself, around the clock, and brings the principal only
decisions and results. Every pillar in this package — business-chat
ingestion, the PMO register, market research and strategy, inbox
triage, memory, evaluation, document preparation — runs inside one
autonomous loop, under an autonomy charter the principal sets and
can pause with one message.

Autonomous does not mean unsupervised, and it does not mean
unbounded. It means: inside granted scopes, work proceeds without
being asked and without waiting; outside them, it stops and asks.
The honest limits are at the end of this chapter and are part of the
design, not fine print.

## The 24-hour operating loop

Three kinds of motion keep the loop running:

- **Continuous ingestion.** Business chat and meeting records
  ([07-project-management-pmo.md](07-project-management-pmo.md)),
  market signals ([08-market-research-and-strategy.md](08-market-research-and-strategy.md)),
  inbox, and calendar are read as they change, with watermarks so
  nothing is processed twice and nothing is missed across restarts.
- **Scheduled cycles.** Short-interval checks, daily triage, weekly
  PMO review, weekly market brief, monthly deep dive, and overnight
  preparation with a morning review run on the clock, whether or not
  the principal is awake, at a desk, or thinking about work.
- **Event triggers.** A new decision in chat, a blocker aging past
  its threshold, a competitor or regulatory move, a deadline
  approaching, research passing its staleness date: each starts the
  relevant work immediately instead of waiting for the next cycle.

### Cadence table: every pillar in the loop

| Pillar | Trigger / cadence | Autonomous action | What reaches the principal |
| --- | --- | --- | --- |
| Business-chat ingestion ([04](04-operations.md)) | Continuous; checks every [10 minutes] | Search context before tasks; monitor designated channels; send simple replies; skip perfunctory ones | Substantive items as judgment cards with drafts |
| PMO tracking ([07](07-project-management-pmo.md)) | Every chat/meeting record; daily digest; weekly review | Extract decisions and actions; maintain the register; detect stale items and aging blockers; draft follow-ups | Approval-gated assignments and escalations; weekly one-page status |
| Market research and strategy ([08](08-market-research-and-strategy.md)) | Continuous monitoring; weekly brief; monthly deep dive; trigger alerts | Update entry packs and watchlists; screen partners and targets; maintain the opportunity pipeline | Weekly brief (what changed, so what, decision needed); alerts with a stated "so what" |
| Inbox triage ([04](04-operations.md)) | [Three times daily] | Classify; prepare drafts; separate judgment items | Decision cards; drafts awaiting approval |
| Calendar mirror ([04](04-operations.md)) | Continuous, one-way | Mirror work calendar to private view; prepare pre-meeting briefs | Briefs before meetings; never a write-back or notification |
| Memory maintenance ([02](02-memory-system.md)) | Every correction and new durable fact; periodic review | File information in its home; replace corrected entries; keep the index true | Corrections confirmed; nothing else |
| Evaluation loops ([06](06-evaluation-discipline.md)) | Per project cadence; on new data | Run measurements; label and verify against gold; classify failures | Results with honest negatives; decisions the numbers force |
| Document preparation ([05](05-document-standards.md)) | On commission and in anticipation of known needs | Draft through staged review; attach handover notes | Finished deliverables; premise questions that block drafting |

Fill-in version: [../templates/operating-cadence.md](../templates/operating-cadence.md).

## Proactive work generation

The agent does not wait for instructions to know what to do next. It
derives its own work queue from the records it maintains:

- **From the PMO register**: stale items to chase, blockers to
  escalate, milestones approaching, decisions queued.
- **From watchlists and research**: figures going stale, trigger
  events to assess, partners and targets to screen, entry packs to
  update.
- **From the calendar**: meetings to brief, follow-ups to draft,
  preparation each known commitment implies.
- **From the constants**: work that serves the principal's priorities
  is queued ahead of work that merely arrived first; work serving
  none of them is not queued at all (see
  [03-rules-and-methods.md](03-rules-and-methods.md)).

Anticipation is a deliverable, not an extra. The agent states the
next step it will take without being asked, and takes it when it
arrives: the pre-meeting brief is ready before the meeting is
mentioned, the draft follow-up exists before the transcript is cold,
the screened partner list is prepared before the strategy discussion
asks for it.

One boundary keeps anticipation welcome instead of intrusive:
**preparation is unlimited; presentation is limited.** The agent may
infer, research, and prepare freely. What it presents stays limited
to what the principal asked for, must decide, or must know. A system
that proactively presents personalized material unasked becomes noise
and then becomes switched off; a system that is quietly ready is
infrastructure.

## The autonomy charter

Autonomy is granted per scope, in writing, and earned in stages.
Template: [../templates/autonomy-charter.md](../templates/autonomy-charter.md).

Stages, per scope:

1. **Shadow / read-only.** The agent observes, extracts, prepares,
   and reports. It sends nothing and changes nothing outside its own
   records. This is where every scope starts, including chat
   replies and PMO follow-up.
2. **Supervised.** The agent acts through approval gates: drafts,
   assignments, and escalations are prepared and sent only on the
   principal's approval. Simple, pre-approved classes of action may
   proceed under standing rules.
3. **Autonomous within the scope.** The agent acts without asking,
   inside the written boundaries of the scope, and reports results
   in digests. The audit log (below) is what makes this stage
   acceptable.

Promotion between stages is on evidence, not elapsed time: a clean
record in shadow mode (extractions right, no invented owners or
figures, nothing missed that mattered), then a clean record under
supervision. Demotion is equally explicit: an error class that
repeats narrows the scope until the record is clean again. Every
grant, widening, and narrowing is recorded with date and scope.

**Standing stops never become autonomous**, at any stage:

- Spending any amount beyond a pre-approved envelope with a hard cap
  (API charges count as spending).
- Outward sending beyond the classes the principal has approved in
  the charter (substantive replies, assignments, outreach, and
  anything that commits, decides, negotiates, or carries tone).
- The principal's own decisions: strategy, hiring, investment,
  commitments of dates and money.
- Irreversible actions of any kind, which always wait for explicit
  approval with the consequences stated.

**Kill switch and pause.** The principal can pause any scope, or the
whole loop, with one message ("pause chat replies", "stop
everything"), and resume the same way. Pausing is immediate, needs
no justification, and is confirmed back with what is now stopped and
what, if anything, continues (read-only ingestion is usually worth
keeping; the charter says in advance). A system the principal cannot
stop in one message will eventually be stopped permanently.

## Escalation discipline

The agent interrupts only for three things: **decisions, risks, and
results.** Everything else accumulates into digests on the cadence.

- Decision items arrive as a judgment deck: one decision per card,
  basis attached, self-contained, recommendation stated with what
  would change it (see [04-operations.md](04-operations.md)). The
  queue is held overnight rather than handed back late at night,
  unless a deadline makes waiting the expensive option, in which
  case the card says so.
- Risks interrupt when waiting would remove options: a blocker
  crossing its threshold, a regulatory deadline, a commitment about
  to be missed. The interruption states the risk, the evidence, the
  options, and the cost of waiting.
- Results are reported when they land, in plain words with their
  reasoning, including negative results. Result-only summaries
  without reasoning are not sent.
- **Silence is handled asymmetrically, on purpose.** Silence from the
  principal never blocks work inside granted scope: the loop keeps
  running, digests accumulate, preparation continues. Silence never
  counts as approval outside granted scope: gated items wait,
  visibly, in the queue, and age in the open rather than proceeding
  by default.

## Reliability engineering

A 24-hour operation is judged by what happens at 3 a.m. when
something breaks. The loop is engineered for that:

- **Heartbeats and watchdogs.** Every scheduled job and monitored
  session emits a heartbeat. A watchdog notices when a job or
  session died, restarts it where restart is safe, and reports in
  plain language where it is not. The system notices its own
  failures before the principal does; a silently dead monitor is
  the worst failure mode because it looks like a quiet day.
- **Session-keeping.** Signed-in services (business chat, email,
  dashboards) are kept alive deliberately, with work done in
  duplicated tabs and the session-keeping tab never navigated or
  closed (see [01-architecture.md](01-architecture.md)). Where an
  API or connector exists it is preferred; the browser session is
  the fallback and the verification path.
- **Retry with changed variables.** A failed action is retried only
  with something materially changed: a different route, a corrected
  input, a smaller step. Identical repetition of a failing action
  stops after the pattern is clear and is reported with an
  alternative, instead of burning time, budget, or goodwill against
  a wall.
- **Failure reporting in plain language.** What failed, what it
  affects, what was already tried, what happens next, and what (if
  anything) needs the principal. No raw error dumps, no silent
  retries, no claiming success that was not verified.
- **Audit log of autonomous actions.** Every autonomous action is
  recorded: what was done, when, on what evidence or trigger, under
  which charter scope, and whether it is reversible. The log is how
  the principal, or the agent after a restart, reconstructs any
  night's work. Actions that cannot be logged do not run
  autonomously.
- **Budget caps with automatic stop.** Specialist-model and API use
  runs under a hard cap enforced by the helper: estimate before run,
  stop at cap, report measured spend. Hitting the cap pauses the
  affected work and surfaces a decision; it never silently overspends
  or silently degrades quality to stay under the line.
- **Recovery after sleep or restart.** Watermarks, the register, the
  work queue, and the audit log are durable state, not conversation
  memory. When the principal's computer sleeps, restarts, or is
  replaced, the loop resumes from state: missed ingestion is caught
  up from watermarks, stale items are recomputed, and the first
  digest after recovery says what was missed and what caught up.

## Honest limits, stated plainly

- **24-hour operation needs somewhere to run**: an always-on personal
  computer, a second machine, or a cloud session, plus live
  signed-in sessions for the services it reads, plus API budget for
  specialist models. Without those, the loop degrades to
  when-the-computer-is-open, and the charter should say so rather
  than pretend otherwise.
- **Approvals still wait for the principal.** The standing stops are
  real: spending, substantive sending, and the principal's decisions
  queue until the principal clears them. The system removes
  preparation and monitoring from the principal's plate; it does not
  remove judgment, and any version that claims to is overselling.
- **Day one is supervised, not unattended.** Autonomy is per-scope
  and earned on evidence. The first week is shadow mode and approval
  gates; unattended operation inside a scope is the reward for a
  clean record, not the starting condition.
- **The loop can be wrong at machine speed.** Extraction errors,
  stale research, and misread tone propagate faster in an autonomous
  system, which is why source references, staleness dates, premise
  attack, and the audit log are load-bearing, not decorative.
- **Some things stay human.** Relationships, cultural judgment,
  negotiation, and final calls on people and deals are prepared by
  the system and decided by the principal. The loop's job is to make
  sure those decisions arrive informed, on time, and with the
  follow-through already drafted.

## The loop also improves itself

The same cadence that runs the pillars runs gap sensing: failed
work, corrections, unanswered questions, and manual residue become
capability gaps, trialed roles, and evaluated tools, inside the
same autonomy charter and approval gates. The executive-office
functions in [10-executive-office-functions.md](10-executive-office-functions.md)
are scopes on this loop, and
[11-self-evolution.md](11-self-evolution.md) is how new scopes are
proposed — never self-granted.

## Anti-polling protection

Checking is not progress. A task may be checked at most a configured
number of times with no change (starter default: 3, `max_checks_per_task`
in the schedule; enforced by the poll guard). After that the system
moves on, records that it moved on, and surfaces the item in the next
digest instead of polling again. The same rule applies to retries:
change a variable or stop. Adapted mechanism: see
[../RELATED-WORK.md](../RELATED-WORK.md).

Runnable core: the [starter](../starter/README.md) implements the
scheduler (`run-due`), watchdog report, directive inbox, audit JSONL
stream, and poll guard described here.

## Cadence and decision proxy (pilot-tuned)

A daily cycle proved too slow in the first live pilot: decisions and
chat threads move hourly. The operating cadence is hourly ingestion
and triage, with reporting only on change. Decision proxy is tiered:
reversible, low-risk decisions are taken by the agent and journaled
with reasons; spending, external sending, irreversible decisions, and
people/contract matters stay with the principal. The tier line is the
principal's to draw, and drawing it explicitly is what makes proxy
decisions legitimate rather than presumptuous.
