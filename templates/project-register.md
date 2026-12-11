# Project register

_One register, single source of truth. Every item carries a source
reference. Owners and due dates are never invented: unknown means
flagged for confirmation. See
[../docs/07-project-management-pmo.md](../docs/07-project-management-pmo.md)._

**Maintained by:** [core agent] · **Last updated:** [date/time] ·
**Stale threshold:** [e.g. 7 days without update] ·
**Blocker escalation threshold:** [e.g. 5 days]

## Projects

| Project | Owner | Next milestone | Milestone due | RAG | RAG evidence | Oldest blocker (age) |
| --- | --- | --- | --- | --- | --- | --- |
| [Project Alpha] | [Owner A] | [Beta launch] | [2027-03-31] | Amber | [Two intermediate dates missed; blocker B-3 aged 6 days] | [Vendor approval, 6d] |

## Milestones: plan vs. actual

| Project | Milestone | Planned | Actual / forecast | Variance | Cause (from records) |
| --- | --- | --- | --- | --- | --- |
| [Project Alpha] | [Requirements freeze] | [2027-01-15] | [2027-01-22] | [+7d] | [Scope change agreed in steering meeting, source below] |

## Decisions log

| Date | Decision | Decided by | Supersedes | Source |
| --- | --- | --- | --- | --- |
| [2027-01-10] | [Launch scope cut to core features] | [Principal] | [2026-12-01 scope] | [Channel #project-alpha, 2027-01-10 14:32] |

## Dependencies

| Item | Waits on | Owner of dependency | Needed by | Status |
| --- | --- | --- | --- | --- |
| [Beta launch] | [Vendor approval] | [Owner B] | [2027-02-15] | [Blocked, aged 6d] |
