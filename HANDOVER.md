# Handover — what you get, what you must supply, first week

If someone hands you this repository, does it reproduce what the
original operator has been doing, and does it keep evolving on its
own? Short answer: **the vessel transfers; the lived operation does
not.** You get working code, the full design, templates, measured
examples, and anonymized pilot aggregates. You do not get the
original operator's register, memory, signed-in sessions, keys, or
judgment history — by design, because those are private. The system
evolves only if you wire the loops below and feed it real work;
cloning alone evolves nothing.

This file is the contract. [SETUP.md](SETUP.md) is the step-by-step
ramp, [START-HERE.md](START-HERE.md) the reading paths,
[SCORECARD.md](SCORECARD.md) the honest score.

## Fresh-clone simulation (measured 2026-12-12, v1.23.0)

A clean clone into an empty directory, Python 3.12, no keys, no
network, standard library only:

| Step | Command | Result | Time |
|---|---|---|---|
| Clone | `git clone <repo>` | 15 MB working tree | ~2.0 s |
| Health check | `cd starter && python3 -m chief --db fresh.db doctor` | 4 PASS (Python, writable register dir, schedule valid, integrity ok) | 0.17 s |
| Demo | `python3 -m chief demo` | Synthetic register, diagnosis, market brief, evolution review, board report | 0.19 s |
| First register item | `python3 -m chief --db fresh.db init` then `add action "First register item: confirm owner constants" --owner owner --due <date>` | `added #1` | 0.26 s total |
| Premise seeding | `premise-add <subject> <rule> --keywords <violation phrases>` ×2, `premise-list`, `premise-scan` | 2 premises recorded, scan clean | 0.35 s |
| Import | `import demo/meeting.md` | 8 extracted, 7 added, 2 needs-confirmation, 1 premise-rejected | 0.16 s |
| Schedule | `run-due --out out/` (built-in default) | 8 jobs ok on first run (chat-check, directive-inbox, hourly-triage, supervisor-review, daily-triage, weekly-pmo-review, weekly-market-brief, watchdog); weekly-evolution-review joins them from this release | 0.12 s |
| Dialectic run | `converse --topic "first-week ramp gaps" --rounds 2 --executor-family local-executor --judge-family local-judge --aggregate` | 11 turns, 15 thoughts, 9 of 12 roles spoke, dissent 4, stopped honestly: no external evidence | 0.16 s |
| Anonymized metrics | `metrics`, `thought-stats`, `converse --aggregate` | Counts/distributions only; no titles, names, or turn text | ~0.12 s each |
| Tests (subset) | `python3 -m unittest tests.test_chief tests.test_dialectic tests.test_thoughts` | 79 tests OK | 0.84 s |

Time from clone to first register item: **under 3 seconds of machine
time**. The real ramp cost is human: deciding constants, standing
stops, monitored spaces, and budgets (SETUP step 0), then a shadow
week. Anyone quoting "running in minutes" means the mechanics, not
the operation.

Two breakages the simulation found, both fixed or documented here:

1. The built-in default schedule silently lacked
   `weekly-evolution-review` (present in `starter/config/schedule.json`),
   so `run-due` without `--schedule` never ran the evolution review —
   the loop this system is named for. Fixed in code, with a test
   pinning default and config to the same job set.
2. Premise keywords are **violation phrases, not topic words**.
   Seeding a constants premise with keywords `revenue,transaction`
   made the gate reject a legitimate demo decision and label another
   item premise-violation. Seed keywords as phrases that appear in a
   violating decision ("spend without approval", "send externally"),
   never as subjects you merely care about.

## What transfers with the repository

- **Code**: the stdlib starter core (register, ingestion, premise
  gate, weighted label ledger, event ledger, thought ledger with hash
  chain, prediction + calibration, dialectic engine, 12 roles,
  decision-proxy tiers, provider router, adapters for webhook / file
  watch / Microsoft Graph / OpenAI-compatible LLM), deploy units
  (systemd, launchd, cron, Docker), and the training-pack builder.
- **Design**: 13 chapters under `docs/`, operating model, autonomy
  stages, standing stops, memory layering, PMO, market research,
  executive-office functions, self-evolution loop.
- **Templates**: memory files, autonomy charter, vision intake,
  diagnosis, board report, registers (`templates/`), plus `skills/`
  playbooks for the core agent.
- **Measured examples**: seven worked labs under `examples/` with
  honest numbers, including negative results.
- **Anonymized aggregates**: `PILOT-METRICS.md` counts and
  distributions from the original live pilot, `SCORECARD.md` with
  external scores, synthetic demo data, generated evaluation sets and
  their results under `starter/eval/`.
- **Premise templates, not premise content**: the shape of a premise
  (subject, rule, violation keywords) and the standing-stop defaults
  (spending, sending, irreversible, people/contract). The original
  operator's specific constants, dietary premises, platform bans, and
  personal rules are not in here; yours go in during setup.

## What does not transfer (and must not)

- **The private register**: items, decisions, corrections, thoughts,
  labels, and outcomes from the original operation. Your register
  starts empty; that emptiness is the honest starting state, and
  metrics will say "unmeasured" until you feed it.
- **Memory**: persona/profile/scene files with real content, people
  pages, decision history. Templates transfer; the lived record does
  not. The agent will not know you on day one.
- **Sessions**: signed-in Teams/Outlook/browser tabs, calendar
  mirrors, chat history access. You connect your own accounts, read-
  only first, under your own consent and policy.
- **Keys and budgets**: no API keys, no provider accounts, no spend
  authorization. Environment variables only (`CHIEF_LLM_*`,
  `CHIEF_GRAPH_TOKEN`, `CHIEF_WEBHOOK_TOKEN`); never commit them.
- **Human labels**: the original pilot's scarcest asset — owner
  corrections used as gold — stays private. Your gold set starts at
  zero and grows only from your own corrections and decisions. This
  is the binding constraint on proven accuracy; generated data does
  not substitute for it.
- **Earned autonomy**: shadow/supervised/autonomous stages are
  per-operator, per-scope. Nothing in the clone grants the agent
  permission to spend, send, or decide for you.

## What the operator must supply

1. **Constants and fences** (SETUP step 0): ordered priorities,
   standing stops, monitored spaces, budgets, kill switch. Without
   these the premise gate has nothing to guard.
2. **A core-agent harness**: persistent memory files, tools, browser
   with your sessions, scheduled jobs, delegation. The starter is
   the register and loops; the harness is the conversational agent
   that drives them.
3. **Chat/meeting ingestion**: an API/connector (Graph adapter
   included, read-only scopes) or disciplined file import. No
   ingestion, no PMO; the register only knows what reaches it.
4. **A scheduler**: systemd/launchd/cron/Docker units are included,
   but something always-on must run `run-due`. Evolution is scheduled
   work, not a property of the code.
5. **Model families for judging**: executor and premise judge must be
   different families or the dialectic engine refuses to run
   (anti-echo). Options in order of friction: measured no-account
   free routes in the provider router (synthetic data only — private
   data is refused on free routes), your own API keys via env vars,
   or a local model. Free tiers change weekly and prompts may be
   trained on; treat them as synthetic-only.
6. **Owner decisions**: the decision queue is yours. Proxy tiers can
   take reversible low-risk items after a shadow record (95%+
   agreement over 20 consecutive), but reserved matters wait for
   you, and an unanswered queue is the most common stall.
7. **Corrections**: every time the agent errs, log it
   (`correction-add`). Corrections are the gold labels, the
   supervisor's evidence, and the evolution loop's fuel.

## First-week ramp checklist

Day 0 (about an hour of decisions, minutes of mechanics):

- [ ] Clone, run `doctor`, `demo`, and the test subset above.
- [ ] Write constants, standing stops, monitored spaces, budgets,
      kill switch (SETUP step 0). Seed them as premises with
      violation-phrase keywords; verify `premise-scan` is clean and a
      deliberately violating decision is rejected.
- [ ] Create memory files from `templates/`; fill profile and
      charter; leave long-term memory near-empty.
- [ ] `init` your real register in a private location outside the
      repo; back it up. Add your first real items with owner + due +
      source, or mark them unmeasured honestly.

Days 1–2 (shadow mode, read-only):

- [ ] Connect email/calendar read-only; triage runs, nothing sends.
- [ ] Connect business chat or start file import; designate narrow
      monitored channels. Compare extracted register vs your own
      list daily; log every miss as a correction.
- [ ] Install the scheduler; verify `run-due` fires and the watchdog
      notices a deliberately stopped job.
- [ ] Run one `converse` on a real open gap with different-family
      judge; confirm it stops honestly without external evidence.

Days 3–5 (earn trust, measure):

- [ ] Fill missing owner/due/source fields; watch the unmeasured
      count fall. Unmeasured is not healthy.
- [ ] Rank the decision queue (`queue-rank`); clear the top items
      yourself. Record proxy proposals in shadow mode only.
- [ ] Label a small human gold set from your corrections; measure
      extraction precision/recall on your real chat, not synthetic
      sets. Expect it to be worse than the published synthetic
      numbers; that gap is your real starting point.
- [ ] Start prediction logging before outcomes are known; do not
      tune weights until 30+ outcomes with both late and on-time
      classes exist.

Days 6–7 (first evolution cycle):

- [ ] Weekly evolution review: gaps, corrections, label distribution
      (execution / verification / premise-check should all be
      non-zero), data-quality pass (duplicates, skew, missingness).
- [ ] Run one competition: duplicate proposal from a different model
      family, judged on frozen holdout evidence; merge the winner,
      record why.
- [ ] Publish your own anonymized aggregates (counts only) if you
      share progress; run an anonymization grep before anything
      leaves the machine.
- [ ] Decide, per scope, what promotes from shadow to supervised.
      Nothing promotes on vibes; promotion needs the shadow record.

## Evolution loop requirements (non-negotiable)

The system keeps evolving only while all of these hold:

1. **Real work flows in** — chat, meetings, decisions, outcomes.
   Synthetic generation alone teaches the generator's distribution.
2. **Thoughts are recorded at thought level** — premise, option,
   evidence, counterargument, decision, uncertainty — labeled and
   weighted, with outcomes updating weights. Article-level summaries
   do not compound.
3. **A supervisor with third-person distance** reviews on cadence,
   praises with evidence, logs corrections, and never certifies its
   own fixes without verification.
4. **Competition on evidence**: duplicate proposals from independent
   families, frozen holdouts nobody tunes on, win = interval above
   margin, safety vetoes absolute.
5. **Premise attack before conclusion**: every premise listed,
   counterargued, fate stated (survived / fallen / undecided).
6. **Calibration honesty**: predictions logged before outcomes,
   scored by a tracker separate from the predictor, synthetic
   backtests isolated from operational weights.
7. **Standing stops never evolve away**: intelligence may grow;
   authority grows only by owner grant, per scope, revocable.

If any loop stops — ingestion, scheduling, corrections, decisions —
the honest state is "vessel intact, operation stalled", and the
metrics will show it: stale decision queue, unmeasured fields,
label skew, calibration unresolved. That visibility is the point.
