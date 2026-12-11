# Sample run summary

Real runs recorded on 2026-12-06 with Playwright (Chromium, headless) against the local demo site in `site/`. Ports are ephemeral, so the port number differs on every run. The runs were repeated on 2026-12-06 after the no-progress stop, the expanded blocked labels, and the free-text FAIL default were added, with identical step counts, budgets, and verdicts.

Outcomes (unit: a goal achievement confirmed by the verifier): 2 outcomes in 2 registered-goal runs, achievement rate 100%, 3.0 steps per outcome. The custom free-text run is excluded from the outcome count.

| Goal | Steps | Stop reason | Budget (stop-condition record) | Verifier | Counted as outcome |
| --- | --- | --- | --- | --- | --- |
| A: Find the free AI agents course and open Unit 1 | 4 | goal_achieved | 61 of 200 units | PASS | Yes |
| B: Find the opening hours and closing day on the official information page | 2 | goal_achieved | 27 of 200 units | PASS | Yes |
| Custom: Find the quantum cooking masterclass and open Unit 9 | 3 | same_failure_3_times | 42 of 200 units | FAIL (unverifiable free-text goal) | No (free-text goal) |

Full per-run logs (`steps.jsonl`, `summary.json`, `activity.md`, screenshots) are written under `runs/` on every run and are excluded from version control except for this file.
