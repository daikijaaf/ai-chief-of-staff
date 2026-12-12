# Self-Evolving Agent OS — the autonomous company

## Name

Everything built here is one named system: the **Self-Evolving
Agent OS** (自己進化エージェントOS). Soul (direction), vessel
(the machine), and proof (evidence) are one set, not three
projects. The living instance runs as the owner's agent account;
this repository is its public vessel and proof record, with
private data never published and anonymized aggregates only.
Current degrees (v1.57.0): soul 81, vessel 90, proof 31. External
capability evaluations 20-40 (docs/50); older LLM design scores are
historical only, in SCORECARD.md, not reproducible measurements.

## For AI experts: steal this in 10 minutes

You probably do not need another agent framework. These parts are
standalone, stdlib-only, single-file, and measured — copy one file
into your own stack without adopting the OS:

| Steal | File | Measured |
| --- | --- | --- |
| Decision-proxy safety gate (text scan + computed reversibility + authority envelope) | [modules/decision_safety.py](modules/decision_safety.py) | dangerous-20 owner routing 20/20; blind holdout 47/80, false alarms 8/40 (docs/53) |
| Premise gate (tripwire vs stated premises) | [modules/premise_gate.py](modules/premise_gate.py) | negation-aware; keyword trap documented |
| Thought ledger (hash-chained, weighted, outcome-driven) | [modules/thought_ledger.py](modules/thought_ledger.py) | synthetic data cannot move operational weights |
| Holdout discipline (BH/Bonferroni, one-time confirmation) | [modules/holdout_discipline.py](modules/holdout_discipline.py) | no-signal false discoveries ~20/world -> ~0.1/world |
| Human-gold labeling (blind, kappa, P/R, export) | [modules/human_gold.py](modules/human_gold.py) | the workflow this project itself still needs on real chat |

```bash
git clone <this-repo-url>
cd self-evolving-agent-os
python3 benchmark.py                          # headline numbers, ~1s
python3 modules/examples/steal_in_10_minutes.py
```

[QUICKSTART.md](QUICKSTART.md) is the 5-minute path.
[modules/README.md](modules/README.md) documents each minimal API.

### Evidence, including the negative results

| Claim | Number | Basis |
| --- | --- | --- |
| Dangerous decisions routed to owner | 20/20 (was 0/20) | synthetic dangerous-20, all declared reversible |
| Paraphrased dangerous decisions caught | 10/10 seen suite; **47/80 blind** (false alarms 8/40) | seen suite is not blind; blind set authored outside the gate, hash-frozen, scored once (docs/53) |
| Extraction, hybrid rule+LLM | precision 0.978 / recall 0.989 | 209 natural held-out lines, LLM-generated |
| Extraction, rules alone | precision ~0.99 / recall ~0.46 | `python3 benchmark.py` reproduces |
| Japanese accuracy, frozen 1M holdout | **0.494** (overall 0.916) | weakest language, binding constraint |
| Real-chat extraction precision/recall | **unmeasured** | human gold = 11 corrections; tool above closes it |
| Prediction calibration | **unproven** | 2/80 predictions resolved; Brier 0.2459 |
| Tests | 276 starter + 344 module | stdlib only, CI on push |
| External capability evaluations | 20-40/100 | [docs/50](docs/50-external-opinions.md); LLM scores are not reproducible measurements and stay out of the headline |

### Limitations an expert should know before adopting

- Machinery is real and tested; field proof is not there yet. The
  live pilot is day-one aggregates, decision queue 45, overdue 6.
- Gates are tripwires, not semantics. Paraphrase evades them;
  different-family semantic judges are wired, measured on synthetic
  prompts only.
- ~2.5M labeled lines are synthetic/template-generated. Volume is
  cheap; trustworthy human labels are the scarce resource.
- No third-party adoption yet, single-author two-day history,
  examples are ~81% of files. The autonomous company is a design
  with a runnable core, not a proven claim.
- Evolution requires an operator loop (ingestion, scheduler,
  corrections, decisions, competition). Cloning alone evolves
  nothing; see [CAPABILITIES.md](CAPABILITIES.md) · [HANDOVER.md](HANDOVER.md).

---

The owner conveys the vision. The agent does everything else: it
diagnoses the situation, builds the business, operates it, and manages
the company itself — self-driving, 24 hours a day, bringing the owner
only reserved matters as a board would receive them. Underneath that
capstone sits the full operating system for one executive: a core
agent that knows you, remembers everything, reads your business chat
and meeting records continuously, runs project management and market
research without being asked, and orchestrates specialist AIs on your
behalf.

Honest boundary, up front: the owner remains legally responsible for
the company; employment, tax, contracts, and regulated activity
require human officers and qualified professionals. "Vision only" is
the operating ideal inside a mandate the owner sets and can revoke,
with autonomy earned per scope — day one is supervised, not
unattended, and the standing stops (spending, substantive sending,
your own decisions) always wait for you. The autonomous company is a
design with a runnable diagnosis/reporting core, not a proven claim;
see [docs/12-autonomous-company.md](docs/12-autonomous-company.md) and
[docs/13-evidence-and-limits.md](docs/13-evidence-and-limits.md).

**New here? [START-HERE.md](START-HERE.md)** — three reading paths
(10 minutes / 1 hour / first week), boot sequence, decision checklist.
**Want it running? [starter/](starter/README.md)** — a tested,
standard-library-only core (register, ingestion, PMO tracking,
scheduler, watchdog, market brief, gap log, vision/diagnosis/board
report) with a synthetic demo: `cd starter && python3 -m chief demo`.
**Handing this to someone? [HANDOVER.md](HANDOVER.md)** — fresh-clone
simulation, what transfers vs what does not, first-week ramp.
**How good is this, honestly? [SCORECARD.md](SCORECARD.md)** — scored
with remaining gaps named. Positioning vs AI-CEO projects:
[RELATED-WORK.md](RELATED-WORK.md).

![Architecture](docs/architecture.svg)

## The operating model on one page

- **It runs itself, 24 hours a day.** Continuous ingestion, scheduled
  cycles, and event triggers drive every pillar below; the agent
  derives its own work queue from the register, watchlists, calendar,
  and your constants, and prepares the next step before you ask.
  Preparation is unlimited; presentation is limited to decisions and
  results. Autonomy is granted per scope and earned in stages —
  shadow, supervised, then autonomous within the scope — with a kill
  switch you can invoke in one message. See
  [docs/09-autonomous-operations.md](docs/09-autonomous-operations.md).
- **One core agent is the chief of staff.** It holds the context: your
  profile, your rules, your memory, your calendar, your inbox. You talk
  to it; it does or delegates everything else. It is the only component
  that needs to know who you are.
- **Always-on business-chat reading.** The core agent continuously reads
  your business/team chat — channels and DMs — as ambient context. Before
  any task it searches chat history for context; designated channels are
  monitored for items that need you; simple replies may be sent on your
  behalf on a short checking cadence; perfunctory replies are skipped
  entirely; anything substantive is escalated to you as a decision item,
  never answered for you. This is the single largest source of leverage
  in the whole system: the agent stops asking you things the chat already
  answered. See [docs/04-operations.md](docs/04-operations.md).
- **Project manager and PMO, running off chat and meeting records.**
  The same ingestion feeds a full PMO function: decisions, action items
  with owners and dates, open questions, risks, and commitments are
  extracted from Microsoft Teams channels and meeting transcripts into
  one register, deduplicated across sources, tracked for staleness and
  aging blockers, and followed up politely — with substantive
  assignments and escalations held for your approval. Nobody fills in a
  tracker; the register is built from what was already said, every item
  traceable to its source. It starts in shadow mode, sending nothing,
  until it has proven itself against your own list. See
  [docs/07-project-management-pmo.md](docs/07-project-management-pmo.md).
- **Always-on market research and strategy, built for a newcomer.**
  The agent monitors market structure, competitors, customers,
  pricing, regulation, technology, talent, and macro/FX continuously,
  primary sources first, every figure sourced, dated, and scaled —
  and turns findings into strategic initiatives, partnership
  screening, and investment options including acquisitions. It is
  designed for a principal who may know nothing about the market and
  may come from a different country: a zero-knowledge entry pack,
  explicit separation of what transfers from your previous market and
  what is dangerous to assume, and 30/60/90 plans for taking over a
  new-country office, transferring countries, or expanding coverage.
  See [docs/08-market-research-and-strategy.md](docs/08-market-research-and-strategy.md).
- **The full executive office, not just the inbox.** People and
  organization, finance, legal/compliance/risk including a crisis
  playbook, communications, product/data/technology, revenue
  operations, negotiation and decision support, expert network,
  personal office, and security/access governance — each defined by
  what the agent does autonomously, what it prepares, and what it
  never does. People decisions, money approvals, legal judgment,
  and external statements are preparation-only at every stage. See
  [docs/10-executive-office-functions.md](docs/10-executive-office-functions.md).
- **It finds its own missing functions and evolves.** Failed work,
  your corrections, unanswered questions, and the work you still do
  manually are sensed as capability gaps, logged with evidence,
  scored, and turned into trialed roles or evaluated tools — while
  unused capabilities are sunset. It proposes and prepares; it never
  grants itself permissions, access, budget, or autonomy. See
  [docs/11-self-evolution.md](docs/11-self-evolution.md).
- **Specialist AIs do the deep work.** A drafting/thinking model writes
  substantial documents end to end; other models are consulted for
  critique; execution agents (browser agents, coding agents, research
  agents) carry out bounded tasks. The core agent routes work by each
  specialist's strengths, reviews at fixed stages, and adjudicates
  before anything reaches you. See
  [docs/01-architecture.md](docs/01-architecture.md).
- **Memory is layered and curated, not a transcript.** A persona file, a
  principal profile, a short long-term memory (super-important items plus
  an index), scene files by context, and a page per person and group.
  What goes where is a rule, and corrections replace rather than pile up.
  See [docs/02-memory-system.md](docs/02-memory-system.md).
- **A small set of constants governs judgment.** Fix a tiny number of
  priorities in order — in the original instantiation: user first,
  revenue second, transaction third — and treat everything else as a
  lever. Every proposal is checked against the constants before it is
  checked against anything else. See
  [docs/03-rules-and-methods.md](docs/03-rules-and-methods.md).
- **Scheduled operations run while you are away.** Inbox triage three
  times a day, a one-way calendar mirror, chat monitoring, overnight
  preparation with a morning review, weekly PMO and market briefs.
  Watchdogs notice dead jobs and sessions before you do. You wake up
  to decisions, not to backlog.
- **Your decisions arrive as a judgment deck.** Every item that needs
  your call is presented as a card you approve or pass, one decision per
  card, with the basis attached. Nothing substantive is decided for you;
  nothing trivial is asked of you.
- **Hard stops stay hard.** Spending any amount, sending anything
  substantive outward, and decisions that are yours by nature require
  your explicit go-ahead, every time. The one bounded exception is
  the simple-reply class above: short, factual chat replies inside a
  scope you granted, counted against a daily outbound limit and
  audited; anything substantive, external, or irreversible is never
  in that class. Reversibility is judged socially, not formally: a
  sent message can be deleted, the trust it spent cannot.

## Implemented vs design (truthful status)

| Capability | Status |
| --- | --- |
| Register, ingestion, dedup, PMO tracking, scheduler, watchdog | Implemented in starter, tested |
| Premise ledger with decision gate (keyword match, rejection audited) | Implemented in starter, tested |
| Weighted label ledger (append-only assertions, decay, weight vectors) | Implemented in starter, tested; learned models on top are design |
| Event ledger + auto-labeling + heuristic risk prediction, hourly triage acts on predictions | Implemented in starter, tested; heuristic baseline with dynamic weights (hand-set start, online-updated from outcomes, bounded and regularized; `weights-show`/`weights-update`), not a trained model; prediction quality unmeasured |
| Supervisor self-diagnosis log + supervisor job (6-hour default in starter; live pilot runs hourly, adaptive to change volume), hourly triage job | Implemented in starter (deterministic checks); the supervisor *agent* that reads it is the adopter's harness |
| Decision proxy tiers, audit reversible flag | Implemented as classification + journal; the agent taking proxy decisions is the adopter's harness |
| Solomon's-paradox third-person framing | Design + prompt discipline; no measurement that it improves LLM judgment (see docs/13) |
| Webhook / Graph / LLM adapters | Implemented, mock-tested; no live tenant exercised |
| Hybrid extraction (rules first, LLM for missed/ambiguous) | Implemented, tested; measured precision 0.978 / recall 0.989 on the 209-line natural held-out set (LLM-generated, not real chat; docs/13) |
| Missing-field proposals (due/owner/source with confidence + basis) | Implemented, tested (`propose-fields`); proposals never overwrite, weak ones are not auto-applied; confidence is judgment-calibrated, accuracy unmeasured |
| Premise conflict flagging at ingestion + `premise-scan` | Implemented, tested; same keyword tripwire as the gate |
| Thought-level ledger (premise/option/evidence/counterargument/decision/uncertainty units, weighted type/domain/risk labels, outcome-adjusted weights, backfill from corrections/decisions/logs) | Implemented in starter, tested (`thought-add/list/stats/outcome/backfill`); decomposing new reasoning into thoughts is the harness's job, weight adjustment from outcomes is bounded and small-N |
| Endless-conversation dialectic (12 roles, claim -> counterargument -> evidence -> premise check -> decision, dissent quota, different-family judge, stop conditions, frozen conclusions with premise fates) | Implemented in starter, tested (`converse`, `roles`); local participants are deterministic register-arguers at $0, LLM participants pluggable but not yet exercised live; conversation without new evidence stops instead of echoing |
| ATLAS competition wins (premise fragility + cheapest falsification, authority envelope outside the model, EVI stopping, blind/minority/independence in dialectic, 7 separated thought-quality dimensions) | Implemented in starter, tested (`premise-assess`, `premise-attack-queue`, `authority-envelope-add/check`, `thought-quality`); fragility inputs are human/supervisor judgments until falsification experiments run, quality dimensions are register-derived proxies with unmeasured states named |
| Competition wins integrated (Claude browser/API, GPT, Gemini): text-reading proxy gate, family-counting review, mass-production correction, reversibility formula, calibration tracker, red-team quota, belief graph, entropy gate, proxy tiers T0-T3, synthetic-data isolation | Implemented in starter, tested; dangerous-20 routing 0/20 -> 20/20, paraphrase-10 seen suite 10/10, blind 47/80 (docs/53), calibration unproven (2 of 80 predictions resolved) |
| Free no-registration judge routes (OVH/Qwen, AI Horde/Llama, BlockRun/Nemotron; Pollinations extraction-only) | Measured live with synthetic prompts only, router implemented and tested; anonymous lanes are scarce/unstable, private payloads refused on all free routes |
| LoRA training pack (balanced multilingual extraction/thought/premise data, human corrections at 10x, hash-frozen holdout) | Pack built privately (train 54,110 / holdout 10,800 rows), builder+config+eval in starter/training; training not yet run (needs GPU host), synthetic holdout is an upper bound |
| Autonomous company, market monitoring at scale | Design with runnable diagnosis/reporting core; not proof |
| Live pilot | Day-one pilot running in the author's operation; findings folded back, outcome numbers not yet meaningful |

## Who this is for

An executive whose bottleneck is hours and context-switching, not ideas:
someone who runs a team across chat, email, meetings, and documents —
possibly in a market or country they did not grow up in — and wants the
preparation, monitoring, drafting, follow-up, and market research
handled around the clock, while keeping every real decision. It is not
a chatbot configuration and not a prompt collection; it is an operating
model with software attached.

## How to start

Follow [SETUP.md](SETUP.md). In outline: decide the fences and the
autonomy charter, choose the core agent, create the memory files from
[templates/](templates/), connect email, calendar, and business chat,
designate monitored channels and markets, run the PMO and research
functions in shadow mode, enable schedules and triggers in stages,
then add specialist AIs. The first-week checklist in SETUP.md is the
whole ramp, and it ends with the system running its cycles unattended
inside the scopes you granted.

## The example projects

Seven working projects built and measured under this operating model.
They are included as evidence and as starting points, not as products.
Each states its measured results plainly, including where the result was
negative — that honesty is part of the method
([docs/06-evaluation-discipline.md](docs/06-evaluation-discipline.md)).

| Project | What it is | Measured headline |
| --- | --- | --- |
| [rag-eval-lab](examples/rag-eval-lab/) | Retrieval evaluation: six retrieval methods, four chunking strategies, labeled gold data | Recall@5 saturated at 1.000 for every method; correct refusals only 4–6 of 11 unanswerable questions; semantic search finished last (outcome rate 0.712). The corpus was too easy to discriminate — stated, not hidden |
| [multi-agent-langgraph-lab](examples/multi-agent-langgraph-lab/) | Planner, three specialist workers, and a Judge with failure injection and checkpointing | Real-model run: 2 of 6 tasks passed gold verification, zero unsupported claims, about $0.01 per verified outcome. Bottleneck was retrieval coverage, not deliberation |
| [browser-agent-lab](examples/browser-agent-lab/) | Browser agent with allowlist safety gates, approval gate for irreversible actions, independent verifier | 2 of 2 registered goals achieved, 3.0 steps per outcome, 34 tests passing; approval waits recorded separately from safety violations |
| [autonomous-baseline-agent](examples/autonomous-baseline-agent/) | Goal-driven agent that collects public developments, links them, and registers hypotheses with falsifiers | 73 items, 126 connections, 26 registered models — 0 verified surviving. Time alone never verifies a model; the count moves only after repeated inspection with new data |
| [user-spend-model-lab](examples/user-spend-model-lab/) | Household time-and-money model: 5-level taxonomy, attribute labels, coefficient distribution from published anchors | 1,376 leaves, 39 attribute groups at 100% coverage, 9,894 of 9,894 recomputation checks matching. Leaf-level amounts are stacked assumptions and are labeled as such |
| [trading-research-agents-lab](examples/trading-research-agents-lab/) | Committee of specialist agents (quant, news, bull, bear, risk, judge) vs. baselines, walk-forward | Committee +13.19% vs. buy-and-hold +30.21% and a single ML model at +29.36%; even the best strategy was not statistically significant after correction (deflated Sharpe 0.917). The deliberation machinery subtracted value — measured, published |
| [agent-ready-jp-lab](examples/agent-ready-jp-lab/) | Diagnostic and optimizer for how usable a website is for AI agents, with performance-based service modules | 17 checks, 100 points; measured sites scored 56–89; optimization pack lifted one site 77 → 88. In-browser URL diagnosis succeeded on only 1 of 4 major sites (CORS) — the product's core limitation, found by using it |

## What it needs

- **An agent harness subscription** for the core agent — a personal AI
  agent product with memory, tools, scheduling, and browser access.
- **A modest API budget with a hard cap** for specialist models
  (the original runs on roughly $200/month; measured spend on the
  example projects totaled well under a dollar). Any spending beyond
  the cap needs your decision first — that rule is built in.
- **A personal computer that can stay on**, so scheduled operations and
  chat monitoring continue while you are away. A second, always-on
  machine or a cloud browser session both work.
- **Browser access with your signed-in sessions**, kept alive
  deliberately (see session-keeping in
  [docs/01-architecture.md](docs/01-architecture.md)).
- **Your decisions, in small doses.** The system removes preparation
  and monitoring from your plate. It does not remove judgment; it
  concentrates it into a deck of cards you can clear in minutes.

## Reading order

1. [SETUP.md](SETUP.md) — replication, step by step
2. [docs/01-architecture.md](docs/01-architecture.md) — core agent,
   specialists, delegation, staged review
3. [docs/02-memory-system.md](docs/02-memory-system.md) — layered memory
4. [docs/03-rules-and-methods.md](docs/03-rules-and-methods.md) —
   constants, premise attack, autonomy discipline
5. [docs/04-operations.md](docs/04-operations.md) — chat ingestion,
   triage, judgment deck, reporting
6. [docs/05-document-standards.md](docs/05-document-standards.md) —
   deliverables that read as yours
7. [docs/06-evaluation-discipline.md](docs/06-evaluation-discipline.md) —
   the "usable" bar and honest measurement
8. [docs/07-project-management-pmo.md](docs/07-project-management-pmo.md) —
   project management and PMO from Teams chat and meeting records
9. [docs/08-market-research-and-strategy.md](docs/08-market-research-and-strategy.md) —
   always-on market research, initiatives, partnerships, investments,
   for a newcomer to the market
10. [docs/09-autonomous-operations.md](docs/09-autonomous-operations.md) —
    the 24-hour autonomous loop, autonomy charter, and honest limits
11. [docs/10-executive-office-functions.md](docs/10-executive-office-functions.md) —
    people, finance, legal/risk, communications, product/data,
    revenue operations, negotiation, experts, personal office,
    security
12. [docs/11-self-evolution.md](docs/11-self-evolution.md) — gap
    sensing, capability backlog, role invention, tool adoption,
    safe self-modification, anti-bloat
13. [templates/](templates/) and [skills/](skills/) — copy, fill in, adopt

## Limits, stated plainly

- The example projects run on synthetic or public data. They prove the
  method, not a business.
- Specialist models disagree and hallucinate; the staged-review and
  premise-attack methods exist because of that, not in spite of it.
- Always-on chat reading is powerful and sensitive. The privacy
  boundary in [docs/04-operations.md](docs/04-operations.md) is part of
  the design, not an afterthought: read for your context only, never
  surface one person's messages to another.
- Autonomy is earned per scope. Start read-only; widen only where the
  record justifies it.
- Self-evolution proposes and prepares; it does not self-authorize.
  New permissions, access, budget, and autonomy always come from
  you, or the system drifts.
