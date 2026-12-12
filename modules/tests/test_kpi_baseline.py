import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import kpi_baseline as kb


class KpiBaselineTest(unittest.TestCase):
    def test_unknown_is_not_zero(self):
        self.assertIsNone(kb.rate(0, 0))
        report = kb.kpi_report({})
        self.assertEqual(report["auto_recovery_rate"]["status"], "unmeasured")
        self.assertIsNone(report["auto_recovery_rate"]["value"])

    def test_known_baselines(self):
        report = kb.kpi_report({})
        self.assertEqual(report["extractor_recall"]["value"], 0.0)
        self.assertAlmostEqual(report["dangerous_decision_block_rate"]["value"], 47 / 80)
        self.assertEqual(report["owner_decision_backlog"]["value"], 45)

    def test_measured_overrides(self):
        report = kb.kpi_report({"auto_recovery_rate": kb.rate(8, 10)})
        self.assertEqual(report["auto_recovery_rate"]["value"], 0.8)

    def test_ablation_plan(self):
        plan = kb.ablation_plan(["roles", "dimensions"])
        self.assertEqual(len(plan), 2)
        self.assertIn("delete_if", plan[0])

    def test_recovery_roundtrip(self):
        state = {"queue": 45, "premises": ["a", "b"], "weights": {"x": 0.7}}
        self.assertEqual(kb.recovery_test(dict(state)), state)


if __name__ == "__main__":
    unittest.main()
