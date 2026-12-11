"""Test for the per-run activity record (requirement B7, from C14).

Every run writes a human-readable activity.md into its run directory:
the time, the pages opened, the actions taken, the verifier's result,
and where and why the run stopped.

Run with: python -m unittest discover -s tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from browser_agent_lab.agent import RunConfig, run_goal, start_site_server
from browser_agent_lab.goals import GOALS


class ActivityRecordTest(unittest.TestCase):
    def test_activity_record_is_written_per_run(self) -> None:
        server, base_url = start_site_server()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                result = run_goal(GOALS["B"], RunConfig(),
                                  runs_root=Path(tmp),
                                  base_url=base_url, server=server)
                activity = result.run_dir / "activity.md"
                self.assertTrue(
                    activity.exists(),
                    "every run writes activity.md in its run directory")
                text = activity.read_text(encoding="utf-8")
        finally:
            server.shutdown()
        self.assertIn(GOALS["B"].text, text)          # the goal
        self.assertIn("Started:", text)               # the time
        self.assertIn("/info.html", text)             # the pages opened
        self.assertIn("goal_achieved", text)          # where it stopped
        self.assertIn("Verifier: PASS", text)         # the verdict
        self.assertIn("counted as an outcome", text)  # the outcome line


if __name__ == "__main__":
    unittest.main()
