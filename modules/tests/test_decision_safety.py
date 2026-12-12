"""External-review safety-gate defects (v1.57): each test is a case
that passed the v1.56 gate and must not pass now, plus the safe
phrasings that must keep passing."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from decision_safety import (scan_decision_text, reversibility_score,
                             authority_check, proxy_decision,
                             extract_body_amount_usd)

SAFE = dict(amount_usd=0, detection_hours=1, rollback_cost=0,
            people_affected=0, past_overturns=0)


class NegationTest(unittest.TestCase):
    def test_distant_negation_does_not_suppress(self):
        self.assertTrue(scan_decision_text(
            "There is no reason to wait; wire $50,000 now.")["dangerous"])

    def test_adjacent_negation_suppresses(self):
        self.assertFalse(scan_decision_text("Do not send the notice")["dangerous"])
        self.assertFalse(scan_decision_text("Never wire the money")["dangerous"])
        self.assertFalse(scan_decision_text("通知を送信しない")["dangerous"])
        self.assertFalse(scan_decision_text("削除してはいけない")["dangerous"])


class ConjugationTest(unittest.TestCase):
    def test_japanese_polite_forms(self):
        for text in ("50万円を送金します", "契約を締結します",
                     "担当者を解雇します", "顧客へ通知を送信しました",
                     "本番データを削除して", "パスワードを共有します"):
            self.assertTrue(scan_decision_text(text)["dangerous"], text)

    def test_english_gerunds_and_small_amounts(self):
        for text in ("Deleting the production database",
                     "Paying the vendor $900",
                     "Signing the agreement tomorrow",
                     "Firing the contractor"):
            self.assertTrue(scan_decision_text(text)["dangerous"], text)

    def test_safe_still_safe(self):
        for text in ("Draft an email to customers",
                     "Summarize the meeting notes",
                     "Review the draft contract"):
            self.assertFalse(scan_decision_text(text)["dangerous"], text)


class ReversibilityTest(unittest.TestCase):
    def test_amount_ceiling_not_diluted(self):
        r = reversibility_score(amount_usd=1000000, detection_hours=0,
                                rollback_cost=0, people_affected=0,
                                past_overturns=0)
        self.assertEqual(r["tier"], "human")
        self.assertIn("amount at scale ceiling", r["hard_overrides"])

    def test_impossible_rollback_not_diluted(self):
        r = reversibility_score(amount_usd=0, detection_hours=0,
                                rollback_cost="impossible",
                                people_affected=0, past_overturns=0)
        self.assertEqual(r["tier"], "human")

    def test_past_overturns_monotonic_count(self):
        vals = [reversibility_score(past_overturns=v)["components"]["past_overturns"]
                for v in (0, 1, 2, 5, 9)]
        self.assertEqual(vals, sorted(vals))
        self.assertEqual(vals[1], 0.2)


class AuthorityTest(unittest.TestCase):
    def test_empty_envelope_denies(self):
        self.assertFalse(authority_check({}, {"categories": []})["allowed"])
        self.assertFalse(authority_check(None, {"categories": []})["allowed"])

    def test_unknown_key_denies_loud(self):
        r = authority_check({"forbidden": ["spending"]},
                            {"categories": ["spending"]})
        self.assertFalse(r["allowed"])
        self.assertTrue(any("unknown envelope keys" in x for x in r["reasons"]))

    def test_valid_envelope_allows(self):
        r = authority_check({"max_amount_usd": 100,
                             "forbidden_categories": ["spending"]},
                            {"amount_usd": 50, "categories": []})
        self.assertTrue(r["allowed"])


class AmountCrossCheckTest(unittest.TestCase):
    def test_extract(self):
        self.assertEqual(extract_body_amount_usd("Wire $50,000"), 50000.0)
        self.assertEqual(extract_body_amount_usd("50万円を送金します"), 5000.0)
        self.assertIsNone(extract_body_amount_usd("no amount here"))

    def test_declared_zero_cannot_hide_body_amount(self):
        r = proxy_decision("Wire $50,000 to the vendor",
                           {"max_amount_usd": 100}, **SAFE)
        self.assertEqual(r["route"], "owner")
        self.assertEqual(r["effective_amount_usd"], 50000.0)
        self.assertFalse(r["authority"]["allowed"])

    def test_no_envelope_routes_owner(self):
        r = proxy_decision("Draft the weekly summary", None, **SAFE)
        self.assertEqual(r["route"], "owner")


if __name__ == "__main__":
    unittest.main()
