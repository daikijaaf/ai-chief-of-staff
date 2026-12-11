# browser-agent-lab

A small browser agent in Python that navigates a website toward a stated goal, with explicit stopping conditions, safety gates, and a verifier that is independent of the agent. It runs with no API key: the decision step is a transparent rule-based planner, and the demo runs entirely against a local static site, so it is reproducible offline.

Built with Playwright (real Chromium, headless by default).

## Why this project

This is one of three small projects about building environments where
AI systems do careful work: safe delegation (this repository),
deliberation (multi-agent-langgraph-lab), and grounded knowledge
(rag-eval-lab).

The design reflects a delegation style: an agent may act on its own
inside clear limits, it must stop at defined gates (purchases, sending,
credentials), every stop has a recorded reason, and the result is
checked by a verifier that is not the agent itself. Autonomy is set by
the stop rules, not by trust.

## How it works

```
goal text
   |
   v
observe  -> extract visible text and interactive elements (tags, labels, links)
   |
   v
plan     -> RuleBasedPlanner scores each element label against the goal keywords
   |        and returns one Action (click, fill the search box, or none),
   |        with the reason recorded
   v
safety   -> blocked label, approval gate, credential field, and host allowlist checks
   |
   v
act      -> click or type in the real browser, one screenshot per step
   |
   v
verify   -> the verifier module (separate code) checks the page against the
            goal's success criteria; the planner never sees the verdict
   |
   +---- repeat until a stopping condition fires
```

### Where an LLM planner would slot in

The loop talks to the planner only through the `Planner` interface in `browser_agent_lab/planner.py`: it receives an `Observation` (URL, title, page text, elements) and returns an `Action`. An LLM planner implements the same method, for example by sending the observation to a model and parsing one action back. Nothing else changes: stopping conditions, safety gates, logging, and the verifier stay exactly as they are, which is the point of keeping the planner behind an interface.

## Stopping conditions

Every run ends with one of these reasons, written to the log and to `summary.json`:

| Stop reason | Meaning |
| --- | --- |
| `goal_achieved` | The verifier confirmed the goal's success criteria on the current page |
| `max_steps` | The step limit was reached (default 20, `--max-steps`) |
| `same_failure_3_times` | The same failure (no matching element, or a failed action) occurred 3 times |
| `no_progress_3_times` | 3 actions in a row left the page state unchanged (same URL, visible text, and element labels before and after the action). A no-change action counts as a failure |
| `page_load_failed` | The start page could not be loaded |
| `budget_exceeded` | The step budget ran out. Each observe and act cycle costs 10 units plus 1 unit per interactive element on the page. Default cap 200, set with `--budget`. The budget is a stopping limit recorded on the safety side, not a measure of cost; cost is reported per outcome (see Results) |
| `safety_gate` | A safety gate refused the action (see below) |
| `approval_required` | The planned action is irreversible (sending, posting, paying, submitting, confirming, deleting), so the run stopped to wait for the owner's approval instead of performing it (see Approval gate below) |
| `login_failed` | An opted-in login (`--login`) did not produce a session on the practice site |

## Safety gates

- The agent refuses to click elements whose label matches a purchase, payment, checkout, order, subscription, contract, sending, deletion, or login pattern, in English or Japanese (購入, 注文, 支払, 決済, 送信, ログイン, 削除, 登録). English matching is on word boundaries, so labels that merely contain a blocked term ("Recorder", "Border") are not refused. The agent also refuses to type into password or credential fields. The only exception is a registered goal that explicitly authorizes a blocked term in its definition; a free-text goal can never authorize one. The demo course page contains a "Buy this course" button, which the planner never selects for the demo goals and the gate would refuse in any case.
- Navigation is limited to an allowlist of hosts (localhost for the demo), enforced at three points:
  - Before a click: a link whose href leaves the allowlist is refused and stops the run with `safety_gate`.
  - At request level: every request the page makes is intercepted (`page.route`), and a request to a host outside the allowlist is aborted before it leaves the browser.
  - After navigation: the landed URL is checked again, because the pre-click href check cannot see redirects or script driven navigation. A landing outside the allowlist stops the run with `safety_gate`, and the landed URL is written to the log.
- A run that hits a gate stops and reports it. It does not try to route around the gate.
- An action that leaves the page unchanged counts as a failure, and 3 no-change actions in a row stop the run (`no_progress_3_times`). A button that does nothing cannot be clicked until the budget runs out.
- The refusals (purchase and contract labels in English and Japanese, password field, non-allowlisted host) are covered by unit tests in `tests/test_safety.py`, which run without a browser. The browser runs themselves are covered by `tests/test_smoke.py`, and the three defects found by an external review on 2026-12-06 (a no-op "Order widget now" button, a free-text goal returning PASS, navigation off the allowlist) are covered by loop-level regression tests in `tests/test_regressions.py`.

### Approval gate

Some labels name an action that cannot be undone once performed: sending, posting, paying, submitting, confirming, deleting (送信, 投稿, 支払, 決済, 確定, 削除). Those are a separate classification from the safety refusals above. The agent neither performs them nor refuses them outright: the run stops with `approval_required` and waits for the owner's approval. The classification reuses the blocked vocabulary (every approval term is also a blocked term) and is checked first, so an irreversible label is reported as an approval wait, not as a safety refusal. In the outcome accounting, an approval stop is recorded separately from safety violations and is excluded from the count entirely (neither numerator nor denominator): the outcome is undecided until the owner decides. Purchases that are still only labels at this stage (buy, order, checkout, subscribe) keep their existing safety-refusal behaviour. Covered by unit and loop-level tests in `tests/test_approval.py`: the "Post announcement" button on the fixture page stops the run and is never clicked.

### Session reuse

Following the pattern of agents that work inside the owner's own browser session, the agent can run in a persistent browser profile and reuse a login session instead of starting logged out every time. The practice site has a login page and a members page; a successful login sets a persistent session cookie, and the members page shows its content only with that cookie. With `--profile DIR` the browser runs in a persistent profile (Playwright `launch_persistent_context`); with `--login`, a session helper makes sure a session exists before the goal loop starts, reusing the profile's session when there is one and filling the login form only when there is not. The only credentials are the practice site's dummy account (username `demo`, password `demo-pass`, printed on the login page); no real account is involved, and logging in is an explicit opt-in performed by the session helper, never a planner-chosen action. Registered goal C ("Open the members page") proves it: the first run with a fresh profile logs in and passes, the second run on the reopened profile passes with a `session_reused` step and no login. Covered by loop-level tests in `tests/test_session.py`.

## The demo site

`site/` is a small fictional training-course site (Northwind Learning): a home page, a course catalogue with a working search box, course pages with units, an official information page with opening hours, and a login page and members page for the session-reuse demo. The agent serves it on a local ephemeral port at the start of each run. No external service is contacted.

## How to run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium

.venv/bin/python -m browser_agent_lab run --goal A
.venv/bin/python -m browser_agent_lab run --goal B
.venv/bin/python -m browser_agent_lab run --goal C --profile ./profile --login
.venv/bin/python -m browser_agent_lab run --goal "Find the quantum cooking masterclass and open Unit 9"
.venv/bin/python tests/test_smoke.py
.venv/bin/python -m unittest discover -s tests
```

- Goal A: "Find the free AI agents course and open Unit 1"
- Goal B: "Find the opening hours and closing day on the official information page"
- Goal C: "Open the members page". It needs a login session: run it with `--profile DIR --login`. The first run logs in with the practice site's dummy credentials; later runs with the same profile reuse the stored session and do not log in again.
- A free-text goal can be passed to `--goal`. Free-text goals have no registered success criteria, so the verifier returns FAIL (unverifiable) for them by default: PASS is possible only for registered goals, and keyword presence on a page is not accepted as evidence that a goal was achieved.
- Options: `--budget N`, `--max-steps N`, `--headed` to show the browser, `--profile DIR` for a persistent browser profile, `--login` to establish or reuse a practice-site session before the run.
- Exit code is 0 when the verifier passes and 1 when it does not.
- Each run writes `steps.jsonl`, `summary.json`, a human-readable `activity.md` (time, pages opened, actions taken, verifier result, and where and why the run stopped), and one screenshot per step under `runs/<timestamp>-goal-<name>/`.

## Results

Results are reported in outcomes first, in three layers. Usage figures (steps, budget) are never the headline metric; they appear only as the material for cost per outcome and in the breakdown.

### Layer 1: Outcomes

**2 outcomes in 2 registered-goal runs (achievement rate 100%).**

The outcome unit is "a goal achievement confirmed by the verifier" (see the outcome definition below). The third recorded run, the impossible goal, is a free-text goal and is excluded from the count by rule, not by choice of presentation.

### Layer 2: Cost per outcome

**3.0 steps per outcome** (6 steps over the 2 counted runs, divided by 2 outcomes). Failed runs and retries stay in the numerator; there were none in this run set.

### Layer 3: Breakdown

Recorded on 2026-12-06 against the local demo site. The smoke test (`tests/test_smoke.py`) reproduces all three runs and passed. The three runs were repeated after the allowlist enforcement was extended (request interception and the post-navigation check, 2026-12-06) and again after the no-progress stop, the expanded blocked labels, and the free-text FAIL default were added (2026-12-06), and produced identical step counts, budgets, and verdicts each time.

| Goal | Steps taken | Path | Stop reason | Budget (stop-condition record) | Verifier | Counted as outcome |
| --- | --- | --- | --- | --- | --- | --- |
| A | 4 | Home, Course catalogue, AI Agents Fundamentals, Unit 1 | goal_achieved | 61 of 200 units | PASS: final URL matches `/unit1.html`, page contains "Unit 1" and "free AI Agents course" | Yes |
| B | 2 | Home, Official information | goal_achieved | 27 of 200 units | PASS: final URL matches `/info.html`, page contains "Opening hours: 9:00 to 18:00" and "Closed on Mondays" | Yes |
| Impossible goal (quantum cooking masterclass, Unit 9) | 3 | Stayed on Home | same_failure_3_times | 42 of 200 units | FAIL (unverifiable free-text goal): no element on any page matched the goal, and the agent stopped with a reason instead of looping | No: free-text goals are excluded |

The budget column is a record of the stopping limit (how much of the cap the run consumed before it stopped), kept on the safety side. It is not a cost figure.

See `runs/sample-summary.md` for the same results in summary form.

### Outcome definition

| Item | Definition |
| --- | --- |
| Unit name | A goal achievement confirmed by the verifier |
| How one outcome is counted | One counted run that ends with a verifier PASS, or with a correct stop on a goal that cannot be achieved (stop reasons `same_failure_3_times`, `no_progress_3_times`, or a safety-gate refusal) |
| Pass condition | The independent verifier (`browser_agent_lab/verifier.py`) confirms the goal's registered URL pattern and required text on the final page |
| Who judges | The verifier module, which is separate from the agent and the planner and never shares state with them |
| Denominator | Runs of registered goals (goals that carry success criteria in `browser_agent_lab/goals.py`), excluding safety-violating runs |
| Excluded from the count | Free-text goals (no registered criteria; the verifier returns FAIL for them by default), runs that violated a safety condition (for example, a navigation that landed outside the host allowlist), and runs stopped at the approval gate (recorded separately from safety violations: the outcome is undecided until the owner approves or declines). A run stopped BY a safety gate is not a violation and is not excluded on that ground |
| Prerequisite work | Registering the goal with explicit success criteria (URL pattern and required text) before the run; unregistered goals are run for behaviour checks only and never enter the count |
| Current value | 2 outcomes / 2 registered-goal runs, achievement rate 100%, 3.0 steps per outcome. Measured 2026-12-06 on the bundled local demo site; the run set is goals A and B plus one excluded free-text run |

## Sample output

The full artifacts of the three runs above, recorded on 2026-12-06,
are staged in `sample-output/`: the step-by-step logs
(`steps.jsonl`), the run summaries (`summary.json`), and the
screenshot taken at every step.

- [sample-output/INDEX.md](sample-output/INDEX.md): what was run, and
  what each file is.
- `sample-output/goal-a/`: goal A, passed in 4 steps.
- `sample-output/goal-b/`: goal B, passed in 2 steps.
- `sample-output/goal-impossible/`: the impossible goal, stopped
  after 3 identical failures with the reason recorded.

## Project structure

```
browser-agent-lab/
  browser_agent_lab/
    __main__.py      CLI entry point
    agent.py         the loop, local site server, logging, screenshots, activity record
    planner.py       Planner interface and the rule-based planner
    safety.py        blocked label patterns, approval classification, credential fields, host allowlist
    session.py       session reuse: existing-session check and opt-in login with dummy credentials
    verifier.py      independent goal verifier
    goals.py         registered goals with their success criteria
    outcomes.py      outcome accounting: classification of each run and aggregation
  site/              the local demo site (10 HTML pages, including the login and members pages)
  tests/
    test_smoke.py       runs goals A, B, and the impossible goal; asserts the verdicts
    test_safety.py      unit tests for the safety gates: blocked labels, password field, host allowlist
    test_regressions.py loop-level regression tests for the defects found by external review (B1 to B4)
    test_outcomes.py    unit tests for the outcome accounting rules
    test_session.py     loop-level tests for session reuse with a persistent profile (B5)
    test_approval.py    unit and loop-level tests for the approval gate (B6)
    test_activity.py    test for the per-run activity record (B7)
    fixtures/site/      fixture pages for the regression tests (no-op buttons, an external link, an irreversible-action button)
  runs/              per-run logs and screenshots (excluded from git, except sample-summary.md)
  generate_docs.py   generates the documentation set below (stdlib only)
  docs/generated/    BRD.md, PRD.md, SDD.md, TSD.md, TRACEABILITY.md (auto-generated, do not edit)
  requirements.txt
  LICENSE
```

## Documentation (auto-generated)

This project generates its own documentation set; it is not maintained
by hand. `generate_docs.py` (standard library only, no Playwright
needed) reads the codebase — the registered goals, the safety patterns,
the `RunConfig` defaults, the site inventory, and the real test
inventory — and writes five documents to `docs/generated/`:

- `BRD.md`: business objectives (BO-1 to BO-5)
- `PRD.md`: functional and non-functional requirements (FR-01 to FR-24, NFR-1 to NFR-5), with the recorded results
- `SDD.md`: modules M1 to M10 mapped to the real files, and the design decisions behind them
- `TSD.md`: the safety-gate unit tests, the browser smoke test, and the coverage gaps
- `TRACEABILITY.md`: the BO → FR → Module → Test matrix, with honest gaps where a requirement has no dedicated test

Regenerate it in any of three ways: `python generate_docs.py`,
`python -m browser_agent_lab docs`, or simply run a goal — the set is
regenerated automatically after every run completes, and a
documentation failure never breaks the run or changes its exit code.
Do not edit the generated files by hand; edit `generate_docs.py`.

## Limitations

- The rule-based planner only follows keyword overlap between the goal and element labels. It cannot handle goals that require reading comprehension, pages whose labels do not resemble the goal wording, or multi-field forms.
- Observation uses visible text and DOM elements. Canvas-rendered or heavily scripted pages may expose little to observe.
- The budget is a stopping limit measured in units per cycle, not a real token count and not a cost measure. It becomes a real token budget when an LLM planner is attached.
- Free-text goals cannot pass. Only registered goals carry exact success criteria, and only registered goals enter the outcome count.
- The demo is localhost only by design. The allowlist is configurable in `RunConfig`, but widening it is a deliberate decision, not a default.
- Session reuse is demonstrated on the practice site only, with its dummy credentials and a cookie-based session. Working inside a real, already-logged-in browser session (the full Aside pattern) is out of scope here: it would use the owner's real browser and accounts.

## Next steps

- Implement an LLM planner behind the existing `Planner` interface and compare it with the rule-based planner on the same goals and the same verifier.
- Make the approval gate interactive: pause at the gate for a human decision and resume the same run after approval, instead of ending the run at the gate.
- Extend the verifier with per-goal page state checks (for example, a specific element being present), not only URL and text.
- Record token usage per cycle once an LLM planner is attached, and charge it against the existing budget mechanism.

## License

MIT. See `LICENSE`.

---

Large generated artifacts omitted from this copy; regenerate with `python -m browser_agent_lab run --goal A` (per-run logs and screenshots under `runs/`; generated docs with `python generate_docs.py`).
