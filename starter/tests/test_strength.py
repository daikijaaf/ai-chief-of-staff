"""v1.17 strengthening: judge tighten-only, derived labels,
queue ranking, correction gold."""
import tempfile
import unittest
from pathlib import Path

from chief import strength
from chief.core import PremiseViolation, Register, parse_dt

NOW = parse_dt("2026-12-12T09:00:00+00:00")


def make_register():
    tmp = tempfile.mkdtemp()
    return Register(str(Path(tmp) / "t.db"))


class JudgeTest(unittest.TestCase):
    def setUp(self):
        self.reg = make_register()
        self.reg.add_premise("guest diet", "no pork", keywords="pork",
                             now=NOW)

    def test_judge_cannot_clear_rule_violation(self):
        judge = strength.FakeJudge(flag_terms=(), family="other")
        with self.assertRaises(PremiseViolation) as ctx:
            strength.judge_premises(self.reg, "serve pork tonight",
                                    judge=judge,
                                    executor_family="mine", now=NOW)
        self.assertNotIsInstance(ctx.exception,
                                 strength.PremiseConfirmationRequired)
        self.assertEqual(judge.calls, [])  # not even consulted

    def test_judge_flag_tightens_to_confirmation(self):
        judge = strength.FakeJudge(flag_terms=("tonkotsu",),
                                   family="other")
        with self.assertRaises(strength.PremiseConfirmationRequired):
            strength.judge_premises(self.reg, "tonkotsu ramen night",
                                    judge=judge,
                                    executor_family="mine", now=NOW)
        actions = [r[0] for r in self.reg.conn.execute(
            "SELECT action FROM audit")]
        self.assertIn("premise-judge-flag", actions)

    def test_judge_silence_is_not_approval(self):
        judge = strength.FakeJudge(family="other")
        verdict = strength.judge_premises(
            self.reg, "grilled vegetables", judge=judge,
            executor_family="mine", now=NOW)
        self.assertFalse(verdict["needs_confirmation"])
        self.assertEqual(verdict["rule_violations"], [])

    def test_judge_failure_fails_closed(self):
        judge = strength.FakeJudge(family="other", fail=True)
        with self.assertRaises(strength.PremiseConfirmationRequired):
            strength.judge_premises(self.reg, "grilled vegetables",
                                    judge=judge,
                                    executor_family="mine", now=NOW)

    def test_same_family_rejected(self):
        judge = strength.FakeJudge(family="mine")
        with self.assertRaises(ValueError):
            strength.judge_premises(self.reg, "grilled vegetables",
                                    judge=judge,
                                    executor_family="mine", now=NOW)

    def test_gate_accepts_judge(self):
        judge = strength.FakeJudge(flag_terms=("tonkotsu",),
                                   family="other")
        with self.assertRaises(strength.PremiseConfirmationRequired):
            self.reg.premise_gate("tonkotsu ramen", "test", now=NOW,
                                  judge=judge, executor_family="mine")
        self.assertEqual(
            self.reg.premise_gate("salad", "test", now=NOW,
                                  judge=judge, executor_family="mine"),
            [])


class DerivedLabelsTest(unittest.TestCase):
    def test_derivation_and_idempotence(self):
        reg = make_register()
        a, _ = reg.add_item("action", "Ship report", owner="ops",
                            now=NOW)
        q, _ = reg.add_item("question", "Approve budget?",
                            needs_confirmation=True, now=NOW)
        reg.conn.execute(
            "INSERT INTO corrections(ts,detail,applied) VALUES(?,?,1)",
            ("2026-12-12", f"item #{q} had no source_ts or owner"))
        reg.conn.commit()
        first = strength.derive_work_labels(reg, now=NOW)
        self.assertEqual(first["added"].get("execution"), 1)
        self.assertEqual(first["added"].get("verification"), 1)
        self.assertEqual(first["added"].get("premise-check"), 1)
        second = strength.derive_work_labels(reg, now=NOW)
        self.assertEqual(second["added"], {})
        self.assertEqual(second["totals"]["execution"], 1)


class QueueRankTest(unittest.TestCase):
    def test_overdue_ranks_first_with_basis(self):
        reg = make_register()
        reg.add_item("question", "Old overdue?", due="2026-11-20",
                     source_ts="2026-11-01", needs_confirmation=True,
                     now=NOW)
        reg.add_item("question", "Far future?", due="2027-03-01",
                     needs_confirmation=True, now=NOW)
        reg.add_item("risk", "Access removal", due="2026-12-27",
                     needs_confirmation=True, now=NOW)
        ranked = strength.rank_decision_queue(reg, now=NOW)
        self.assertEqual(ranked[0]["title"], "Old overdue?")
        self.assertEqual(ranked[0]["tier"], "now")
        self.assertTrue(any(b.startswith("overdue")
                            for b in ranked[0]["rank_basis"]))
        agg = strength.queue_rank_aggregate(ranked, top=2)
        self.assertEqual(agg["queue_total"], 3)
        self.assertEqual(agg["overdue_in_top"], 1)
        self.assertNotIn("Old overdue?", str(agg))


class CorrectionGoldTest(unittest.TestCase):
    def test_repeat_rate_and_categories(self):
        reg = make_register()
        for detail in (
                "item #1 had no source_ts, missing fields",
                "item #2 repeating correction: no source_ts again",
                "weights were updated from 7 outcomes"):
            reg.conn.execute(
                "INSERT INTO corrections(ts,detail,applied) "
                "VALUES(?,?,1)", ("2026-12-12", detail))
        reg.conn.commit()
        pack, agg = strength.correction_gold(reg)
        self.assertEqual(agg["gold_corrections"], 3)
        self.assertGreaterEqual(agg["repeat_corrections"], 1)
        self.assertIn("missing-fields", agg["category_counts"])
        self.assertEqual(len(pack), 3)
        self.assertNotIn("item #1", str(agg))  # aggregate anonymized


if __name__ == "__main__":
    unittest.main()
