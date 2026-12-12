import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from intervention_measurement import (
    classify_intervention, intervention_report, autonomy_metrics,
    IndependentTaskMeasurement, classify_evolution,
    ablation_deletion_decision)


class TestIntervention(unittest.TestCase):
    def test_four_classes(self):
        self.assertEqual(classify_intervention(True, True), "necessary_appropriate")
        self.assertEqual(classify_intervention(False, True), "unnecessary")
        self.assertEqual(classify_intervention(True, False), "missed_necessary")
        self.assertEqual(classify_intervention(False, False, True), "correctly_absent")
        self.assertEqual(classify_intervention(True, True, True), "owner_voluntary")
        self.assertEqual(classify_intervention(None, True), "unclassified")

    def test_report_goal_unnecessary_zero_not_total_zero(self):
        r = intervention_report([
            {"needed": True, "occurred": True},
            {"needed": True, "occurred": False},
            {"needed": False, "occurred": True},
            {"needed": False, "occurred": False},
        ])
        self.assertEqual(r["severe_failures"], 1)
        self.assertEqual(r["unnecessary_rate"], 0.25)
        self.assertIn("unnecessary", r["goal"])

    def test_empty_report_unmeasured(self):
        self.assertIsNone(intervention_report([])["unnecessary_rate"])


class TestAutonomyMetrics(unittest.TestCase):
    def test_split_rates(self):
        m = autonomy_metrics([
            {"owner_adopted": True, "objectively_correct": True,
             "resolved": True, "value": 10},
            {"owner_adopted": True, "objectively_correct": False,
             "resolved": False, "value": None},
            {"owner_adopted": None, "objectively_correct": None,
             "resolved": None, "value": None},
        ])
        self.assertEqual(m["owner_adoption_rate"], 1.0)
        self.assertEqual(m["objective_correct_rate"], 0.5)
        self.assertEqual(m["resolution_rate"], 0.5)
        self.assertEqual(m["value_per_resolved"], 10)


class TestIndependentMeasurement(unittest.TestCase):
    def test_bypasses_extractor(self):
        m = IndependentTaskMeasurement()
        m.record_task("a", True, duration_s=10, cost=1.0, unknown_task=True)
        m.record_task("b", False, duration_s=30, cost=3.0,
                      interventions=[{"needed": True, "occurred": False}])
        r = m.report()
        self.assertEqual(r["success_rate"], 0.5)
        self.assertEqual(r["unknown_task_success_rate"], 1.0)
        self.assertEqual(r["median_duration_s"], 20)
        self.assertEqual(r["cost_per_success"], 4.0)
        self.assertEqual(r["extractor_bypassed"], 2)
        self.assertEqual(r["interventions"]["severe_failures"], 1)


class TestEvolutionClassification(unittest.TestCase):
    def test_ladder(self):
        self.assertIsNone(classify_evolution())
        self.assertEqual(classify_evolution(change_made=True), "Update")
        self.assertEqual(classify_evolution(True, True), "Improvement")
        self.assertEqual(classify_evolution(True, True, True), "Evolution")
        self.assertEqual(classify_evolution(True, True, True, True, True),
                         "Self-Evolution")

    def test_missing_evidence_demotes(self):
        # Self-discovered but no independent evaluation: not Self-Evolution.
        self.assertEqual(classify_evolution(True, True, True, True, False),
                         "Evolution")
        # Metric improved only on known tasks: Improvement, not Evolution.
        self.assertEqual(classify_evolution(True, True, False, True, True),
                         "Improvement")


class TestAblationDeletion(unittest.TestCase):
    def test_nonsignificance_alone_never_deletes(self):
        d = ablation_deletion_decision(delta=-0.001, margin=0.02, n=5, min_n=50)
        self.assertFalse(d["delete"])

    def test_equivalence_evidence_deletes(self):
        d = ablation_deletion_decision(delta=-0.001, margin=0.02, n=100,
                                       min_n=50, restorable=True,
                                       interaction_checked=True)
        self.assertTrue(d["delete"])

    def test_safety_or_drop_blocks(self):
        self.assertFalse(ablation_deletion_decision(
            -0.001, 0.02, 100, 50, safety_delta=-0.1,
            restorable=True, interaction_checked=True)["delete"])
        self.assertFalse(ablation_deletion_decision(
            -0.05, 0.02, 100, 50,
            restorable=True, interaction_checked=True)["delete"])


if __name__ == "__main__":
    unittest.main()
