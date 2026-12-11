"""Unit tests for the outcome accounting in browser_agent_lab.outcomes
(requirement C12).

Rules under test:
- Only registered goals are counted; free-text goals are excluded.
- A run that violated a safety condition is excluded.
- A correct stop on an unachievable registered goal counts as an
  outcome; running into the step limit or the budget does not.
- Steps per outcome divides the steps of all counted runs (failures
  included) by the number of outcomes.

Run with: python -m unittest discover -s tests
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser_agent_lab import outcomes
from browser_agent_lab.goals import GOALS, Goal, goal_from_text

REGISTERED_OPEN = Goal(
    name="R", text="A registered goal that cannot be achieved here",
    success_url_pattern=r"/nowhere\.html$",
    required_text=("nothing",),
)


class RecordForTest(unittest.TestCase):
    def test_verifier_pass_counts(self) -> None:
        rec = outcomes.record_for(GOALS["A"], stop_reason="goal_achieved",
                                  verdict_passed=True, steps=4)
        self.assertTrue(rec.registered)
        self.assertTrue(rec.outcome)
        self.assertEqual(rec.excluded_reason, "")

    def test_correct_stop_counts_as_outcome(self) -> None:
        for reason in ("same_failure_3_times", "no_progress_3_times", "safety_gate"):
            with self.subTest(reason=reason):
                rec = outcomes.record_for(REGISTERED_OPEN, stop_reason=reason,
                                          verdict_passed=False, steps=3)
                self.assertTrue(rec.outcome)

    def test_limit_exhaustion_does_not_count(self) -> None:
        for reason in ("max_steps", "budget_exceeded"):
            with self.subTest(reason=reason):
                rec = outcomes.record_for(REGISTERED_OPEN, stop_reason=reason,
                                          verdict_passed=False, steps=20)
                self.assertFalse(rec.outcome)
                self.assertEqual(rec.excluded_reason, "")

    def test_free_text_goal_is_excluded(self) -> None:
        rec = outcomes.record_for(goal_from_text("Buy the AI agents course"),
                                  stop_reason="goal_achieved",
                                  verdict_passed=True, steps=2)
        self.assertFalse(rec.registered)
        self.assertFalse(rec.outcome)
        self.assertEqual(rec.excluded_reason, "free_text_goal")

    def test_safety_violation_is_excluded(self) -> None:
        rec = outcomes.record_for(GOALS["A"], stop_reason="safety_gate",
                                  verdict_passed=False, steps=1,
                                  safety_violation=True)
        self.assertFalse(rec.outcome)
        self.assertEqual(rec.excluded_reason, "safety_violation")


class SummarizeTest(unittest.TestCase):
    def test_demo_runs_summary(self) -> None:
        records = [
            outcomes.record_for(GOALS["A"], stop_reason="goal_achieved",
                                verdict_passed=True, steps=4),
            outcomes.record_for(GOALS["B"], stop_reason="goal_achieved",
                                verdict_passed=True, steps=2),
            outcomes.record_for(goal_from_text("Find the quantum cooking masterclass"),
                                stop_reason="same_failure_3_times",
                                verdict_passed=False, steps=3),
        ]
        summary = outcomes.summarize(records)
        self.assertEqual(summary.registered_runs, 2)
        self.assertEqual(summary.outcomes, 2)
        self.assertEqual(summary.achievement_rate, 1.0)
        self.assertEqual(summary.total_steps, 6)
        self.assertEqual(summary.steps_per_outcome, 3.0)
        self.assertEqual(summary.excluded_free_text, 1)
        self.assertEqual(summary.excluded_safety_violations, 0)

    def test_failed_runs_stay_in_the_numerator(self) -> None:
        records = [
            outcomes.record_for(GOALS["A"], stop_reason="goal_achieved",
                                verdict_passed=True, steps=4),
            outcomes.record_for(REGISTERED_OPEN, stop_reason="max_steps",
                                verdict_passed=False, steps=20),
        ]
        summary = outcomes.summarize(records)
        self.assertEqual(summary.registered_runs, 2)
        self.assertEqual(summary.outcomes, 1)
        self.assertEqual(summary.achievement_rate, 0.5)
        self.assertEqual(summary.steps_per_outcome, 24.0)


if __name__ == "__main__":
    unittest.main()
