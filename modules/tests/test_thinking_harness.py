import unittest
from modules.thinking_harness import (CHAIN_22, required_depth,
    audit_answer, empty_spin, deep_prompt)

SHALLOW = "器は95点近く、全体は71点です。"
DEEP = ("前提の生死: 大きい器が良いは倒れた、信用度中心は生き残った、"
 "較正は未決。証拠は実測508件合格、半盲検10/20。反論として複雑さが"
 "証明を遅らせる、少数意見は器先行。不確実性は実チャット未測定。"
 "度合いは器92点、証明32点、全体66点。コストとリスクを明記し、"
 "経過10分、見込み数日。バックテストは全ログで実施、限界も明記する。"
 "さらに前提攻撃を反復し、証拠が変わらない周期では主張を弱める。")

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
    def test_prompt(self):
        p = deep_prompt("定義"); self.assertIn("premise fates", p)
if __name__ == "__main__": unittest.main()
