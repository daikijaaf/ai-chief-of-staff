import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from soul_evolution import (compliance_proxy, gate_pass_rate,
                            owner_link_proxy, soul_degree)
class T(unittest.TestCase):
    def test_compliance(self):
        c = compliance_proxy()
        self.assertEqual(c["violation_proxy"], round(13/554, 4))
        self.assertEqual(c["cap"], 70)
    def test_link(self):
        self.assertIsNone(owner_link_proxy()["hit_rate"])
    def test_gate(self):
        full = dict(claim="x", evidence="log", premise_fate="survived",
                    counterargument="y", credibility=0.5,
                    cost_risk_time={"cost":0,"risk":"low","time_estimate":"1m"},
                    owner_value_ref="happiness")
        self.assertEqual(gate_pass_rate([full, dict(claim="x")])["pass_rate"], 0.5)
        self.assertIsNone(gate_pass_rate([])["pass_rate"])
    def test_degree(self):
        self.assertEqual(soul_degree()["degree"], 81)
if __name__ == "__main__":
    unittest.main()
