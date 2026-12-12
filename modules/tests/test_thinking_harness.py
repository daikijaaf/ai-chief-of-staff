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

from modules.thinking_harness import (VERTICAL_14, LATERAL_10,
    PROCEDURE_10_SUB, transition_gate, traverse_plan_2x,
    frame_coverage_2x)

FULL = {"evidence":"measured 10/20","premise_fate":"survived",
        "counterargument":"complexity cost","credibility":0.6,
        "cost_risk_time":{"cost":5,"risk":0.3,"time_estimate":10},
        "new_evidence":True}

class T2x(unittest.TestCase):
    def test_shape_14x10(self):
        self.assertEqual(len(VERTICAL_14), 14)
        self.assertEqual(len(LATERAL_10), 10)
        parents = [p for _,p,_,_,_ in VERTICAL_14]
        for par in ("signal","affect","perception","memory",
                    "cognition","metacognition","identity"):
            self.assertEqual(parents.count(par), 2, par)
        lparents = [p for p,_ in LATERAL_10.values()]
        for par in LATERAL_MOVES:
            self.assertEqual(lparents.count(par), 2, par)
        self.assertTrue(all(1 <= s <= 14
                            for _,s in PROCEDURE_10_SUB))
    def test_gate_blocks_missing(self):
        g = transition_gate({"evidence":"e"}, "inference",
                            "falsification")
        self.assertFalse(g["passed"]); self.assertEqual(
            g["status"], "blocked")
        for k in ("premise_fate","counterargument","credibility",
                  "cost_risk_time"):
            self.assertIn(k, g["missing"])
    def test_gate_passes_full(self):
        g = transition_gate(FULL, "inference", "falsification")
        self.assertTrue(g["passed"], g["missing"])
        r = transition_gate(FULL, "analogy_domain", "inference",
                            kind="lateral_return")
        self.assertEqual(r["status"], "conclusion-eligible")
    def test_gate_credibility_and_crt(self):
        bad = dict(FULL, credibility=1.5)
        self.assertIn("credibility_range",
            transition_gate(bad,"a","b")["missing"])
        bad2 = dict(FULL, cost_risk_time={"cost":1})
        self.assertIn("cost_risk_time_fields",
            transition_gate(bad2,"a","b")["missing"])
    def test_empty_spin_blocks(self):
        stale = dict(FULL, new_evidence=False)
        g = transition_gate(stale, "a", "b",
                            cycles_without_evidence=2)
        self.assertIn("empty_spin", g["missing"])
        self.assertFalse(g["passed"])
    def test_lateral_jump_hypothesis_only(self):
        g = transition_gate({"premise_named":"x"}, "belief_prior",
                            "premise_replace", kind="lateral_jump")
        self.assertTrue(g["passed"])
        self.assertEqual(g["status"], "hypothesis")
    def test_traverse_2x(self):
        calm = traverse_plan_2x("x", credibility=0.9,
                                uncertainty=0.1)
        self.assertEqual(calm["vertical_layers"], 14)
        self.assertEqual(calm["lateral_moves"], 10)
        lat = [t for t in calm["traversal"] if t["lateral"]]
        self.assertEqual([t["lateral"] for t in lat],
                         ["premise_replace"])
        stuck = traverse_plan_2x("x", credibility=0.3,
                                 uncertainty=0.8)
        moves = {t["lateral"] for t in stuck["traversal"]
                 if t["lateral"]}
        self.assertEqual(len(moves), 6)
        self.assertTrue(all(t["gate_in"]["requires"]
                            for t in stuck["traversal"]))
        self.assertTrue(all(t["return_gate"] for t in
                            stuck["traversal"] if t["lateral"]))
    def test_coverage_2x(self):
        trace = [{"sublayer": i+1, "lateral": m,
                  "procedure": "inventory", "gate_passed": i % 2 == 0,
                  "lateral_outcome": "fallen"}
                 for i, m in enumerate(LATERAL_10)]
        cov = frame_coverage_2x(trace)
        self.assertEqual(cov["vertical"], "10/14")
        self.assertEqual(cov["lateral"], "10/10")
        self.assertEqual(cov["gate_pass"], "5/10")
        self.assertTrue(cov["lateral_stop"])
