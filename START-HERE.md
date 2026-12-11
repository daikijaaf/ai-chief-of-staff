# Start here

The capstone: the owner conveys the vision; the agent diagnoses,
builds, operates, and manages the company, reporting to the owner as
a board on reserved matters only
([docs/12-autonomous-company.md](docs/12-autonomous-company.md)).
The owner remains legally responsible; autonomy is earned per scope.

One page, three reading paths. The full design is 13 chapters; you do
not need to read them in order, or all at once.

## 10 minutes — what it is, and see it run

1. Read the operating model on one page in [README.md](README.md), then the capstone in [docs/12-autonomous-company.md](docs/12-autonomous-company.md).
2. Run the starter demo (synthetic data, measured counts):

   ```bash
   cd starter && python3 -m chief demo && python3 -m chief doctor
   ```

3. Skim [SCORECARD.md](SCORECARD.md) for what is proven, what is
   design, and what is still missing — scored honestly.

## 1 hour — the operating model and your setup decisions

1. [docs/01-architecture.md](docs/01-architecture.md) — core agent,
   specialists, delegation, staged review. (~15 min)
2. [docs/09-autonomous-operations.md](docs/09-autonomous-operations.md)
   — the 24-hour loop, autonomy stages, standing stops. (~15 min)
3. [docs/07-project-management-pmo.md](docs/07-project-management-pmo.md)
   — PMO from chat and meeting records. (~15 min)
4. [SETUP.md](SETUP.md) steps 0–5, deciding the fences. (~15 min)

## First week — the full ramp

Follow [SETUP.md](SETUP.md) end to end: fences, core agent, memory
files, read-only connections, PMO register in shadow mode (the
[starter](starter/README.md) is the register), market research,
scheduled jobs, specialists, judgment deck, autonomy ramp, office
functions in demand order, self-evolution loop. Chapter index with
reading times: [docs/README.md](docs/README.md).

## Boot sequence (deterministic, from files)

Every session, the core agent boots in this order and nothing else
first: autonomy charter → principal profile → long-term memory index →
priorities queue → decision queue → today's calendar → open conflicts.
If a file is missing, it says so instead of improvising. Templates:
[templates/autonomy-charter.md](templates/autonomy-charter.md),
[templates/USER.md](templates/USER.md),
[templates/MEMORY.md](templates/MEMORY.md),
[templates/priorities-queue.md](templates/priorities-queue.md).

## Decision checklist for the principal

Decide these before widening any autonomy; the system prepares
everything else.

- [ ] Constants: your ordered priorities ([docs/03](docs/03-rules-and-methods.md))
- [ ] Standing stops: spending cap, sending classes, decisions that stay yours
- [ ] Monitored spaces: which chats/channels/DMs are read, which are not
- [ ] Trust tiers: external = read-only, known = limited, owner = full
- [ ] Budgets: daily total, per-role caps, outbound-message daily limit
- [ ] Markets in scope and the investment/partnership thesis, before names
- [ ] Kill switch: the one message that pauses everything
- [ ] Shadow first: what runs read-only in week one, and what evidence
      promotes it
