import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import acceleration as A


class TestAcceleration(unittest.TestCase):
    def test_parallel_waves_respect_dependencies(self):
        plan = A.parallel_plan([
            {"id": "a"}, {"id": "b"}, {"id": "c", "depends_on": ["a"]}])
        self.assertEqual(plan["waves"][0], ["a", "b"])
        self.assertIsNone(plan["speedup_claim"])

    def test_depth_allocation(self):
        self.assertEqual(A.credibility_depth(0.3, 1, 0.9, 0.5, 60)
                         ["depth"], "deep")
        self.assertEqual(A.credibility_depth(0.95, 1, 0.1, 0.1, 60)
                         ["depth"], "light")

    def test_small_loop_and_competition(self):
        self.assertEqual(A.small_proof_loop(
            [{"id": "x", "minutes": 60}, {"id": "y", "minutes": 5}])
            ["first"], "y")
        c = A.competition([{"id": "a", "evidence": 0.9},
                           {"id": "b", "evidence": 0.4}])
        self.assertEqual(c["winner"], "a")
        self.assertEqual(c["minority_kept"], ["b"])

    def test_mass_and_trained_gates(self):
        self.assertEqual(A.mass_generation_plan(1000, 0.01, 5)
                         ["affordable"], 500)
        self.assertFalse(A.trained_model_gate(0.5, 0.9, n=50)["promote"])
        self.assertTrue(A.trained_model_gate(0.5, 0.9, n=500)["promote"])

    def test_cache_dedupe(self):
        cache = A.DedupeCache()
        calls = []
        v1, hit1 = cache.get_or_compute({"a": 1},
                                        lambda: calls.append(1) or 7)
        v2, hit2 = cache.get_or_compute({"a": 1},
                                        lambda: calls.append(1) or 7)
        self.assertEqual((v1, v2, hit1, hit2), (7, 7, False, True))
        self.assertEqual(len(calls), 1)

    def test_adaptive_and_fast_failure(self):
        self.assertLess(A.adaptive_interval(4), A.adaptive_interval(0.5))
        self.assertEqual(A.adaptive_interval(0), 360)
        self.assertTrue(A.fast_failure("b", 0.9)["discard"])
        self.assertFalse(A.fast_failure("b", 0.5)["discard"])

    def test_third_party_and_correction_and_unmeasured(self):
        self.assertFalse(A.parallel_third_party(
            [{"family": "x", "score": 1}, {"family": "x", "score": 1}])
            ["valid"])
        self.assertTrue(A.parallel_third_party(
            [{"family": "x", "score": 1}, {"family": "y", "score": 0}])
            ["valid"])
        self.assertLess(A.immediate_correction(0.8, "overturned")
                        ["weight"], 0.8)
        order = A.measure_unmeasured_first([
            {"id": "done", "measured": True, "weight": 0.9},
            {"id": "hole", "measured": False, "weight": 0.1}])
        self.assertEqual(order["order"][0], "hole")

    def test_twelve_methods(self):
        self.assertEqual(len(A.METHODS), 12)


    def test_evolution_cycle_fastest_minimum(self):
        ok = {"id": "a", "evidence": 1, "premise_fates": 1,
              "counterargument": 1, "proof_holes_closed": 1,
              "measured_minutes": 10}
        skip = dict(ok, id="b", evidence=0, measured_minutes=1)
        self.assertTrue(A.evolution_cycle(ok)["evolution"])
        self.assertFalse(A.evolution_cycle(skip)["evolution"])
        self.assertEqual(A.fastest_cycle([ok, skip])["fastest"], "a")
        self.assertIsNone(A.fastest_cycle([skip])["fastest"])


if __name__ == "__main__":
    unittest.main()
