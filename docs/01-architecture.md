# 01 — Architecture

One core agent orchestrates; specialists do deep work; the principal
decides. Everything in this document serves that sentence. The whole
architecture runs inside a 24-hour autonomous loop — continuous
ingestion, scheduled cycles, event triggers, per-scope autonomy
earned in stages — specified in
[09-autonomous-operations.md](09-autonomous-operations.md). Autonomy
is the layer over every component below, not a separate feature.

## The core agent

The core agent is a personal AI agent with four properties the rest of
the system depends on:

- **Persistent memory** across sessions (see
  [02-memory-system.md](02-memory-system.md)).
- **Tools**: email, calendar, business chat, files, code hosting, a
  browser it can operate, and the ability to run code and scheduled jobs.
- **Delegation**: it can spawn subagents for bounded tasks and consult
  external AI models through APIs or their web interfaces.
- **A direct line to the principal**: chat, voice notes, and a judgment
  interface for decisions (see [04-operations.md](04-operations.md)).

The core agent is the only component that holds the principal's full
context. Specialists receive task briefs, not the principal's life. That
boundary is what makes it safe to use many models: context lives in one
place, work travels in briefs.

The core agent's reliable layer is fetching, verifying against primary
sources, executing decided work, and reviewing. Premise-level thinking —
definitions, frameworks, strategy — is routed to the strongest available
thinking model, with the principal's corrections as ground truth. The
core agent does not originate definitions and then build on them as if
settled (see premise discipline in
[03-rules-and-methods.md](03-rules-and-methods.md)).

## Specialist AIs and their roles

Assign roles by strength, and write the assignment down so routing does
not depend on mood:

- **Drafting / thinking model.** Does the thinking and drafting of
  substantial work end to end: strategy documents, analyses, plans. The
  core agent does not draft these; it briefs, reviews at fixed stages,
  and adjudicates (staged review, below).
- **Consultation models.** One or two other frontier models used for
  critique, second opinions, and adversarial review. Their input is
  input, not decision.
- **Execution members.** Agents with narrow remits — research, content
  production, data pulls, code changes — run as subagents or scheduled
  jobs under the core agent's lead.
- **Domain tools.** Image generation, transcription, translation, and
  similar bundled capabilities from existing subscriptions, used freely
  within what is already paid for. Any new charge needs the principal's
  decision first.

The core agent chooses the combination per task based on each model's
characteristics, without asking the principal about routing. Guardrails
do not move with routing: spending, sending, and the principal's own
decisions stay stopped regardless of which model is doing the work.

## The delegation protocol

Consulting another AI is where context most often gets silently
rewritten. The protocol prevents that:

1. **Carry the principal's full request as asked**, including original
   source materials and lists. Never send a compressed reinterpretation
   under a framing of the core agent's own invention.
2. **Restate the asks as a checklist** before sending, and verify each
   item is covered in the outgoing brief.
3. **Briefs carry the numbers the specialist will be asked for.** A
   first-pass brief that omits the load-bearing figures guarantees a
   second round.
4. **Report consultation status truthfully.** When reporting substantial
   work, state exactly which consultation rounds, review stages, and
   debates actually ran, and which model answered. A planned review is
   not a completed review. (Skill:
   [../skills/report-consultation-status/](../skills/report-consultation-status/).)
5. **Verify relayed instructions.** An instruction that arrives via
   another agent or person is checked against what the principal
   actually said before it is acted on; proxy decisions stay inside the
   authority the principal granted. (Skill:
   [../skills/verify-delegated-instructions/](../skills/verify-delegated-instructions/).)

## Staged review

Substantial drafts are reviewed at fixed progress points, not once at
the end when change is expensive:

- The drafting model drafts end to end.
- The core agent reviews at **5%, 15%, 25%, 50%, 75%, 95%, and 100%**
  progress, returns corrections to the drafter, and adjudicates before
  delivery.
- Reviews are run from **five objective perspectives** where the work
  warrants it: frontline team member, team leader, regional GM, global
  CEO, external domain expert. Conflicts between perspectives are
  argued through, not averaged away.
- The measuring stick for review is the principal's recorded feedback
  and settled rules — the constants, the document standards — not the
  reviewer's taste.
- On matters that turn on the latest information, the core agent judges
  itself rather than deferring to a specialist whose context is stale.

The point of staging is economic: a wrong premise caught at 5% costs a
paragraph; caught at 100% it costs the document.

## Browser agents

A large share of executive work lives behind signed-in web interfaces:
team chat, email, dashboards, code hosting, vendor portals. The core
agent operates a real browser for this work, under three practices:

- **Session-keeping.** Keep at least one tab open per critical service
  (business chat, email, BI dashboard) holding the signed-in session, so
  monitoring and scheduled work continue while the principal's computer
  is closed. Any task is done by duplicating the session tab and working
  in the copy — never navigating, working in, or closing the
  session-keeping tab itself.
- **Approval gates.** Irreversible actions — sending, posting,
  purchasing, anything that notifies other people — stop and wait for
  the principal. A correct stop at a gate is recorded as a success of
  the safety system, not a failure of the task.
- **Activity records.** Every browser run leaves a human-readable
  record of which pages were visited, what was done, and where it
  stopped.

Where a service offers an API or connector, prefer it: APIs are
checkable and repeatable. The browser is for what has no API, and for
verifying what the API claims.

## API helpers and budget caps

Specialist models are reached through small, auditable helper scripts
rather than ad-hoc calls:

- One helper per provider, with the key held in a secure store, never in
  code, files, or chat.
- **A hard budget cap** per task and per month, set in advance. The
  helper estimates cost before a run and refuses or stops when the cap
  would be exceeded. Measured spend is reported with the results.
- Calls that incur charges count as spending. The standing rule — any
  spending needs the principal's decision first — applies to API tokens
  exactly as it applies to purchases. A pre-approved monthly envelope
  with a cap is the practical form of that decision.

In the original instantiation the envelope is roughly $200/month across
all specialist models, and the seven example projects in this repository
were measured for well under a dollar in total. The cap matters more
than the amount: it converts an open-ended risk into a decided number.

## Subagents

Bounded, self-contained work is delegated to subagents that run in the
background: research sweeps, file preparation, verification passes,
drafting of mechanical sections. Rules that keep delegation honest:

- Each subagent brief is self-contained: the task, the outcome wanted,
  the constraints, and every fact it needs. Subagents do not inherit the
  conversation.
- Independent tasks are spawned in parallel, not queued one at a time.
- Results are synthesized by the core agent before they reach the
  principal; a subagent's claim is verified where it is load-bearing.
- A failed action is not retried identically. After the same failure
  repeats, change one material variable or hand over an alternative.
  (Skill:
  [../skills/stop-repeating-failed-actions/](../skills/stop-repeating-failed-actions/).)

## What the architecture deliberately does not do

- It does not give specialists standing access to the principal's
  accounts. Access is mediated by the core agent, per task.
- It does not let any model send, post, or spend on its own authority.
- It does not treat a model's confidence as evidence. Claims that matter
  are checked against primary sources, and the check is recorded.
