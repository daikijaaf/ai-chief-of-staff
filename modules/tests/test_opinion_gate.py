import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import opinion_gate as og

class OpinionGateTest(unittest.TestCase):
    def test_proliferation_frozen_without_proof(self):
        self.assertFalse(og.proliferation_allowed("skill")["allowed"])
        self.assertFalse(og.proliferation_allowed(
            "role", proof_hole="link")["allowed"])
    def test_proliferation_allowed_with_all(self):
        self.assertTrue(og.proliferation_allowed(
            "gate", "link hit", "hit rate n>=100",
            "owner outcomes")["allowed"])
    def test_degree_demoted_uncalibrated(self):
        r = og.degree_report("soul", 81)
        self.assertEqual(r["status"], "demoted")
        r = og.degree_report("proof", 31, "weakest link",
                             "field accuracy", "holdout")
        self.assertEqual(r["status"], "capability")
    def test_synthetic_training_blocked(self):
        self.assertFalse(og.training_allowed(0)["allowed"])
        self.assertFalse(og.training_allowed(49)["allowed"])
        self.assertTrue(og.training_allowed(50)["allowed"])
    def test_autonomy_scoped_by_competence(self):
        self.assertEqual(og.autonomy_scope(0.31, True), "shadow")
        self.assertEqual(og.autonomy_scope(0.31, False), "owner")
        self.assertEqual(og.autonomy_scope(0.9, True), "autonomous")
        self.assertEqual(og.autonomy_scope(0.99, False),
                         "owner-confirm")
    def test_cycle_needs_falsifiable_external(self):
        self.assertFalse(og.cycle_worth_running()["run"])
        self.assertFalse(og.cycle_worth_running("x")["run"])
        self.assertTrue(og.cycle_worth_running("x", "labels")["run"])
    def test_link_hit_identifiable_only_with_correct(self):
        self.assertFalse(og.link_hit_rate(0, 11)["identifiable"])
        r = og.link_hit_rate(90, 10)
        self.assertTrue(r["identifiable"])
        self.assertAlmostEqual(r["hit_rate"], 0.9)

if __name__ == "__main__":
    unittest.main()
