"""Independent goal verifier.

This module is deliberately separate from the agent and the planner. It
receives only the final URL and the final page text, and checks them
against the goal's success criteria. The agent never grades itself.

PASS is possible only for a registered goal: a goal that carries its
own success criteria (a required URL pattern and/or required page
text). A free-text goal has no verifiable success condition, so the
verifier returns FAIL (unverifiable) for it by default, no matter what
the final page contains (requirement B3). Keyword presence on a page
is not evidence that a goal was achieved.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .goals import Goal


@dataclass
class Verdict:
    passed: bool
    details: list[str]


def verify(goal: Goal, final_url: str, final_text: str) -> Verdict:
    if not goal.success_url_pattern and not goal.required_text:
        return Verdict(
            passed=False,
            details=[
                "unverifiable goal: no registered success criteria, "
                "so the verdict is FAIL by default (keyword presence "
                "is not accepted as evidence of achievement)"
            ],
        )

    details: list[str] = []
    ok = True

    if goal.success_url_pattern:
        if re.search(goal.success_url_pattern, final_url):
            details.append(f"URL matches required pattern {goal.success_url_pattern}")
        else:
            ok = False
            details.append(
                f"URL {final_url} does not match required pattern {goal.success_url_pattern}"
            )
    if goal.required_text:
        for needle in goal.required_text:
            if needle in final_text:
                details.append(f"page contains required text: '{needle}'")
            else:
                ok = False
                details.append(f"page is missing required text: '{needle}'")

    return Verdict(passed=ok, details=details)
