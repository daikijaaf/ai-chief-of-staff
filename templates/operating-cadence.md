# Operating cadence

_The 24-hour loop as a fill-in schedule: every pillar, its trigger
and cadence, what runs autonomously, and what reaches the principal.
See
[../docs/09-autonomous-operations.md](../docs/09-autonomous-operations.md)._

**Timezone:** [principal's timezone] · **Quiet hours for
interruptions:** [e.g. 23:00–07:00, risks excepted] ·
**Always-on host:** [machine / cloud session]

## Cadence table

| Pillar | Trigger / cadence | Autonomous action | Reaches the principal |
| --- | --- | --- | --- |
| Business-chat ingestion | Continuous; checks every [10 min] | Context search; designated-channel monitoring; simple replies; skip perfunctory | Substantive items as judgment cards |
| PMO tracking | Every chat/meeting record; daily digest [time]; weekly review [day/time] | Extraction; register upkeep; stale/blocker detection; draft follow-ups | Gated assignments/escalations; weekly status pack |
| Market research and strategy | Continuous; weekly brief [day/time]; monthly deep dive [day]; trigger alerts | Entry-pack and watchlist upkeep; partner/target screening; pipeline | Weekly brief; alerts with "so what"; decision cards |
| Inbox triage | [Three times daily: times] | Classify; draft; separate judgment items | Decision cards; drafts for approval |
| Calendar mirror | Continuous, one-way | Mirror; pre-meeting briefs | Briefs before meetings |
| Memory maintenance | On correction/new fact; review [weekly] | File in home; replace corrected entries; index upkeep | Correction confirmations only |
| Evaluation loops | [Per project cadence]; on new data | Measurements; labeling/verification; failure classification | Results with negatives; forced decisions |
| Document preparation | On commission; anticipated needs | Drafting through staged review; handover notes | Finished deliverables; blocking premise questions |
| Overnight preparation | Nightly [window] | Research, drafts, monitoring catch-up | Morning review: yesterday, system feedback, today |
| Watchdog / heartbeat check | Every [15 min] | Restart dead jobs/sessions where safe | Plain-language failure report where not |

## Event triggers (act immediately, do not wait for cadence)

| Event | Threshold | Autonomous action | Escalate when |
| --- | --- | --- | --- |
| New decision in chat | [Designated channels] | Extract to register; update affected work | It commits the principal |
| Blocker aging | [5 days] | Reminder draft; options prepared | Past threshold unresolved |
| Competitor / regulatory move | [Watchlist event] | Assess against live hypotheses | It changes a decision or deadline |
| Deadline approaching | [48 hours, no update] | Follow-up draft; capacity check | Owner silent or blocked |
| Research going stale | [Staleness date reached] | Re-verify figures before next use | Figure feeds a pending decision |

## Recovery

- Durable state: watermarks [location], register [location], work
  queue [location], audit log [location].
- After sleep/restart: catch up ingestion from watermarks, recompute
  stale items, first digest states what was missed and what caught up.
