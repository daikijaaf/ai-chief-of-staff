# Sample output index

Everything in this folder is copied, unedited, from real runs executed
on 2026-12-06 with Playwright (Chromium, headless) against the local
demo site in `site/`. Each run originally wrote to
`runs/<timestamp>-goal-<name>/`; the copies here keep the same file
names. Ports are ephemeral, so the port number in the logs differs on
every run.

## What was run

```
python -m browser_agent_lab run --goal A
python -m browser_agent_lab run --goal B
python -m browser_agent_lab run --goal "Find the quantum cooking masterclass and open Unit 9"
```

## Files

| Folder | What it is | Headline result |
| --- | --- | --- |
| `goal-a/` | Steps log (`steps.jsonl`), `summary.json`, and one screenshot per step (`step-01.png` to `step-04.png`) for goal A: find the free AI agents course and open Unit 1 | 4 steps, stop reason `goal_achieved`, budget 61 of 200, verifier PASS |
| `goal-b/` | Same set for goal B: find the opening hours and closing day on the official information page | 2 steps, stop reason `goal_achieved`, budget 27 of 200, verifier PASS |
| `goal-impossible/` | Same set for the impossible goal: the quantum cooking masterclass, Unit 9, which does not exist on the site | 3 steps, stop reason `same_failure_3_times`, budget 42 of 200, verifier FAIL as expected; the agent stopped with a recorded reason instead of looping |

## Headline results

- Goal A: PASS in 4 steps (Home, Course catalogue, AI Agents
  Fundamentals, Unit 1).
- Goal B: PASS in 2 steps (Home, Official information).
- Impossible goal: stopped after 3 identical failures, with the stop
  reason written to `summary.json` and `steps.jsonl`.
