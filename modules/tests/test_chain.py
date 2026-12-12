import unittest
from modules.chain import Step, schedule, default_chain

class ChainTest(unittest.TestCase):
    def test_owner_boundary(self):
        r = schedule([Step("pay", kind="spending")])
        self.assertEqual(r["order"][0]["action"], "owner_decision")
    def test_deepen_low_credibility(self):
        r = schedule([Step("deep_dive", credibility=0.2, uncertainty=0.9)])
        self.assertEqual(r["order"][0]["action"], "deepen")
        self.assertIn("deep_dive", r["deepened"])
    def test_skip_light_high_credibility(self):
        r = schedule([Step("inventory", credibility=0.95, uncertainty=0.1, risk=0.1)])
        self.assertEqual(r["order"][0]["action"], "skip_light")
    def test_dynamic_order_by_priority(self):
        r = schedule([Step("low", impact=0.1), Step("high", impact=1.0)])
        self.assertEqual(r["order"][0]["step"], "high")
    def test_budget_defers(self):
        r = schedule([Step("a", cost_minutes=50), Step("b", cost_minutes=50)], time_budget_minutes=60)
        self.assertTrue(any(o["action"] == "defer_budget" for o in r["order"]))
    def test_default_chain_complete(self):
        r = schedule(default_chain(), time_budget_minutes=1000)
        self.assertEqual(len(r["order"]), 13)
    def test_cycle_skips(self):
        r = schedule([Step("a", depends_on=("b",)), Step("b", depends_on=("a",))])
        self.assertEqual(sorted(r["skipped"]), ["a", "b"])

if __name__ == "__main__":
    unittest.main()
