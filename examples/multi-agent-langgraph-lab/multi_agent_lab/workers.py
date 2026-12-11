"""The three workers, the planner, and the failure-injection wrapper.

Every worker is a deterministic local function: no network, no API key.

LLM HOOK POINT
--------------
Each worker body is a single function (`_research_body`, `_analysis_body`,
`_critique_body`). To turn a worker into an LLM-backed worker, replace the
body of that one function with a model call that takes the same inputs
(task text, criteria, evidence) and returns a string in the same format.
Nothing else in the graph, the Judge, or the recovery wrapper changes,
because workers are only ever called through `execute_worker`.
"""

from __future__ import annotations

from .corpus import retrieve, tokenize

WORKER_NAMES = ("research", "analysis", "critique")


# --------------------------------------------------------------------------
# Worker bodies (the replaceable parts)
# --------------------------------------------------------------------------

def _research_body(task: str, criteria: list[str], enhanced: bool) -> str:
    top_k = 5 if enhanced else 3
    passages = retrieve(task + " " + " ".join(criteria), top_k=top_k)
    lines = [f"Retrieved {len(passages)} passage(s) for the task."]
    for p in passages:
        lines.append(f"- {p['citation']} {p['text']}")
    return "\n".join(lines)


def _analysis_body(task: str, criteria: list[str], enhanced: bool) -> str:
    top_k = 6 if enhanced else 4
    passages = retrieve(task + " " + " ".join(criteria), top_k=top_k)
    combined = " ".join(p["text"].lower() for p in passages)
    lines = ["Analysis against the task criteria:"]
    for criterion in criteria:
        terms = [t for t in tokenize(criterion) if len(t) > 2]
        hit = next(
            (p for p in passages if any(t in p["text"].lower() for t in terms)),
            None,
        )
        if hit is not None and any(t in combined for t in terms):
            lines.append(
                f"- Criterion '{criterion}': addressed. Evidence {hit['citation']} "
                f"discusses {criterion} directly."
            )
        elif enhanced:
            lines.append(
                f"- Criterion '{criterion}': no direct evidence in the corpus. "
                "Marked as an open gap rather than filled in."
            )
        else:
            lines.append(f"- Criterion '{criterion}': not addressed.")
    return "\n".join(lines)


# Words in a task that carry an unproven claim, with the challenge for each.
_CLAIM_WORDS = {
    "improve": "The task uses 'improve' but names no baseline and no metric, so the improvement claim is unproven as stated.",
    "improves": "The task uses 'improves' but names no baseline and no metric, so the improvement claim is unproven as stated.",
    "best": "The task uses 'best' without stating the comparison set or the criterion, so the ranking claim is undefined.",
    "should": "The task prescribes what 'should' be done without stating whose requirement this is or what happens if it is not done.",
    "needed": "The task calls something 'needed' without stating the condition under which it becomes unnecessary.",
    "needed.": "The task calls something 'needed' without stating the condition under which it becomes unnecessary.",
}


def _critique_body(task: str, criteria: list[str], enhanced: bool) -> str:
    """Attack premises only. This worker never returns supporting evidence."""
    challenges = []
    lowered = task.lower()
    for word, challenge in _CLAIM_WORDS.items():
        if f" {word}" in f" {lowered}" and challenge not in challenges:
            challenges.append(challenge)
    for criterion in criteria:
        challenges.append(
            f"The criterion '{criterion}' is treated as measurable, but the task "
            "states no measurement method and no threshold for it."
        )
    challenges.append(
        "The task statement presupposes the approach it asks about is the right "
        "one; no alternative approach is named or ruled out."
    )
    if not enhanced:
        challenges = challenges[:2]
    lines = ["Premise check (attacks only, no supporting evidence collected):"]
    for i, c in enumerate(challenges, 1):
        lines.append(f"- Premise challenge {i}: {c}")
    return "\n".join(lines)


_BODIES = {
    "research": _research_body,
    "analysis": _analysis_body,
    "critique": _critique_body,
}

# What each worker loses when it runs in degraded mode. The Judge copies
# this into the final report so the gap is named, not hidden.
DEGRADED_MISSING = {
    "research": "full retrieval (degraded run returned a single passage, unranked)",
    "analysis": "criteria-by-criteria comparison (degraded run listed the criteria without assessing them)",
    "critique": "full premise attack (degraded run produced one generic premise note only)",
}


def _degraded_body(name: str, task: str, criteria: list[str]) -> str:
    if name == "research":
        passages = retrieve(task, top_k=1)
        if passages:
            return f"DEGRADED research output. {passages[0]['citation']} {passages[0]['text']}"
        return "DEGRADED research output. No passage retrieved."
    if name == "analysis":
        listed = "; ".join(criteria) if criteria else "no criteria supplied"
        return f"DEGRADED analysis output. Criteria were listed but not assessed: {listed}."
    return (
        "DEGRADED critique output. Premise challenge 1: the task statement was "
        "not fully checked; its premises are unverified."
    )


# --------------------------------------------------------------------------
# Execution wrapper: failure injection, one retry, then degraded mode
# --------------------------------------------------------------------------

class WorkerFailure(RuntimeError):
    pass


def execute_worker(name: str, state: dict) -> dict:
    """Run one worker under the recovery policy.

    Policy: try once. On failure, retry that worker only. On a second
    failure, run the worker in degraded mode and record it as degraded.
    Returns the state updates for this worker.
    """
    task = state["task"]
    criteria = state.get("criteria", [])
    fail_mode = state.get("fail_mode", "")  # "" | "once" | "always"
    fail_worker = state.get("fail_worker", "")
    enhanced = state.get("retry_target", "") == name
    log = []
    attempts = 0
    last_error = ""

    for attempt in (1, 2):
        attempts = attempt
        try:
            if fail_worker == name and (
                fail_mode == "always" or (fail_mode == "once" and attempt == 1)
            ):
                raise WorkerFailure(f"injected failure in worker '{name}' (attempt {attempt})")
            output = _BODIES[name](task, criteria, enhanced)
            log.append(f"worker {name}: attempt {attempt} succeeded")
            return {
                f"{name}_output": output,
                "attempts_delta": {name: attempts},
                "calls_delta": attempts,
                "log": log,
            }
        except Exception as exc:  # noqa: BLE001 - recovery policy handles all failures
            last_error = str(exc)
            log.append(f"worker {name}: attempt {attempt} FAILED ({last_error})")

    # Second failure: degraded mode, and say so in the output itself.
    output = _degraded_body(name, task, criteria)
    log.append(f"worker {name}: running in DEGRADED mode after 2 failures")
    return {
        f"{name}_output": output,
        "attempts_delta": {name: attempts + 1},
        "calls_delta": attempts + 1,
        "degraded": [name],
        "log": log,
    }


def planner_node(state: dict) -> dict:
    """Fixed planner: attach the task's criteria. It does not decompose the
    task into worker assignments, because the worker roles are fixed."""
    criteria = state.get("criteria") or _default_criteria(state["task"])
    return {
        "criteria": criteria,
        "calls_delta": 1,
        "log": [f"planner: criteria fixed as {criteria}"],
    }


def _default_criteria(task: str) -> list[str]:
    """Fallback criteria when the caller did not supply any: the three
    aspects every research output in this lab is judged on."""
    return ["evidence quality", "trade-offs", "measurement"]


def make_worker_node(name: str):
    def node(state: dict) -> dict:
        return execute_worker(name, state)

    node.__name__ = f"{name}_node"
    return node
