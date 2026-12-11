"""Planner interface and the rule-based planner.

The agent loop only talks to the Planner interface below. A language model
planner can replace RuleBasedPlanner by implementing the same plan()
method: it receives the same Observation and must return the same Action
objects, so the stopping conditions, safety gates, logging, and verifier
around it do not change.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Protocol

STOPWORDS = {
    "find", "the", "a", "an", "and", "on", "of", "to", "open", "page",
    "please", "me", "show", "get", "go",
}


@dataclass
class Element:
    index: int
    tag: str
    label: str
    href: str | None = None
    input_type: str | None = None


@dataclass
class Observation:
    url: str
    title: str
    text: str
    elements: list[Element] = field(default_factory=list)


@dataclass
class Action:
    kind: str  # "click", "fill_search", or "none"
    element_index: int | None = None
    label: str = ""
    text: str = ""  # text to type for fill_search
    reason: str = ""


class Planner(Protocol):
    def plan(self, observation: Observation, goal_text: str, visited: set[str],
             searched: bool) -> Action:
        ...


def goal_tokens(goal_text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", goal_text.lower())
    return [t for t in tokens if t not in STOPWORDS]


def _token_match(goal_token: str, label_token: str) -> bool:
    a = goal_token.rstrip("s")
    b = label_token.rstrip("s")
    if a == b:
        return True
    # opening / open, agents / agent style matches
    return min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a))


def score_label(label: str, tokens: list[str]) -> int:
    label_tokens = re.findall(r"[a-z0-9]+", label.lower())
    score = 0
    for token in tokens:
        if any(_token_match(token, lt) for lt in label_tokens):
            score += 2
    # Bonus for a multi-word phrase from the goal appearing in the label.
    label_low = " " + label.lower() + " "
    for i in range(len(tokens) - 1):
        if f" {tokens[i]} {tokens[i + 1]} " in label_low:
            score += 2
    return score


class RuleBasedPlanner:
    """Transparent keyword planner.

    It scores every interactive element by how many goal words its label
    shares with the goal, prefers elements that lead somewhere new, and
    falls back to a search box when one is present and no link scores.
    Every choice is explainable from the scores, which are written to the
    step log by the agent.
    """

    MIN_SCORE = 2

    def plan(self, observation: Observation, goal_text: str, visited: set[str],
             searched: bool) -> Action:
        tokens = goal_tokens(goal_text)
        best: tuple[int, Element] | None = None
        for el in observation.elements:
            if el.tag == "input":
                continue
            score = score_label(el.label, tokens)
            if el.href and el.href in visited:
                score -= 3  # prefer progress over going back
            if best is None or score > best[0]:
                best = (score, el)

        if best is not None and best[0] >= self.MIN_SCORE:
            score, el = best
            return Action(
                kind="click",
                element_index=el.index,
                label=el.label,
                reason=f"label '{el.label}' scored {score} against goal keywords {tokens}",
            )

        search_box = next(
            (e for e in observation.elements
             if e.tag == "input" and (e.input_type in ("search", "text", None))),
            None,
        )
        if search_box is not None and not searched and tokens:
            return Action(
                kind="fill_search",
                element_index=search_box.index,
                label=search_box.label,
                text=" ".join(tokens[:3]),
                reason="no link scored high enough; using the search box with the top goal keywords",
            )

        return Action(
            kind="none",
            reason=f"no interactive element matched goal keywords {tokens} on this page",
        )
