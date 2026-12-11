# Setup — replicating the system

Ordered steps. Each step ends in a state you can verify before moving
on. Total principal time: a few hours spread over the first week, most
of it deciding scope and rules, not configuring software.

## Fast path (10 minutes, before the full ramp)

Run the runnable core first; it is the register the ramp below refers
to, and the demo proves the mechanics on synthetic data:

```bash
cd starter
python3 -m chief demo
python3 -m chief doctor
python3 -m chief --db chief.db import demo/meeting.md
python3 -m chief --db chief.db priorities
```

Then continue with step 0. Boot sequence and decision checklist:
[START-HERE.md](START-HERE.md).

## Company deployment: vision intake and diagnosis first

If this is a company deployment (not only a personal chief of staff),
start here before step 0: record the vision
([templates/vision-intake.md](templates/vision-intake.md);
`python3 -m chief vision-set`), then diagnose before acting
([templates/situation-diagnosis.md](templates/situation-diagnosis.md);
`diagnose-add` with evidence per score, unknowns unscored), then the
blueprint ([templates/company-blueprint.md](templates/company-blueprint.md)).
Design: [docs/12-autonomous-company.md](docs/12-autonomous-company.md).
The owner remains legally responsible; reserved matters and the
autonomy ramp below still govern everything.

## 0. Decide the fences first (30 minutes, before any tool)

Write down, in your own words:

- Your constants: the tiny set of priorities, in order, that govern
  judgment (see [docs/03-rules-and-methods.md](docs/03-rules-and-methods.md)).
- The standing stops you want: spending, sending, and your own
  decisions are the defaults. Add any scope that is off-limits entirely
  (for example, a platform where the agent must never post or notify
  anyone).
- Your monthly API budget envelope and hard cap.
- Which chat spaces, inboxes, and calendars are in scope, and which are
  not.
- Your autonomy charter (template in [templates/](templates/)): the
  scopes of autonomy, the stage each starts at (shadow/read-only is
  the default for everything), the standing stops that never become
  autonomous, escalation rules, budget caps, and the kill-switch
  phrases that pause a scope or stop everything in one message.
- Which markets and countries are in scope for research, including
  any country you are entering, transferring to, or adding to your
  coverage, and how much you already know about each (assume the
  system must work from zero knowledge).

These decisions become standing instructions. Everything else in setup
is mechanics.

## 1. Choose and install the core agent

Pick a personal AI agent product (harness) that provides: persistent
memory files you control, tool access (email, calendar, chat, files,
code hosting), a browser it can operate with your signed-in sessions,
scheduled jobs, subagents or delegation, and API access to specialist
models. Install it on a personal computer that can stay on; scheduled
operations and chat monitoring depend on it.

Verify: you can hold a conversation, the agent can read and write files
in its workspace, and it can run a scheduled job.

## 2. Create the memory files from templates

Copy [templates/](templates/) into the agent's home and fill in the
bracketed parts:

- `SOUL.md` — the agent's persona and tone.
- `USER.md` — who you are: name, role, timezone, durable preferences.
- `MEMORY.md` — super-important items plus the scene index. Start
  almost empty; it earns entries.
- `AGENTS.md` — operating rules. The template is ready to adopt; adjust
  the constants and stops to your step-0 decisions.
- `memory/scenes/` — one scene file per recurring context, starting
  with work methods and operations. An example is included.

Verify: ask the agent a question whose answer is in `USER.md` and one
whose answer is in a scene file. It should answer from the record and
cite where it read it.

## 3. Connect email and calendar (read-only first)

- Connect email with read access. Set triage to run three times daily,
  read-only: classification, drafts prepared, judgment items separated.
  Nothing sends.
- Set up the one-way calendar mirror from work to private calendar.
  Confirm it never writes back and never notifies anyone.

Verify: one triage run produces a correct classification of a day's
mail, and the mirror shows today's meetings without creating events.

## 4. Connect business chat and designate monitored channels

This is the highest-leverage step; do it deliberately.

- Connect the business chat (Microsoft Teams assumed in
  [docs/07-project-management-pmo.md](docs/07-project-management-pmo.md);
  the design maps to Slack or similar). Prefer an API/connector for
  reading; establish the session-keeping browser tab as fallback so
  monitoring continues while your computer is closed.
- Designate monitored channels and group chats. Start narrow: the
  channels where decisions and requests actually happen. DMs are
  designated explicitly, never by default.
- Set the checking cadence (every ten minutes is a good default) and
  the reply rules: simple replies may be sent for you, perfunctory
  replies are skipped, substantive replies are escalated as judgment
  items with drafts.

Verify: ask the agent what was decided in a monitored channel yesterday.
It should answer from chat history with sources, without you pointing
it at the thread.

## 5. Stand up the PMO register in shadow mode

- Enable meeting transcription where policy and consent allow; where
  they do not, agree what notes the agent works from instead.
- Choose where the register lives (a spreadsheet or structured file the
  agent maintains; templates in [templates/](templates/)). One register,
  single source of truth.
- Set approval rules for sending: assignments, deadline changes, and
  escalations need your approval; acknowledgements follow the standing
  rule.
- **Run the first week in shadow mode**: extraction and tracking only,
  nothing sent. Compare the register against your own list daily;
  correct extraction rules where it errs.
- After the shadow week: enable gentle reminders, then drafted
  assignments through the approval gate.

Verify: at the end of the shadow week, the register contains every
action you know about, no invented owners or dates, and a source link
on every item.

## 6. Stand up market research and strategy

Designed for a principal who may know nothing about the market and
may come from a different country (see
[docs/08-market-research-and-strategy.md](docs/08-market-research-and-strategy.md)):

- Define the markets and countries in scope, and the sectors,
  competitors, customers, and channels to monitor in each.
- Build the zero-knowledge entry pack per market from the template in
  [templates/](templates/): how the market works, value chain, key
  players with scale, regulation that binds, norms without
  stereotypes, glossary, who to meet in what order, ranked unknowns.
  Local-language sources are read directly, not only
  English-language coverage.
- If a transfer or entry is live, build the country-transfer pack
  (what transfers, what does not, what is dangerous to assume, each
  with a test) and set the first 30/60/90 research and relationship
  plan before arrival where possible.
- Set watchlists for companies, partners, and targets, each entry
  with its reason, the event that would matter, and a review date.
  Set the brief cadence: weekly market brief, monthly deep dive,
  trigger alerts.
- Write the partnership screening criteria and the investment
  thesis template before any names are discussed, including
  walk-away conditions. The agent prepares and tracks; decisions and
  professional advice stay with you and qualified advisors.
- Start research in shadow mode like everything else: briefs are
  produced and checked for source discipline (every figure sourced,
  dated, scaled; estimates labeled; unknowns stated) before they
  feed decisions.

Verify: pick any figure in the first weekly brief. It traces to a
primary source with a date, or it is labeled an estimate with its
basis. The unknowns list is explicit and ranked.

## 7. Set the first scheduled jobs

- Inbox triage, three times daily.
- Chat monitoring checks on the cadence from step 4.
- Daily PMO triage digest (new items, stale items, aging blockers,
  decisions needed).
- Overnight work window plus morning review.
- Weekly PMO status pack and weekly market brief; monthly deep dive.
- Watchdog heartbeat checks on every job and monitored session, so
  the system notices a dead job or session and restarts or reports
  it before you do.

Verify: each job's first run is reviewed by you before it becomes
routine. Scheduled does not mean unsupervised; it means supervised by
exception.

## 8. Add specialist AIs

- Connect a drafting/thinking model via API with your budget cap
  enforced by the helper (estimate before run, stop at cap, report
  measured spend).
- Add one or two consultation models for critique and second opinions.
- Write the role assignment into `AGENTS.md`: who drafts, who reviews,
  who executes, and the staged-review points (5/15/25/50/75/95/100%).
- Install the skills from [skills/](skills/) into the agent's skill
  directory: preflight spec, consultation-status reporting,
  stop-repeating-failed-actions, verify-delegated-instructions,
  classify-deliverable, PMO tracking, market research and strategy,
  autonomous operations, executive office, and self-evolution.

Verify: commission one substantial document end to end. The drafter
drafts, the core agent reviews at the stages, and the delivery arrives
with handover notes and a truthful account of which reviews actually
ran.

## 9. Turn on the judgment deck

Route every decision item — from triage, chat monitoring, the PMO
register, market research, and specialist work — into one deck of approve/pass cards,
each with its basis attached. Set the rule that the queue is held
overnight and cleared in the morning review.

Verify: a day's decisions fit on cards you can clear in minutes, and
nothing substantive was decided without you.

## 10. Run the autonomy ramp

The end state is a 24-hour autonomous operation inside granted
scopes (see [docs/09-autonomous-operations.md](docs/09-autonomous-operations.md)).
It is reached in stages, per scope, on evidence:

- **Stage 1, shadow/read-only (week one).** Every scope observes,
  extracts, prepares, and reports; nothing sends and nothing changes
  outside the agent's own records. Compare outputs against your own
  list and knowledge daily.
- **Stage 2, supervised.** Actions run through approval gates.
  Enable schedules and event triggers in this stage, one pillar at a
  time, reviewing each job's first runs. Set budget caps with
  automatic stop before any specialist-model use scales up.
- **Stage 3, autonomous within scope.** Scopes with a clean record
  act without asking, inside the charter boundaries, reporting in
  digests with a full audit log. Standing stops never enter this
  stage: spending beyond the capped envelope, substantive outward
  sending, your own decisions, irreversible actions.
- **Test the kill switch** before you need it: pause one scope in
  one message, confirm what stopped, resume it. Then stop
  everything and resume. A pause that has never been tested is a
  hope, not a control.
- **Test recovery**: let the machine sleep or restart, and confirm
  the loop resumes from watermarks and state, catches up ingestion,
  and reports what was missed.

Verify: by the end of the ramp the system runs its cycles unattended
inside granted scopes, interrupts only for decisions, risks, and
results, and every autonomous action is in the audit log with its
evidence.

## 11. Enable executive-office functions, in demand order

Beyond the core pillars, the office functions in
[docs/10-executive-office-functions.md](docs/10-executive-office-functions.md)
(people, finance, legal/compliance/risk, communications,
product/data/technology, revenue operations, negotiation and
decision support, expert network, personal office, security/access)
are enabled one at a time, in the order your week demands:

- Pick the first two or three by where your manual hours actually
  go. For each, write its scope into the autonomy charter: what it
  does autonomously, what it prepares, what it never does, its
  cadence. Preparation-only functions (people decisions, money
  approvals, legal judgment, external statements, crisis response)
  are marked as such permanently.
- Grant data access per function, narrowly: finance sees budget
  data, legal triage sees contracts, neither sees the other's
  records by default. Record every grant in the permission
  inventory.
- Start each function in shadow mode and compare against your own
  handling, exactly as with the PMO register. Promote on evidence.
- Open the decision log
  ([templates/decision-log.md](templates/decision-log.md)) with
  your live decisions, premises, and review dates, so decision
  support starts from the real record.

Verify: each enabled function produces preparation you would
actually use, nothing sends or commits without approval, and the
permission inventory matches reality.

## 12. Start the self-evolution loop

From day one, not after the system settles (see
[docs/11-self-evolution.md](docs/11-self-evolution.md)):

- Open the capability gap log
  ([templates/capability-gap-log.md](templates/capability-gap-log.md))
  on day one. Seed it with the work you still do manually and the
  questions the system already cannot answer.
- Schedule the weekly gap review inside the weekly review, the
  monthly capability review, and the quarterly operating-model
  review. Put the evolution metrics (hours returned, correction
  rate, backlog burn-down) into the weekly review from the first
  week, even when the numbers are small.
- Set the approval gate for self-changes in the autonomy charter:
  sandbox builds and skill/template/memory updates under version
  control may proceed autonomously with changelog and rollback;
  rule, charter, scope, access, budget, and autonomy changes arrive
  as decision cards with diffs and are never self-applied.
- Agree the correction rule: every correction you give becomes a
  proposed rule/memory/skill change applied once, so you never
  give the same correction twice.

Verify: the first weekly review contains a gap log with evidence,
at least one correction converted into a landed change, and zero
self-granted permissions.

## First-week checklist

- [ ] Constants, stops, budget cap, and scope written down (step 0)
- [ ] Autonomy charter written: scopes, starting stages, standing stops, escalation rules, kill-switch phrases (step 0)
- [ ] Core agent installed on an always-on machine; memory files filled in
- [ ] Email triage running read-only, three times daily
- [ ] Calendar mirror live, verified one-way
- [ ] Business chat connected; monitored channels designated; session-keeping tab established
- [ ] Chat reply rules set (simple / skip / escalate)
- [ ] Meeting transcription enabled where policy allows
- [ ] PMO register created; shadow mode running; daily comparison against your own list
- [ ] Scheduled jobs set: triage, chat checks, daily digest, overnight work, morning review, weekly status
- [ ] Specialist models connected with budget caps; role assignment written
- [ ] Skills installed
- [ ] One substantial document produced through staged review, with handover notes
- [ ] Markets/countries in scope defined; entry pack built per market; watchlists and brief cadence set (step 6)
- [ ] Partnership criteria and investment thesis template written before names discussed (step 6)
- [ ] If a transfer/entry is live: transfer pack and 30/60/90 plan set (step 6)
- [ ] Judgment deck receiving all decision items; first morning review cleared
- [ ] Kill switch tested: pause a scope, stop everything, resume (step 10)
- [ ] Recovery tested after sleep/restart; catch-up digest reviewed (step 10)
- [ ] End of week: decide what widens (reminders on, assignments through the gate) and what stays read-only
- [ ] System running its cycles unattended inside granted scopes; interrupts only for decisions, risks, and results
- [ ] First executive-office functions chosen by manual hours; scopes and preparation-only lines written into the charter (step 11)
- [ ] Permission inventory started; data access granted per function, narrowly (step 11)
- [ ] Decision log opened with live decisions, premises, review dates (step 11)
- [ ] Capability gap log open from day one; weekly gap review scheduled (step 12)
- [ ] Approval gate for self-changes set; correction rule agreed (step 12)

## Widening autonomy afterwards

Autonomy is earned per scope, on evidence. Widen where the record is
clean; keep read-only where it is not. Every widening is your decision,
recorded with its date and scope, so it can be narrowed again just as
explicitly.

## Running on an agent platform

If you already run an agent platform or harness (triggers, webhooks,
connectors, sandboxed execution), this package is the operating
design to run on it, not a competitor to it. The harness must
provide, generically:

- **Triggers with code-level filtering** before any model call
  (schedule, webhook, file arrival), so cost and noise stay bounded.
- **Outcome definitions with a separate verifier**: the agent that
  produces work is not the agent that certifies it.
- **A durable register** (the starter SQLite file, or the platform's
  equivalent) with exactly-once ingestion and an audit log.
- **Approval gates** for spending, substantive sending, and
  irreversible actions; the platform must be able to stop and wait.
- **Per-role budgets and a cost ledger**, with hard caps.
- **Credential isolation**: tokens in the platform vault or
  environment, never in prompts, files, or this repository.

Without a platform, the starter plus `starter/deploy/` (systemd,
launchd, cron, or Docker) covers the same loop at personal scale.
