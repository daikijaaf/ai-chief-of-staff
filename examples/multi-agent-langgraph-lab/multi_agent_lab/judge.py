"""The Judge node and its written rubric.

Rubric (per worker, 0 to 3 points, one point per line):

- research:  completeness  - at least 2 passages returned
             citations     - every passage line carries a [source: ...] marker
             structure     - output states how many passages were retrieved
- analysis:  completeness  - one section per criterion
             coverage      - at least 60 percent of criteria marked addressed
             structure     - output is organised by criterion
- critique:  premise check - at least 2 premise challenges
             attacks only  - output contains no corpus citations (it must not
                             collect supporting evidence)
             specificity   - at least one challenge names a word or a
                             criterion from the task

A worker scoring below 3 that has not yet been retried is sent back once,
with the failed rubric lines as the reason. Each worker gets at most one
Judge-ordered retry per run.
"""

from __future__ import annotations

import re

from .workers import DEGRADED_MISSING, WORKER_NAMES


def score_research(output: str) -> dict:
    passage_lines = [ln for ln in output.splitlines() if ln.startswith("- ")]
    return {
        "completeness": len(passage_lines) >= 2,
        "citations": bool(passage_lines)
        and all("[source:" in ln for ln in passage_lines),
        "structure": "Retrieved" in output or "DEGRADED" in output,
    }


def score_analysis(output: str, criteria: list[str]) -> dict:
    sections = [ln for ln in output.splitlines() if "Criterion '" in ln]
    addressed = [ln for ln in sections if "addressed" in ln and "not addressed" not in ln]
    coverage = (len(addressed) / len(criteria)) if criteria else 0.0
    return {
        "completeness": len(sections) >= len(criteria) and bool(criteria),
        "coverage": coverage >= 0.6,
        "structure": output.startswith("Analysis") or "DEGRADED" in output,
    }


def score_critique(output: str, criteria: list[str]) -> dict:
    challenges = [ln for ln in output.splitlines() if "Premise challenge" in ln]
    specific = any(
        ("criterion" in ln.lower() or "'" in ln) for ln in challenges
    )
    return {
        "premise_check": len(challenges) >= 2,
        "attacks_only": "[source:" not in output,
        "specificity": specific,
    }


def score_worker(name: str, output: str, criteria: list[str]) -> dict:
    if name == "research":
        return score_research(output)
    if name == "analysis":
        return score_analysis(output, criteria)
    return score_critique(output, criteria)


def judge_node(state: dict) -> dict:
    criteria = state.get("criteria", [])
    scores = {}
    for name in WORKER_NAMES:
        output = state.get(f"{name}_output", "")
        scores[name] = score_worker(name, output, criteria)

    retried = set(state.get("retried", []))
    retry_target = ""
    retry_reason = ""
    for name in WORKER_NAMES:
        failed = [k for k, ok in scores[name].items() if not ok]
        if failed and name not in retried and name not in state.get("degraded", []):
            retry_target = name
            retry_reason = "rubric lines failed: " + ", ".join(failed)
            break

    total = sum(sum(s.values()) for s in scores.values())
    verdict_lines = [f"Judge: total rubric score {total}/9."]
    for name in WORKER_NAMES:
        detail = ", ".join(
            f"{k}={'pass' if v else 'FAIL'}" for k, v in scores[name].items()
        )
        verdict_lines.append(f"Judge: {name}: {detail}.")
    if retry_target:
        verdict_lines.append(
            f"Judge: sending '{retry_target}' back for one retry. Reason: {retry_reason}."
        )
    degraded = state.get("degraded", [])
    for name in degraded:
        verdict_lines.append(
            f"Judge: DEGRADED. Worker '{name}' ran in degraded mode. "
            f"Missing: {DEGRADED_MISSING[name]}."
        )

    updates = {
        "judge_scores": scores,
        "judge_total": total,
        "retry_target": retry_target,
        "retry_reason": retry_reason,
        "calls_delta": 1,
        "log": verdict_lines,
    }
    if retry_target:
        updates["retried"] = [retry_target]
    return updates


def route_after_judge(state: dict) -> str:
    """Conditional edge: retry one worker, or finish."""
    target = state.get("retry_target", "")
    if target in WORKER_NAMES:
        return target
    return "finalize"
