"""Smoke tests. Run with: .venv/bin/python -m unittest discover -s tests -v"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from multi_agent_lab.graph import run_task  # noqa: E402
from multi_agent_lab.single_agent import run_single_agent  # noqa: E402

TASK = "How does hybrid search improve retrieval in a RAG system, and what trade-offs does it introduce?"
CRITERIA = ["hybrid search", "retrieval quality", "trade-offs"]


class SmokeTest(unittest.TestCase):
    def test_normal_run_completes(self):
        state = run_task(TASK, criteria=CRITERIA, thread_id="smoke-normal")
        self.assertTrue(state["final_output"])
        self.assertIn("[source:", state["research_output"])
        self.assertGreaterEqual(state["judge_total"], 6)

    def test_failure_injection_recovers(self):
        state = run_task(
            TASK, criteria=CRITERIA,
            fail_worker="research", fail_mode="once",
            thread_id="smoke-fail-once",
        )
        self.assertTrue(state["final_output"])
        self.assertEqual(state["attempts_delta"]["research"], 2)

    def test_persistent_failure_degrades_but_completes(self):
        state = run_task(
            TASK, criteria=CRITERIA,
            fail_worker="critique", fail_mode="always",
            thread_id="smoke-fail-always",
        )
        self.assertTrue(state["final_output"])
        self.assertIn("critique", state["degraded"])
        self.assertIn("DEGRADED", state["final_output"])

    def test_single_agent_baseline(self):
        out = run_single_agent(TASK, CRITERIA)
        self.assertTrue(out["completed"])
        self.assertEqual(out["call_count"], 1)


if __name__ == "__main__":
    unittest.main()
