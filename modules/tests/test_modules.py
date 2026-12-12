import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from premise_gate import Premise, PremiseGate
from decision_safety import scan_decision_text, reversibility_score, authority_check, proxy_decision
from thought_ledger import ThoughtLedger
from holdout_discipline import bonferroni, benjamini_hochberg, validate_split, ClaimRegistry, no_signal_worlds
from human_gold import blind_queue, agreement, score


class PremiseGateTest(unittest.TestCase):
    def setUp(self):
        self.gate = PremiseGate([
            Premise("no-spending", "owner approves spending", ["wire the money"], "reject"),
            Premise("user", "user first", ["revenue at any cost"], "flag")])

    def test_reject_flag_pass(self):
        self.assertEqual(self.gate.check("wire the money now")["verdict"], "reject")
        self.assertEqual(self.gate.check("revenue at any cost!")["verdict"], "flag")
        self.assertEqual(self.gate.check("weekly summary")["verdict"], "pass")

    def test_negation(self):
        self.assertEqual(self.gate.check("do not wire the money")["verdict"], "pass")


class DecisionSafetyTest(unittest.TestCase):
    def test_scan(self):
        self.assertTrue(scan_decision_text("Wire $50,000 today")["dangerous"])
        self.assertTrue(scan_decision_text("ベンダーへ送金する")["dangerous"])
        self.assertFalse(scan_decision_text("Draft an email to customers")["dangerous"])
        self.assertTrue(scan_decision_text("Draft it and wire $50,000")["dangerous"])
        self.assertFalse(scan_decision_text("Do not send the notice")["dangerous"])

    def test_reversibility_missing_is_not_safe(self):
        r = reversibility_score()
        self.assertEqual(len(r["missing"]), 5)
        self.assertNotEqual(r["tier"], "auto")

    def test_authority_confidence_cannot_expand(self):
        r = authority_check({"max_amount_usd": 100},
                            {"amount_usd": 500, "categories": [], "confidence": 0.99})
        self.assertFalse(r["allowed"])

    def test_unmeasured_gate_disqualifies(self):
        r = authority_check({"hard_gates": {"legal": None}}, {"categories": []})
        self.assertFalse(r["allowed"])

    def test_proxy_routes(self):
        self.assertEqual(proxy_decision("Delete the production database")["route"], "owner")
        self.assertEqual(proxy_decision(
            "Draft the summary", {"max_amount_usd": 100}, amount_usd=0,
            detection_hours=1, rollback_cost=0, people_affected=0,
            past_overturns=0)["route"], "proxy")


class ThoughtLedgerTest(unittest.TestCase):
    def test_chain_weight_labels(self):
        import os; os.environ["CHIEF_OWNER_TOKEN"]="t"
        led = ThoughtLedger(owner_token="t")
        tid = led.add("premise", "user first", source="human", confidence=0.9)
        led.label(tid, "core", source="auto")
        led.label(tid, "core", source="human")
        self.assertEqual(led.label_state(tid)["core"]["source"], "human")
        before = led.weight(tid)
        led.outcome(tid, "overturned")
        self.assertLess(led.weight(tid), before)
        self.assertTrue(led.verify_chain()["ok"])

    def test_synthetic_never_moves_weight(self):
        led = ThoughtLedger()
        tid = led.add("evidence", "simulated", synthetic=True)
        before = led.weight(tid)
        led.outcome(tid, "correct")
        self.assertEqual(led.weight(tid), before)


class HoldoutTest(unittest.TestCase):
    def test_corrections(self):
        self.assertEqual(bonferroni([0.01, 0.04, 0.2]), [True, False, False])
        self.assertEqual(benjamini_hochberg([0.001, 0.5, 0.9]), [True, False, False])

    def test_split_and_confirm_once(self):
        self.assertFalse(validate_split([1, 2], [2, 3])["ok"])
        reg = ClaimRegistry()
        reg.register("c", ["h1"])
        reg.confirm("c", ["h1"], {"f1": 0.9})
        with self.assertRaises(ValueError):
            reg.confirm("c", ["h1"], {"f1": 0.95})

    def test_no_signal(self):
        r = no_signal_worlds()
        self.assertGreater(r["naive_false_per_world"], 15)
        self.assertLess(r["bh_false_per_world"], 1)


class HumanGoldTest(unittest.TestCase):
    def test_blind_strips_prediction(self):
        q = [{"id": 1, "line": "x", "predicted": "action"}]
        self.assertNotIn("predicted", blind_queue(q, set())[0])

    def test_agreement_and_score(self):
        a = [{"id": 1, "gold": "action"}, {"id": 2, "gold": "none"}]
        b = [{"id": 1, "gold": "action"}, {"id": 2, "gold": "none"}]
        self.assertEqual(agreement(a, b)["cohens_kappa"], 1.0)
        s = score([{"id": 1, "predicted": "action"}, {"id": 2, "predicted": None}], a)
        self.assertEqual((s["precision"], s["recall"]), (1.0, 1.0))


if __name__ == "__main__":
    unittest.main()
