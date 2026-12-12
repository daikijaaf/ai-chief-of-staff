import sys, unittest
sys.path.insert(0, ".")
from modules.dimension_frame import (DIMENSIONS, DIM_IDS, DimensionState,
    independence_audit, activate, frame_plan, from_pseudo)
from modules.pseudo_embodiment import PseudoBody, PseudoEmotion, OwnerLink

class TestDimensionFrame(unittest.TestCase):
    def test_twenty_strict_axes_named(self):
        self.assertEqual(len(DIMENSIONS), 20)
        self.assertEqual(len(set(DIM_IDS)), 20)
        self.assertEqual(DIM_IDS[0], "vertical_depth")
        self.assertEqual(DIM_IDS[-1], "proof")
        for d in DIMENSIONS:  # question/fields/update/failure present
            self.assertTrue(all(d[2:]))
    def test_facet_refused(self):
        with self.assertRaises(ValueError):
            DimensionState().set("language", 0.5, 0.5, "evidence")
    def test_value_without_evidence_refused(self):
        with self.assertRaises(ValueError):
            DimensionState().set("proof", 0.9, 0.9)
    def test_unmeasured_is_not_zero_and_proof_caps(self):
        st = DimensionState().set("credibility", 0.9, 0.9, "measured")
        c = st.coordinate()
        self.assertEqual(c["measured"], "1/20")
        self.assertIsNone(c["axes"]["proof"]["value"])
        self.assertEqual(c["proof_cap"], 0.0)
        self.assertFalse(st.claim_allowed(0.5)["allowed"])
        st.set("proof", 0.32, 1.0, "backtest weakest link")
        self.assertTrue(st.claim_allowed(0.32)["allowed"])
        self.assertFalse(st.claim_allowed(0.9)["allowed"])
    def test_no_composite_weakest_named(self):
        st = DimensionState()
        st.set("proof", 0.32, 1.0, "e"); st.set("cost", 0.8, 0.9, "e")
        c = st.coordinate()
        self.assertNotIn("score", c)
        self.assertEqual(c["weakest_measured"]["dimension"], "proof")
        self.assertFalse(c["felt"]); self.assertFalse(c["conscious"])
    def test_independence_honest_couplings(self):
        a = independence_audit()
        self.assertFalse(a["strict_independence"])
        self.assertTrue(a["operational_independence"])
        self.assertIn("credibility~uncertainty", a["strong_couplings"])
    def test_activation_dynamic_dormant_named(self):
        calm = activate("x", credibility=0.9, uncertainty=0.2, risk=0.2)
        hard = activate("x", credibility=0.3, uncertainty=0.9, risk=0.9,
                        stuck_cycles=2)
        self.assertGreater(len(hard["active"]), len(calm["active"]))
        self.assertIn("federation", hard["active"])
        self.assertIn("unconscious_surfacing", hard["active"])
        self.assertTrue(set(hard["active"]) | set(hard["dormant"])
                        == set(DIM_IDS))
    def test_frame_plan_composes_2x_pseudo_owner(self):
        p = frame_plan("definition", credibility=0.3, uncertainty=0.9)
        self.assertEqual(p["traversal_2x"]["vertical_layers"], 14)
        self.assertEqual(p["traversal_2x"]["lateral_moves"], 10)
        self.assertIn("not a 21st axis", p["owner_link"])
        self.assertIn("felt=False", p["pseudo_organs"]["body_state"])
    def test_from_pseudo_organs(self):
        body = PseudoBody(); emo = PseudoEmotion()
        emo.observe(-0.6, 0.8, "observable", "short replies")
        st = from_pseudo(body.sense(queue_depth=10), emo,
                         [{"credibility": 0.4}],
                         OwnerLink(values=["happiness"]))
        c = st.coordinate()
        self.assertEqual(c["measured"], "4/20")
        self.assertIsNotNone(c["axes"]["emotion_state"]["value"])

if __name__ == "__main__":
    unittest.main()
