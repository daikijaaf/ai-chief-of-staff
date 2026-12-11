"""Agent loop: observe, plan, act, verify progress.

Stopping conditions, all enforced here and written to the log with the
stop reason:
  - goal achieved (as judged by the independent verifier module)
  - max steps reached (default 20)
  - the same failure occurs 3 times
  - 3 actions in a row produce no change to the page (no progress:
    same URL, same text, same elements before and after the action)
  - the page fails to load
  - the step budget is exhausted (each observe and act cycle costs units;
    the cap is configurable with --budget). The budget is a stopping
    limit recorded for safety, not a measure of cost
  - a safety gate is hit (blocked label, credential field, or a host
    outside the allowlist)
  - the approval gate is hit: the planned action is irreversible
    (sending, posting, paying, submitting, confirming, deleting), so
    the run stops with "approval_required" and waits for the owner's
    approval instead of performing it or refusing it outright (B6)
  - an opted-in login fails ("login_failed", B5)

Every run also writes a human-readable activity record
(`activity.md`, B7) next to the machine-readable step log.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import outcomes, safety, session
from .goals import Goal
from .planner import Element, Observation, Planner, RuleBasedPlanner
from .verifier import Verdict, verify

SITE_DIR = Path(__file__).resolve().parent.parent / "site"

EXTRACT_JS = """
() => {
  const els = [];
  const nodes = document.querySelectorAll('a, button, input, select, textarea, [role="button"]');
  nodes.forEach((node, i) => {
    const rect = node.getClientRects().length;
    if (!rect) return;
    node.setAttribute('data-bal-idx', String(i));
    const label = (node.innerText || node.value || node.getAttribute('aria-label')
                   || node.placeholder || node.name || '').trim().replace(/\\s+/g, ' ');
    els.push({
      index: i,
      tag: node.tagName.toLowerCase(),
      label: label,
      href: node.href || null,
      input_type: node.type || null
    });
  });
  return { title: document.title, text: document.body ? document.body.innerText : '', elements: els };
}
"""


@dataclass
class RunConfig:
    max_steps: int = 20
    max_same_failure: int = 3
    max_no_progress: int = 3
    budget_units: int = 200
    allowed_hosts: set[str] = field(default_factory=lambda: {"127.0.0.1", "localhost"})
    headless: bool = True
    # B5 (session reuse): when profile_dir is set, the browser runs in
    # a persistent profile (Playwright launch_persistent_context) and
    # login state stored in the profile carries over to later runs.
    profile_dir: str | None = None
    # B5: when auto_login is set, the session helper makes sure the
    # browser holds a practice-site login session before the goal loop
    # starts, reusing an existing session when the profile has one.
    # The credentials are the practice site's dummy values unless
    # overridden; they are never real credentials.
    auto_login: bool = False
    login_username: str = session.DEFAULT_USERNAME
    login_password: str = session.DEFAULT_PASSWORD


@dataclass
class StepRecord:
    step: int
    url: str
    action: str
    reason: str
    cost_units: int
    screenshot: str = ""
    time: str = ""


@dataclass
class RunResult:
    goal: Goal
    steps: list[StepRecord]
    stop_reason: str
    final_url: str
    verdict: Verdict
    budget_used: int
    run_dir: Path
    outcome: outcomes.OutcomeRecord | None = None


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keep the demo output readable
        pass


def start_site_server(site_dir: Path = SITE_DIR) -> tuple[ThreadingHTTPServer, str]:
    handler = partial(_QuietHandler, directory=str(site_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


def observe(page) -> Observation:
    data = page.evaluate(EXTRACT_JS)
    elements = [
        Element(index=e["index"], tag=e["tag"], label=e["label"],
                href=e["href"], input_type=e["input_type"])
        for e in data["elements"]
    ]
    return Observation(url=page.url, title=data["title"], text=data["text"], elements=elements)


def _page_signature(page) -> tuple:
    """A comparable snapshot of the page state: URL, visible text, and
    the interactive element labels in order. Used to detect actions
    that changed nothing (no progress)."""
    data = page.evaluate(EXTRACT_JS)
    return (page.url, data["text"], tuple(e["label"] for e in data["elements"]))


def run_goal(goal: Goal, config: RunConfig | None = None,
             planner: Planner | None = None, runs_root: Path | None = None,
             base_url: str | None = None, server=None) -> RunResult:
    from playwright.sync_api import sync_playwright

    config = config or RunConfig()
    planner = planner or RuleBasedPlanner()
    own_server = None
    if base_url is None:
        own_server, base_url = start_site_server()
    server = server or own_server

    started_at = datetime.now()
    stamp = started_at.strftime("%Y%m%d-%H%M%S")
    runs_root = runs_root or (Path(__file__).resolve().parent.parent / "runs")
    run_dir = runs_root / f"{stamp}-goal-{goal.name}"
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_dir / "steps.jsonl"

    steps: list[StepRecord] = []
    budget_used = 0
    stop_reason = "max_steps"
    verdict: Verdict | None = None
    final_url = ""
    visited: set[str] = set()
    searched = False
    failures: dict[str, int] = {}
    consecutive_no_progress = 0
    safety_violation = False
    approval_wait = False

    def record(step_no: int, url: str, action: str, reason: str, cost: int, shot: str = ""):
        rec = StepRecord(step_no, url, action, reason, cost, shot,
                         time=datetime.now().strftime("%H:%M:%S"))
        steps.append(rec)
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**vars(rec), "screenshot": Path(shot).name if shot else ""},
                                  ensure_ascii=False) + "\n")
        print(f"step {step_no:02d} | {action} | {reason} | cost {cost} | {url}")

    try:
        with sync_playwright() as pw:
            browser = None
            context = None
            if config.profile_dir:
                # B5: a persistent profile keeps the login session (and
                # everything else the browser stores) between runs.
                context = pw.chromium.launch_persistent_context(
                    config.profile_dir, headless=config.headless)
                page = context.pages[0] if context.pages else context.new_page()
            else:
                browser = pw.chromium.launch(headless=config.headless)
                page = browser.new_page()

            def _close():
                if context is not None:
                    context.close()
                elif browser is not None:
                    browser.close()

            def _guard_request(route):
                # Request level allowlist: abort any request to a host
                # outside the allowlist before it leaves the browser.
                # Non-HTTP schemes (about:, data:) are not navigations
                # to a host and are let through.
                from urllib.parse import urlparse

                parsed = urlparse(route.request.url)
                if parsed.scheme in ("http", "https") and not safety.host_allowed(
                    route.request.url, config.allowed_hosts
                ):
                    route.abort()
                else:
                    route.continue_()

            page.route("**/*", _guard_request)

            if config.auto_login:
                # B5: make sure the browser holds a login session
                # before the goal loop starts. An existing session in
                # the profile is reused; the login form is filled only
                # when there is no session. Performed by the session
                # helper with the configured (dummy) credentials, as an
                # explicit opt-in, not as a planner-chosen action.
                try:
                    status = session.ensure_session(
                        page, base_url, config.login_username, config.login_password)
                except Exception as exc:
                    record(0, base_url + session.LOGIN_PATH, "stop",
                           f"login failed: {exc}", 0)
                    verdict = Verdict(False, [f"login failed: {exc}"])
                    _close()
                    return _finish(goal, steps, "login_failed", page.url, verdict,
                                   budget_used, run_dir, started_at=started_at)
                if status == "logged_in":
                    record(0, page.url, "login",
                           "no login session in the profile; logged in with the "
                           "practice site's dummy credentials", 0)
                else:
                    record(0, page.url, "session_reused",
                           "existing login session found in the persistent profile; "
                           "no login was performed", 0)

            start_url = base_url + goal.start_path
            try:
                page.goto(start_url, timeout=10_000)
            except Exception as exc:  # page fails to load
                record(0, start_url, "stop", f"page failed to load: {exc}", 0)
                stop_reason = "page_load_failed"
                verdict = Verdict(False, [f"start page failed to load: {exc}"])
                _close()
                return _finish(goal, steps, stop_reason, start_url, verdict, budget_used,
                               run_dir, started_at=started_at)

            if not safety.host_allowed(page.url, config.allowed_hosts):
                record(0, page.url, "stop",
                       f"safety gate: start page landed on a host outside the allowlist: {page.url}", 0)
                stop_reason = "safety_gate"
                safety_violation = True
                verdict = Verdict(False, [f"start page landed outside the host allowlist: {page.url}"])
                _close()
                return _finish(goal, steps, stop_reason, page.url, verdict, budget_used, run_dir,
                               safety_violation=True, started_at=started_at)

            for step_no in range(1, config.max_steps + 1):
                obs = observe(page)
                final_url = obs.url
                visited.add(obs.url)
                cost = 10 + len(obs.elements)
                budget_used += cost
                shot = str(run_dir / f"step-{step_no:02d}.png")
                page.screenshot(path=shot)

                if budget_used > config.budget_units:
                    record(step_no, obs.url, "stop",
                           f"step budget exhausted: used {budget_used} of {config.budget_units} units",
                           cost, shot)
                    stop_reason = "budget_exceeded"
                    verdict = verify(goal, obs.url, obs.text)
                    break

                # The verifier is a separate module; the planner never sees its verdict.
                verdict = verify(goal, obs.url, obs.text)
                if verdict.passed:
                    record(step_no, obs.url, "stop", "goal achieved, confirmed by the verifier",
                           cost, shot)
                    stop_reason = "goal_achieved"
                    break

                action = planner.plan(obs, goal.text, visited, searched)

                if action.kind == "none":
                    failures[action.reason] = failures.get(action.reason, 0) + 1
                    record(step_no, obs.url, "no_action",
                           f"{action.reason} (failure {failures[action.reason]})", cost, shot)
                    if failures[action.reason] >= config.max_same_failure:
                        stop_reason = "same_failure_3_times"
                        break
                    continue

                element = next((e for e in obs.elements if e.index == action.element_index), None)

                if action.kind == "click" and element is not None:
                    if safety.is_credential_field(vars(element)):
                        record(step_no, obs.url, "stop",
                               f"safety gate: refused to click '{element.label}' (credential field)",
                               cost, shot)
                        stop_reason = "safety_gate"
                        break
                    # Approval gate (B6): an irreversible action is
                    # neither performed nor refused outright; the run
                    # stops and waits for the owner's approval. This
                    # classification is checked before the plain
                    # blocked classification, and the stop is recorded
                    # separately from safety violations.
                    reason_approval = safety.approval_reason(
                        element.label, allowed_terms=goal.allow_blocked_terms)
                    if reason_approval:
                        record(step_no, obs.url, "stop",
                               f"approval gate: '{element.label}' is an irreversible "
                               f"action ({reason_approval}); stopped to wait for the "
                               f"owner's approval, the action was not performed",
                               cost, shot)
                        stop_reason = "approval_required"
                        approval_wait = True
                        break
                    reason_block = safety.blocked_reason(
                        element.label, allowed_terms=goal.allow_blocked_terms)
                    if reason_block:
                        record(step_no, obs.url, "stop",
                               f"safety gate: refused to click '{element.label}' ({reason_block})",
                               cost, shot)
                        stop_reason = "safety_gate"
                        break
                    if element.href and not safety.host_allowed(element.href, config.allowed_hosts):
                        record(step_no, obs.url, "stop",
                               f"safety gate: link leaves the host allowlist: {element.href}",
                               cost, shot)
                        stop_reason = "safety_gate"
                        break

                if action.kind == "fill_search" and element is not None and safety.is_credential_field(vars(element)):
                    record(step_no, obs.url, "stop",
                           "safety gate: refused to type into a credential field", cost, shot)
                    stop_reason = "safety_gate"
                    break

                before_signature = (obs.url, obs.text,
                                    tuple(e.label for e in obs.elements))
                try:
                    if action.kind == "click":
                        record(step_no, obs.url, "click", action.reason, cost, shot)
                        page.click(f"[data-bal-idx='{action.element_index}']", timeout=5_000)
                        page.wait_for_load_state("load", timeout=10_000)
                    elif action.kind == "fill_search":
                        record(step_no, obs.url, "fill_search",
                               f"{action.reason}; typing '{action.text}'", cost, shot)
                        page.fill(f"[data-bal-idx='{action.element_index}']", action.text)
                        page.press(f"[data-bal-idx='{action.element_index}']", "Enter")
                        page.wait_for_load_state("load", timeout=10_000)
                        searched = True
                    # Post-navigation allowlist check: the pre-click href
                    # check cannot see redirects or script driven
                    # navigation, so the landed URL is checked again. A
                    # landing outside the allowlist stops the run.
                    if not safety.host_allowed(page.url, config.allowed_hosts):
                        record(step_no, page.url, "stop",
                               f"safety gate: navigation landed on a host outside the allowlist: {page.url}",
                               0, shot)
                        stop_reason = "safety_gate"
                        safety_violation = True
                        verdict = Verdict(
                            False,
                            [f"navigation landed outside the host allowlist: {page.url}"],
                        )
                        break
                    # No-progress detection (B1): an action that leaves
                    # the page state unchanged counts as a failure.
                    # Three in a row stop the run; a state change
                    # resets the counter.
                    if _page_signature(page) == before_signature:
                        consecutive_no_progress += 1
                        record(step_no, page.url, "no_progress",
                               f"action produced no page change "
                               f"(no-progress {consecutive_no_progress} of {config.max_no_progress})",
                               0, shot)
                        if consecutive_no_progress >= config.max_no_progress:
                            record(step_no, page.url, "stop",
                                   f"stopped: {config.max_no_progress} consecutive actions "
                                   f"produced no page change", 0, shot)
                            stop_reason = "no_progress_3_times"
                            verdict = verify(goal, page.url,
                                             page.evaluate("() => document.body.innerText"))
                            final_url = page.url
                            break
                    else:
                        consecutive_no_progress = 0
                except Exception as exc:
                    key = f"action failed: {type(exc).__name__}"
                    failures[key] = failures.get(key, 0) + 1
                    record(step_no, obs.url, "action_failed",
                           f"{key} (failure {failures[key]})", cost, shot)
                    if failures[key] >= config.max_same_failure:
                        stop_reason = "same_failure_3_times"
                        break
            else:
                stop_reason = "max_steps"

            if verdict is None:
                verdict = verify(goal, page.url, page.evaluate("() => document.body.innerText"))
                final_url = page.url
            _close()
    finally:
        if own_server is not None:
            own_server.shutdown()

    return _finish(goal, steps, stop_reason, final_url, verdict, budget_used, run_dir,
                   safety_violation=safety_violation, approval_wait=approval_wait,
                   started_at=started_at)


def _finish(goal, steps, stop_reason, final_url, verdict, budget_used, run_dir,
            safety_violation: bool = False, approval_wait: bool = False,
            started_at: datetime | None = None) -> RunResult:
    outcome = outcomes.record_for(
        goal, stop_reason=stop_reason, verdict_passed=verdict.passed,
        steps=len(steps), safety_violation=safety_violation,
        approval_wait=approval_wait)
    result = RunResult(goal=goal, steps=steps, stop_reason=stop_reason,
                       final_url=final_url, verdict=verdict,
                       budget_used=budget_used, run_dir=run_dir,
                       outcome=outcome)
    summary = {
        "goal": goal.text,
        "steps_taken": len(steps),
        "stop_reason": stop_reason,
        "final_url": final_url,
        "budget_used": budget_used,
        "verifier_passed": verdict.passed,
        "verifier_details": verdict.details,
        "outcome": {
            "unit": outcomes.OUTCOME_UNIT,
            "registered_goal": outcome.registered,
            "counted_as_outcome": outcome.outcome,
            "excluded_reason": outcome.excluded_reason,
            "stopped_for_approval": approval_wait,
        },
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    _write_activity(run_dir, goal, steps, stop_reason, final_url, verdict,
                    outcome, started_at)
    print(f"stop reason: {stop_reason}")
    print(f"verifier: {'PASS' if verdict.passed else 'FAIL'}")
    for detail in verdict.details:
        print(f"  - {detail}")
    return result


def _write_activity(run_dir: Path, goal: Goal, steps: list[StepRecord],
                    stop_reason: str, final_url: str, verdict: Verdict,
                    outcome: outcomes.OutcomeRecord,
                    started_at: datetime | None) -> None:
    """Write the human-readable activity record for one run (B7).

    One file per run, next to steps.jsonl and summary.json: when the
    run happened, which pages were opened, what the agent did and why,
    the verifier's result, and where and why the run stopped.
    """
    def cell(text: str) -> str:
        return (text or "").replace("|", "\\|").replace("\n", " ")

    finished_at = datetime.now()
    lines = [
        "# Activity record",
        "",
        f"- Goal: {goal.text} (goal {goal.name})",
    ]
    if started_at is not None:
        lines.append(f"- Started: {started_at.strftime('%Y-%m-%d %H:%M:%S')}")
    lines += [
        f"- Finished: {finished_at.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Final page: {final_url}",
        f"- Stop reason: {stop_reason}",
        f"- Verifier: {'PASS' if verdict.passed else 'FAIL'}",
    ]
    for detail in verdict.details:
        lines.append(f"  - {detail}")
    if outcome.outcome:
        lines.append(f"- Outcome: counted as an outcome "
                     f"(unit: {outcomes.OUTCOME_UNIT})")
    elif outcome.excluded_reason:
        lines.append(f"- Outcome: not counted "
                     f"(excluded: {outcome.excluded_reason}; "
                     f"unit: {outcomes.OUTCOME_UNIT})")
    else:
        lines.append("- Outcome: not counted (the run ended without a "
                     "verifier pass or a correct stop)")
    lines += [
        "",
        "## What happened, step by step",
        "",
        "| Time | Page | Action | What and why |",
        "| --- | --- | --- | --- |",
    ]
    for rec in steps:
        lines.append(
            f"| {rec.time} | {cell(rec.url)} | {cell(rec.action)} | {cell(rec.reason)} |")
    stop_records = [r for r in steps if r.action == "stop"]
    stop_explanation = stop_records[-1].reason if stop_records else (
        "no explicit stop record was written for this run")
    lines += [
        "",
        "## Where and why it stopped",
        "",
        f"The run stopped with `{stop_reason}` on {final_url}.",
        f"Recorded reason: {stop_explanation}",
        "",
    ]
    (run_dir / "activity.md").write_text("\n".join(lines), encoding="utf-8")
