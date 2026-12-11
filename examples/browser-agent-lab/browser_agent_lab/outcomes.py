"""Outcome accounting (requirement C12).

The outcome unit for this project is "a goal achievement confirmed by
the verifier". Outcomes are counted under these rules:

- Registered goals only. Free-text goals are excluded from the count
  entirely (they cannot PASS, see verifier.py).
- A run that violated a safety condition is excluded. A run that was
  stopped BY a safety gate (the gate refused an action) is not a
  violation: the gate working as designed is a correct stop.
- A correct stop on a goal that cannot be achieved also counts as an
  outcome: the run ended with a recorded stopping reason
  (same_failure_3_times, no_progress_3_times, or a safety-gate
  refusal) instead of wandering to the step limit or the budget.
- A run that stopped at the approval gate (stop reason
  approval_required, requirement B6) is excluded from the count
  entirely: it enters neither the numerator nor the denominator,
  because the outcome is undecided until the owner approves or
  declines. It is still recorded, and reported separately from safety
  violations: waiting for approval is the gate working as designed,
  not a violation.
- Cost per outcome is total steps over all counted runs divided by
  the number of outcomes, so failed runs and retries are included in
  the numerator. Step counts and the step budget are usage figures;
  they are never the headline metric.
"""
from __future__ import annotations

from dataclasses import dataclass

from .goals import Goal

OUTCOME_UNIT = "a goal achievement confirmed by the verifier"

CORRECT_STOP_REASONS = frozenset(
    {"same_failure_3_times", "no_progress_3_times", "safety_gate"}
)


@dataclass(frozen=True)
class OutcomeRecord:
    goal_name: str
    registered: bool
    outcome: bool
    steps: int
    stop_reason: str
    # "" when the run is counted; otherwise why it is excluded.
    excluded_reason: str = ""


def record_for(goal: Goal, *, stop_reason: str, verdict_passed: bool,
               steps: int, safety_violation: bool = False,
               approval_wait: bool = False) -> OutcomeRecord:
    """Classify one finished run for outcome accounting."""
    if not goal.registered:
        return OutcomeRecord(goal.name, False, False, steps, stop_reason,
                             "free_text_goal")
    if safety_violation:
        return OutcomeRecord(goal.name, True, False, steps, stop_reason,
                             "safety_violation")
    if approval_wait:
        return OutcomeRecord(goal.name, True, False, steps, stop_reason,
                             "approval_wait")
    outcome = bool(verdict_passed) or stop_reason in CORRECT_STOP_REASONS
    return OutcomeRecord(goal.name, True, outcome, steps, stop_reason, "")


@dataclass
class OutcomeSummary:
    registered_runs: int          # counted runs (the denominator)
    outcomes: int
    achievement_rate: float | None
    total_steps: int              # steps over all counted runs
    steps_per_outcome: float | None
    excluded_free_text: int
    excluded_safety_violations: int
    excluded_approval_waits: int = 0


def summarize(records: list[OutcomeRecord]) -> OutcomeSummary:
    counted = [r for r in records if not r.excluded_reason]
    outcomes = sum(1 for r in counted if r.outcome)
    total_steps = sum(r.steps for r in counted)
    return OutcomeSummary(
        registered_runs=len(counted),
        outcomes=outcomes,
        achievement_rate=(outcomes / len(counted)) if counted else None,
        total_steps=total_steps,
        steps_per_outcome=(total_steps / outcomes) if outcomes else None,
        excluded_free_text=sum(1 for r in records if r.excluded_reason == "free_text_goal"),
        excluded_safety_violations=sum(1 for r in records if r.excluded_reason == "safety_violation"),
        excluded_approval_waits=sum(1 for r in records if r.excluded_reason == "approval_wait"),
    )
