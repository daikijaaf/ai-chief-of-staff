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

class ChainSelfVerificationTest(unittest.TestCase):
    def test_owner_dependents_blocked_transitively(self):
        r = schedule([Step("pay", kind="spending"),
                      Step("ship", depends_on=("pay",)),
                      Step("invoice", depends_on=("ship",))])
        actions = {o["step"]: o["action"] for o in r["order"]}
        self.assertEqual(actions["ship"], "blocked_owner")
        self.assertEqual(actions["invoice"], "blocked_owner")

    def test_budget_enforced_on_first_step(self):
        r = schedule([Step("big", cost_minutes=500)], time_budget_minutes=60)
        self.assertEqual(r["order"][0]["action"], "defer_budget")
        self.assertGreaterEqual(r["budget_remaining_minutes"], 0)

    def test_threshold_boundaries(self):
        deep = schedule([Step("x", credibility=0.49, uncertainty=0.9)])
        edge = schedule([Step("x", credibility=0.5, uncertainty=0.9)])
        skip = schedule([Step("x", credibility=0.81, uncertainty=0.1, risk=0.1)])
        self.assertEqual(deep["order"][0]["action"], "deepen")
        self.assertEqual(edge["order"][0]["action"], "run")
        self.assertEqual(skip["order"][0]["action"], "skip_light")

    def test_default_chain_actually_reorders(self):
        # Per-step impact variation must change order within parallel
        # branches; a purely linear chain can never reorder.
        steps = default_chain()
        for s in steps:
            if s.name == "learning":
                s.impact = 1.0
            if s.name == "inventory":
                s.impact = 0.01
        r = schedule(steps, time_budget_minutes=1000)
        self.assertEqual(r["order"][0]["step"], "learning")

    def test_inputs_validated(self):
        with self.assertRaises(ValueError):
            Step("x", credibility=1.5)

class ChainAdversarialTest(unittest.TestCase):
    def test_owner_kind_case_insensitive(self):
        r = schedule([Step("pay", kind="Spending")])
        self.assertEqual(r["order"][0]["action"], "owner_decision")

    def test_deferred_dependency_blocks_dependent(self):
        r = schedule([Step("a", cost_minutes=60),
                      Step("b", cost_minutes=10, depends_on=("a",))],
                     time_budget_minutes=50)
        actions = {o["step"]: o["action"] for o in r["order"]}
        self.assertEqual(actions["a"], "defer_budget")
        self.assertEqual(actions["b"], "blocked_owner")

    def test_duplicate_names_rejected(self):
        with self.assertRaises(ValueError):
            schedule([Step("a"), Step("a")])

    def test_cycle_has_reasons(self):
        r = schedule([Step("a", depends_on=("b",)),
                      Step("b", depends_on=("a",))])
        self.assertEqual(len(r["order"]), 2)
        self.assertTrue(all(o["action"] == "blocked_dependency"
                            for o in r["order"]))

    def test_deepen_falls_back_to_base_cost(self):
        r = schedule([Step("x", credibility=0.2, uncertainty=0.9,
                           cost_minutes=50)], time_budget_minutes=60)
        self.assertEqual(r["order"][0]["action"], "run")
        self.assertEqual(r["deepened"], [])

    def test_validation_finite_and_budget(self):
        with self.assertRaises(ValueError):
            Step("x", cost_minutes=float("inf"))
        with self.assertRaises(ValueError):
            schedule([Step("x")], time_budget_minutes=-10)

    def test_default_chain_fits_default_budget(self):
        r = schedule(default_chain())
        self.assertFalse(any(o["action"] == "defer_budget"
                             for o in r["order"]))
