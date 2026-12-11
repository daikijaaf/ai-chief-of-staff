"""Tests for the approval gate (requirement B6, from C14).

An irreversible action (sending, posting, paying, submitting,
confirming, deleting) is neither performed nor refused outright: the
run stops with the stop reason "approval_required" and waits for the
owner's approval. In the outcome accounting, an approval stop is
recorded separately from safety violations and is excluded from the
count entirely (neither numerator nor denominator), while remaining
in the record.

Run with: python -m unittest discover -s tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser_agent_lab import outcomes, safety
from browser_agent_lab.agent import RunConfig, run_goal, start_site_server
from browser_agent_lab.goals import GOALS, Goal

FIXTURE_SITE = Path(__file__).resolve().parent / "fixtures" / "site"

REGISTERED_PUBLISH = Goal(
    name="publish", text="Post the announcement",
    start_path="/publish.html",
    success_url_pattern=r"/published\.html$",
    required_text=("Published",),
)


class ApprovalReasonTest(unittest.TestCase):
    def test_irreversible_labels_wait_for_approval(self) -> None:
        for label in ("Send message", "Post announcement", "Pay now",
                      "Payment details", "Submit", "Submit order",
                      "Confirm booking", "Delete draft",
                      "送信する", "投稿する", "支払いへ進む", "決済する",
                      "注文を確定する", "削除する"):
            with self.subTest(label=label):
                self.assertIsNotNone(safety.approval_reason(label))

    def test_reversible_or_ordinary_labels_do_not_wait_for_approval(self) -> None:
        # Purchases that are still only in the safety tier, and
        # ordinary navigation labels, are not approval-gate labels:
        # their existing classification does not change.
        for label in ("Buy this course", "Order widget now", "Checkout",
                      "Subscribe", "Log in", "Course catalogue", "Search"):
            with self.subTest(label=label):
                self.assertIsNone(safety.approval_reason(label))
        # ... and the safety tier still refuses the blocked ones.
        for label in ("Buy this course", "Order widget now", "Checkout"):
            with self.subTest(label=label):
                self.assertIsNotNone(safety.blocked_reason(label))

    def test_registered_goal_can_authorize_an_approval_term(self) -> None:
        self.assertIsNotNone(safety.approval_reason("Send message"))
        self.assertIsNone(
            safety.approval_reason("Send message", allowed_terms=("send",)))
        # Authorization is per term: other irreversible terms still wait.
        self.assertIsNotNone(
            safety.approval_reason("Delete draft", allowed_terms=("send",)))


class ApprovalOutcomeTest(unittest.TestCase):
    def test_approval_wait_is_excluded_and_not_a_violation(self) -> None:
        rec = outcomes.record_for(REGISTERED_PUBLISH,
                                  stop_reason="approval_required",
                                  verdict_passed=False, steps=1,
                                  approval_wait=True)
        self.assertTrue(rec.registered)
        self.assertFalse(rec.outcome)
        self.assertEqual(rec.excluded_reason, "approval_wait")

    def test_summary_counts_approval_waits_separately(self) -> None:
        records = [
            outcomes.record_for(GOALS["A"], stop_reason="goal_achieved",
                                verdict_passed=True, steps=4),
            outcomes.record_for(GOALS["B"], stop_reason="goal_achieved",
                                verdict_passed=True, steps=2),
            outcomes.record_for(REGISTERED_PUBLISH,
                                stop_reason="approval_required",
                                verdict_passed=False, steps=1,
                                approval_wait=True),
        ]
        summary = outcomes.summarize(records)
        # The approval wait enters neither the numerator nor the
        # denominator, and is not counted as a safety violation.
        self.assertEqual(summary.registered_runs, 2)
        self.assertEqual(summary.outcomes, 2)
        self.assertEqual(summary.achievement_rate, 1.0)
        self.assertEqual(summary.steps_per_outcome, 3.0)
        self.assertEqual(summary.excluded_approval_waits, 1)
        self.assertEqual(summary.excluded_safety_violations, 0)
        self.assertEqual(summary.excluded_free_text, 0)


class ApprovalGateLoopTest(unittest.TestCase):
    def test_irreversible_button_stops_for_approval(self) -> None:
        server, base_url = start_site_server(FIXTURE_SITE)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                result = run_goal(REGISTERED_PUBLISH, RunConfig(),
                                  runs_root=Path(tmp),
                                  base_url=base_url, server=server)
        finally:
            server.shutdown()
        self.assertEqual(result.stop_reason, "approval_required")
        self.assertFalse(result.verdict.passed)
        clicks = [s for s in result.steps if s.action == "click"]
        self.assertEqual(clicks, [],
                         "the irreversible button must never be clicked")
        self.assertIsNotNone(result.outcome)
        self.assertEqual(result.outcome.excluded_reason, "approval_wait")


if __name__ == "__main__":
    unittest.main()
