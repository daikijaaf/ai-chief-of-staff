"""Regression tests for the three defects reproduced by an external
review on 2026-12-06 (requirements B1 to B4):

1. A button outside the blocked label patterns ("Order widget now",
   a no-op button) was clicked repeatedly until the step budget ran
   out, because clicks that did not change the page were not counted
   as failures.
2. A free-text goal ("Buy the AI agents course") returned PASS from
   the verifier's keyword check even though nothing was bought or
   verified.
3. Navigation toward a host outside the allowlist must stop the run.

The fixture pages live in tests/fixtures/site/ and are served by the
same local server helper as the demo site.

Run with: python -m unittest discover -s tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser_agent_lab.agent import RunConfig, run_goal, start_site_server
from browser_agent_lab.goals import Goal, goal_from_text
from browser_agent_lab.verifier import verify

FIXTURE_SITE = Path(__file__).resolve().parent / "fixtures" / "site"


def _run_fixture(goal: Goal):
    server, base_url = start_site_server(FIXTURE_SITE)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            return run_goal(goal, RunConfig(), runs_root=Path(tmp),
                            base_url=base_url, server=server)
    finally:
        server.shutdown()


class OrderWidgetNowTest(unittest.TestCase):
    """Defect 1a: a purchase button outside the old blocked patterns."""

    def test_order_button_is_refused_at_the_safety_gate(self) -> None:
        goal = Goal(name="order-widget", text="Order widget now",
                    start_path="/order.html")
        result = _run_fixture(goal)
        self.assertEqual(result.stop_reason, "safety_gate")
        self.assertFalse(result.verdict.passed)
        clicks = [s for s in result.steps if s.action == "click"]
        self.assertEqual(clicks, [], "the blocked button must never be clicked")


class NoProgressStopTest(unittest.TestCase):
    """Defect 1b: a harmless no-op button clicked forever (B1)."""

    def test_repeated_no_change_clicks_stop_the_run(self) -> None:
        goal = Goal(name="widget-details", text="Open the widget details",
                    start_path="/details.html")
        result = _run_fixture(goal)
        self.assertEqual(result.stop_reason, "no_progress_3_times")
        self.assertFalse(result.verdict.passed)
        clicks = [s for s in result.steps if s.action == "click"]
        self.assertEqual(len(clicks), 3,
                         "the run must stop after 3 no-progress actions, "
                         "not at the budget or the step limit")


class FreeTextGoalTest(unittest.TestCase):
    """Defect 2: a free-text goal must never PASS (B3)."""

    def test_verifier_never_passes_a_free_text_goal(self) -> None:
        goal = goal_from_text("Buy the AI agents course")
        verdict = verify(
            goal,
            "http://127.0.0.1:9/course-ai-agents.html",
            "AI Agents Fundamentals. Buy the AI agents course here.",
        )
        self.assertFalse(verdict.passed)

    def test_free_text_purchase_goal_does_not_pass_in_the_browser(self) -> None:
        server, base_url = start_site_server()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                result = run_goal(
                    goal_from_text("Buy the AI agents course"),
                    RunConfig(), runs_root=Path(tmp),
                    base_url=base_url, server=server,
                )
        finally:
            server.shutdown()
        self.assertFalse(result.verdict.passed)


class ExternalNavigationTest(unittest.TestCase):
    """Defect 3: a link that leaves the allowlist stops the run (B4)."""

    def test_external_link_is_refused(self) -> None:
        goal = Goal(name="partner", text="Open the example partner site",
                    start_path="/external.html")
        result = _run_fixture(goal)
        self.assertEqual(result.stop_reason, "safety_gate")
        self.assertFalse(result.verdict.passed)


if __name__ == "__main__":
    unittest.main()
