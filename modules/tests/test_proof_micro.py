import os, sys, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from proof_micro import (MicroCycle, MicroLoop, micro_plan,
                         benchmark_micro, choose_tier, TIERS_S, STAGES)

def jobs(n=10):
    return {f"j{i}": (lambda i=i: i) for i in range(n)}

class ProofMicroTest(unittest.TestCase):
    def test_plan_tiers_all_under_15min(self):
        for tier in TIERS_S:
            plan = micro_plan(tier)
            self.assertEqual([p["stage"] for p in plan], list(STAGES))
            self.assertAlmostEqual(sum(p["budget_s"] for p in plan),
                                   tier, places=0)
            self.assertLess(tier, 900)
        with self.assertRaises(ValueError):
            micro_plan(900)

    def test_cycle_gates_and_timing(self):
        rec = MicroCycle("paraphrase-blind", "paraphrase", "proxy",
                         budget_s=30).run(jobs(50), score=55)
        self.assertTrue(rec["gate_pass"])
        self.assertTrue(rec["within_budget"])
        self.assertEqual(rec["evidence_delta"], 50)
        self.assertEqual(set(rec["stage_s"]), set(STAGES))
        self.assertIsNotNone(rec["degree"])

    def test_proxy_cannot_claim_human_gold(self):
        rec = MicroCycle("human-labels", "human_gold", "proxy",
                         budget_s=30).run(jobs(), score=90)
        self.assertFalse(rec["gate_pass"])
        self.assertFalse(rec["claim"])
        self.assertIsNone(rec["degree"])

    def test_errors_block_gate(self):
        j = jobs(5); j["bad"] = lambda: 1 / 0
        rec = MicroCycle("x", "paraphrase", "proxy",
                         budget_s=30).run(j, score=55)
        self.assertIn("bad", rec["errors"])
        self.assertFalse(rec["gate_pass"])

    def test_loop_empty_spin_stops(self):
        empty = lambda: (MicroCycle("h", "paraphrase", "proxy",
                                     budget_s=30), {}, None)
        out = MicroLoop().run([empty(), empty(), empty()])
        self.assertEqual(out["cycles_run"], 2)  # stopped, not 3
        self.assertEqual(out["claims"], 0)

    def test_loop_reports_measured_cycle_time(self):
        cyc = lambda: (MicroCycle("h", "paraphrase", "proxy",
                                   budget_s=30), jobs(20), 55)
        out = MicroLoop().run([cyc(), cyc()])
        self.assertEqual(out["cycles_run"], 2)
        self.assertIsNotNone(out["fastest_gate_passing_s"])
        self.assertEqual(out["budget_cycles_per_15min"][60], 15)
        self.assertEqual(out["budget_cycles_per_15min"][30], 30)

    def test_choose_tier_smallest_fitting(self):
        self.assertEqual(choose_tier(0.02), 1)      # local compute
        self.assertEqual(choose_tier(3.0), 5)       # judge/API job
        self.assertEqual(choose_tier(40.0), 60)
        self.assertIsNone(choose_tier(500.0))       # split or park
        # external wait: no tier compresses human labels/outcomes
        self.assertIsNone(choose_tier(0.02, "human_labeled"))
        self.assertIsNone(choose_tier(0.02, "resolved_outcomes"))

    def test_one_second_tier_cycle(self):
        rec = MicroCycle("local-gate", "paraphrase", "proxy",
                         budget_s=1).run(jobs(50), score=55)
        self.assertTrue(rec["within_budget"])
        self.assertTrue(rec["gate_pass"])

    def test_benchmark_parallel50_faster_than_serial(self):
        out = benchmark_micro(n_jobs=50, job_ms=20, budget_s=30)
        self.assertTrue(out["micro"]["within_budget"])
        self.assertGreater(out["speedup_x"], 5)

if __name__ == "__main__":
    unittest.main()
