"""Loop-level tests for session reuse (requirement B5, from C14).

The practice site has a login page and a members page. With a
persistent browser profile, the first run logs in with the practice
site's dummy credentials; the second run, opened after the first
run's profile was closed, reaches the members page on the session
stored in the profile, without logging in again.

Run with: python -m unittest discover -s tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser_agent_lab.agent import RunConfig, run_goal, start_site_server
from browser_agent_lab.goals import GOALS


class SessionReuseTest(unittest.TestCase):
    def test_second_run_reuses_the_login_session(self) -> None:
        server, base_url = start_site_server()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                config = RunConfig(profile_dir=str(Path(tmp) / "profile"),
                                   auto_login=True)
                runs_root = Path(tmp) / "runs"
                first = run_goal(GOALS["C"], config, runs_root=runs_root,
                                 base_url=base_url, server=server)
                # The first run's persistent context is closed inside
                # run_goal. The second run opens the same profile again.
                second = run_goal(GOALS["C"], config, runs_root=runs_root,
                                  base_url=base_url, server=server)
        finally:
            server.shutdown()

        # First run: no session existed, so the session helper logged in.
        self.assertTrue(first.verdict.passed, first.verdict.details)
        self.assertEqual(first.stop_reason, "goal_achieved")
        self.assertEqual([s.action for s in first.steps if s.action == "login"],
                         ["login"])
        self.assertFalse(any(s.action == "session_reused" for s in first.steps))

        # Second run: the members page is reached on the stored
        # session, and no login is performed.
        self.assertTrue(second.verdict.passed, second.verdict.details)
        self.assertEqual(second.stop_reason, "goal_achieved")
        self.assertFalse(any(s.action == "login" for s in second.steps),
                         "the second run must not log in again")
        self.assertEqual(
            [s.action for s in second.steps if s.action == "session_reused"],
            ["session_reused"])

    def test_members_page_is_not_reached_without_a_session(self) -> None:
        # Goal C without --login and without a profile: the members
        # page shows no member content, so the verifier cannot pass.
        server, base_url = start_site_server()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                result = run_goal(GOALS["C"], RunConfig(max_steps=6),
                                  runs_root=Path(tmp),
                                  base_url=base_url, server=server)
        finally:
            server.shutdown()
        self.assertFalse(result.verdict.passed)
        self.assertNotEqual(result.stop_reason, "goal_achieved")


if __name__ == "__main__":
    unittest.main()
