import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from proxy_labels import (make_proxy_record, score_proxy, claim_allowed,
                          disagreement_resolution)

class TestProxyLabels(unittest.TestCase):
    def test_proxy_record_not_human_gold(self):
        r = make_proxy_record("x", "action")
        self.assertFalse(r["human_gold"])
        self.assertEqual(r["evidence_kind"], "proxy")

    def test_proxy_cannot_raise_human_metrics(self):
        for m in ("human_gold", "real_chat_precision", "calibration"):
            self.assertFalse(claim_allowed(m, "proxy", 10000)["allowed"])
        self.assertTrue(claim_allowed("human_gold", "human_gold", 100)["allowed"])

    def test_score_vs_proxy(self):
        q = [{"id": "a", "predicted": None}, {"id": "b", "predicted": "action"}]
        p = [make_proxy_record("a", "none"), make_proxy_record("b", "action")]
        s = score_proxy(q, p)
        self.assertEqual(s["exact_match"], 2)
        self.assertEqual(s["recall_vs_proxy"], 1.0)
        self.assertFalse(s["human_gold"])

    def test_disagreement_resolution(self):
        cards = [{"id": "a", "prelabel": "decision", "alternative": "action"},
                 {"id": "b", "prelabel": "risk", "alternative": "watchlist"}]
        r = disagreement_resolution(cards, {"a": "decision", "b": "action"})
        self.assertEqual(r["sided"], {"prelabel": 1, "neither": 1})

if __name__ == "__main__":
    unittest.main()
