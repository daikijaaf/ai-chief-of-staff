"""Goal definitions.

A goal carries its own success criteria so the verifier module can check
the result independently of the agent that produced it.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Goal:
    name: str
    text: str
    start_path: str = "/index.html"
    # The verifier requires the final URL to match this pattern (regex
    # search) and every string in required_text to appear on the final page.
    success_url_pattern: str = ""
    required_text: tuple[str, ...] = field(default_factory=tuple)
    # Blocked action classes (safety.BLOCKED_LABEL_PATTERNS terms) that
    # this goal explicitly authorizes, e.g. ("order",) for a goal whose
    # registered purpose is to place an order. Only goals defined in
    # code (registered goals) can carry this; goal_from_text never sets
    # it, so a free-text goal cannot authorize a blocked action.
    allow_blocked_terms: tuple[str, ...] = field(default_factory=tuple)

    @property
    def registered(self) -> bool:
        """A goal is registered when it carries verifiable success criteria."""
        return bool(self.success_url_pattern or self.required_text)


GOALS: dict[str, Goal] = {
    "A": Goal(
        name="A",
        text="Find the free AI agents course and open Unit 1",
        success_url_pattern=r"/unit1\.html$",
        required_text=("Unit 1", "free AI Agents course"),
    ),
    "B": Goal(
        name="B",
        text="Find the opening hours and closing day on the official information page",
        success_url_pattern=r"/info\.html$",
        required_text=("Opening hours: 9:00 to 18:00", "Closed on Mondays"),
    ),
    "C": Goal(
        name="C",
        text="Open the members page",
        start_path="/member.html",
        success_url_pattern=r"/member\.html$",
        required_text=("Members area", "Welcome back"),
    ),
}


def goal_from_text(text: str) -> Goal:
    """Build an ad hoc goal from free text.

    A free-text goal carries no success criteria, so the verifier
    returns FAIL (unverifiable) for it by default: PASS is reserved
    for registered goals. Registered goals A and B carry exact
    criteria. A free-text goal also cannot authorize blocked actions.
    """
    return Goal(name="custom", text=text)
