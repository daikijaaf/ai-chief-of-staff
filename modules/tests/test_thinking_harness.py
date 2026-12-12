import unittest
from modules.thinking_harness import (CHAIN_22, VERTICAL_7,
    LATERAL_MOVES, PROCEDURE_10, required_depth, audit_answer,
    empty_spin, deep_prompt, weave_plan, verify_lateral,
    frame_coverage, lateral_trigger)

SHALLOW = "器は95点近く、全体は71点です。"
DEEP = ("前提の生死: 大きい器が良いは倒れた、信用度中心は生き残った、"
 "較正は未決。証拠は実測508件合格、半盲検10/20。反論として複雑さが"
 "証明を遅らせる、少数意見は器先行。不確実性は実チャット未測定。"
 "度合いは器92点、証明32点、全体66点。コストとリスクを明記し、"
 "経過10分、見込み数日。バックテストは全ログで実施、限界も明記する。"
 "さらに前提攻撃を反復し、証拠が変わらない周期では主張を弱める。"
 "縦の認知階層で検証し、横のラテラルで前提ずらしと逆転を試し、"
 "戻り関門で証拠と前提の生死を確認した。")

class T(unittest.TestCase):
    def test_chain22(self): self.assertEqual(len(CHAIN_22), 22)
    def test_depth_trigger(self):
        self.assertEqual(required_depth("完璧の定義を"), "deep")
        self.assertEqual(required_depth("何時？"), "light")
    def test_shallow_rejected(self):
        a = audit_answer(SHALLOW); self.assertFalse(a.passed)
        self.assertIn("premise_fates", a.missing)
    def test_deep_passes(self):
        a = audit_answer(DEEP); self.assertTrue(a.passed, a.missing)
    def test_empty_spin(self):
        self.assertTrue(empty_spin([{"new_evidence":0}]*2))
        self.assertFalse(empty_spin([{"new_evidence":1},{"new_evidence":0}]))
    def test_frame_shape(self):
        self.assertEqual(len(VERTICAL_7), 7)
        self.assertEqual(len(LATERAL_MOVES), 5)
        self.assertEqual(len(PROCEDURE_10), 10)
        self.assertTrue(all(1 <= l <= 7 for _, l in PROCEDURE_10))
    def test_weave_trigger_and_budget(self):
        calm = weave_plan("x", credibility=0.9, uncertainty=0.1)
        self.assertFalse(calm["lateral_triggered"])
        self.assertEqual(calm["lateral_budget_minutes"], 6.0)
        lat = [t for t in calm["traversal"] if t["lateral"]]
        self.assertEqual(len(lat), 1)  # premise_shift minimum
        stuck = weave_plan("x", credibility=0.3, uncertainty=0.8)
        self.assertTrue(stuck["lateral_triggered"])
        self.assertEqual(stuck["lateral_budget_minutes"], 18.0)
        moves = {t["lateral"] for t in stuck["traversal"] if t["lateral"]}
        self.assertEqual(len(moves), 4)
        self.assertTrue(all(t["return_gate"] for t in
                            stuck["traversal"] if t["lateral"]))
    def test_lateral_return_gate(self):
        bad = verify_lateral({"evidence": "e"})
        self.assertFalse(bad["accepted"])
        self.assertEqual(bad["status"], "hypothesis-only")
        ok = verify_lateral({"evidence": "e",
            "premise_fate": "survived", "counterargument": "c"})
        self.assertTrue(ok["accepted"])
    def test_coverage_and_stop(self):
        trace = [{"vertical_layer": i % 7 + 1, "lateral": m,
                  "procedure": "inventory",
                  "lateral_outcome": "fallen"}
                 for i, m in enumerate(LATERAL_MOVES)]
        cov = frame_coverage(trace)
        self.assertEqual(cov["lateral"], "5/5")
        self.assertEqual(cov["lateral_yield"], "0/5")
        self.assertTrue(cov["lateral_stop"])
    def test_prompt(self):
        p = deep_prompt("定義"); self.assertIn("premise fates", p)
if __name__ == "__main__": unittest.main()
