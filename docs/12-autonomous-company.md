# 12 — The autonomous company: from vision to self-running management

The capstone layer. Everything before this chapter serves one
executive. This chapter scales the same system to a whole company: an
AI agent that does all company management — business building, business
operation, and management itself. Once built, it diagnoses the
situation and from there runs autonomously, self-driving. The owner
does one thing: convey the vision.

Read the boundary first, because it is part of the design, not fine
print:

> **Legal and fiduciary boundary.** The owner remains legally
> responsible for the company. Employment, tax, contracts, and
> regulated activity require human officers and qualified
> professionals. The agent prepares, tracks, drafts, and operates
> inside a mandate; it does not hold legal responsibility. "The owner
> conveys vision only" is the operating ideal inside a mandate the
> owner sets and can revoke — not a transfer of legal accountability.
> Autonomy is staged per scope ([09](09-autonomous-operations.md)); a
> new company starts supervised.

## Vision intake — the owner's only job

The owner conveys vision. The system makes it operational, once, in a
vision record ([../templates/vision-intake.md](../templates/vision-intake.md);
starter: `vision-set`):

- Vision statement: what this company exists to become, in one breath.
- Constants: ordered priorities that settle conflicts
  ([03](03-rules-and-methods.md)).
- Non-goals: what the company will not do, however attractive.
- Values and lines never crossed.
- Risk appetite and capital envelope: how much may be committed
  without returning to the owner.
- Time horizon, definition of success, definition of failure.

Ambiguities in the vision are surfaced as a small number of decision
cards at intake, decided once, recorded with their why, and never
re-asked. Everything downstream derives from this record; if a plan
cannot trace to the vision, it does not run.

## Situation diagnosis — before acting

On taking over — new company, existing company, new country,
turnaround — the agent diagnoses before it acts
([../templates/situation-diagnosis.md](../templates/situation-diagnosis.md);
starter: `diagnose-add`, `diagnose`):

- Internal state: people and organization, product, customers, revenue
  and cash, operations, data quality, commitments and risks.
- External state: market, competitors, regulation
  ([08](08-market-research-and-strategy.md)), with the zero-knowledge
  entry pack where the market is new.
- The gap between vision and current state.

Output, in this order: where we are, what is broken, what is working,
what the vision requires. Every health-scorecard line carries its
evidence; unknown areas are listed as unknown and left unscored, never
invented. A diagnosis that guesses is worse than one that admits gaps,
because the blueprint inherits its errors.

## Business building — vision plus diagnosis to blueprint

From vision and diagnosis, a company blueprint
([../templates/company-blueprint.md](../templates/company-blueprint.md)):

- Business model: who pays, for what, why us, unit economics with
  stated assumptions.
- Product/service definition and what is deliberately not built.
- Go-to-market: channels, partners, first customers.
- Organization design: role charters and manifests
  ([10](10-executive-office-functions.md),
  [../templates/role-manifest.yaml](../templates/role-manifest.yaml)),
  hiring plan in dependency order.
- Partnership and investment pipeline ([08](08-market-research-and-strategy.md)).
- Capital plan inside the owner's envelope; anything beyond it is a
  reserved matter.
- Milestones with kill criteria: what evidence, by when, or we stop
  and return to the owner with options.

## Business operation — the running company

- Plan and OKRs derived from the vision, budgets per function and per
  role, cost recorded per call.
- PMO register over chat and meeting records
  ([07](07-project-management-pmo.md)): decisions, actions, risks,
  commitments, one priorities queue.
- Revenue operations, product cadence, customer-support preparation,
  finance/HR/legal office functions
  ([10](10-executive-office-functions.md)) at their financial and
  trust tiers.
- Market monitoring and strategy pipeline
  ([08](08-market-research-and-strategy.md)).
- All of it on the 24-hour loop ([09](09-autonomous-operations.md)):
  continuous ingestion, scheduled cycles, event triggers, watchdog,
  audit log.

## Management itself

- Decision system: what the agent decides alone inside mandate, what
  goes to the owner as board. The line is the autonomy charter plus
  reserved matters, not mood.
- Board reporting to the owner: one page
  ([../templates/board-report.md](../templates/board-report.md);
  starter: `board-report`) — progress vs vision, diagnosis health,
  cash from the finance system of record (never estimated in the
  register), risks, decisions needed.
- Governance: audit trail of autonomous actions, decision journal with
  why and outcomes, risk register, crisis playbook with first-hour
  checklist.
- Self-evolution of the company and of the agent
  ([11](11-self-evolution.md)): nightly one-bottleneck, weekly gap
  review, quarterly operating-model review. The company improves its
  own management, inside the approval gate.

## The self-running loop

Sense (chat, meetings, metrics, market) → diagnose → decide within
mandate → act or delegate → measure → review against vision → adjust
plan. Cadence: minutes for ingestion and safety checks; daily triage
and priorities; weekly PMO, market brief, and gap review; monthly
board report and financial review; quarterly vision-progress review
with the owner.

The owner interface is vision plus reserved matters only: vision
changes, capital beyond the envelope, irreversible commitments, values
conflicts, and anything the law reserves to human officers. Everything
else is handled and reported, not asked.

## Lifecycle modes

| Mode | What changes | What stays identical |
| --- | --- | --- |
| Founding from zero | Blueprint before operations; hiring and first customers dominate; diagnosis is mostly external | Vision record, register, loop, reserved matters, audit |
| Taking over an existing company | Diagnosis first, shadow mode over live operations, commitments and risks inherited and verified | Same |
| Entering a new country | Zero-knowledge entry pack, transfer-assumption checks, local officers and counsel | Same |
| Turnaround | Cash and commitments triage first, kill criteria tightened, board cadence weekly | Same |
| Portfolio of businesses | One vision per business, shared office functions, capital allocation as a reserved matter | Same |

## Honest status

This chapter is a design with a runnable core: vision record,
evidence-bound diagnosis scorecard, and board-report generator run in
the [starter](../starter/README.md) and are tested. A self-running
company is not proven by this package; it is proven, if at all, by an
owner who sets a mandate, a pilot that runs it supervised, and
published measurements ([13](13-evidence-and-limits.md)).
