"""Competition-review fixes (Claude review, score 66 -> patch):
Unicode dedup, Japanese owner/due, trust-tier Done, unknown-
reversible queue, escalation cap, weight gate, prediction log,
one-source-one-vote labels, premise-gate bypasses."""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chief import core
from chief.identity import authenticate_owner
OWNER = authenticate_owner("test-token", env={"CHIEF_OWNER_TOKEN": "test-token"})
from chief.core import Register, RuleExtractor, Record, parse_dt

T0 = parse_dt("2026-01-12")
T1 = parse_dt("2026-02-01")


class CompetitionFixesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "t.db")
        self.reg = Register(self.db)

    def tearDown(self):
        self.reg.close()
        self.tmp.cleanup()

    # 1. Unicode dedup + migration + Japanese owner/due
    def test_japanese_titles_do_not_merge(self):
        a, merged_a = self.reg.add_item("action", "予算レビュー", now=T0)
        b, merged_b = self.reg.add_item("action", "採用面接の調整", now=T0)
        self.assertFalse(merged_a)
        self.assertFalse(merged_b)
        self.assertNotEqual(a, b)
        c, merged_c = self.reg.add_item("action", "予算レビュー", now=T0)
        self.assertTrue(merged_c)
        self.assertEqual(c, a)

    def test_migration_recomputes_ascii_era_normalized(self):
        item, _ = self.reg.add_item("action", "予算レビュー", now=T0)
        self.reg.conn.execute(
            "UPDATE items SET normalized='' WHERE id=?", (item,))
        self.reg.conn.commit()
        self.reg.close()
        self.reg = Register(self.db)
        self.assertEqual(self.reg.migrated_normalized, 1)
        self.assertEqual(self.reg.get(item)["normalized"], "予算レビュー")
        found = self.reg.find_by_title("予算レビュー")
        self.assertEqual(found["id"], item)

    def test_japanese_owner_and_due_extraction(self):
        items = RuleExtractor().extract(
            "宿題：田中さんが2026年12月20日までにレポートを提出してください")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].owner, "田中")
        self.assertEqual(items[0].due, "2026-12-20")
        items = RuleExtractor().extract(
            "アクション：担当：佐藤 期限：2026-12-25 資料作成")
        self.assertEqual(items[0].owner, "佐藤")
        self.assertEqual(items[0].due, "2026-12-25")
        # Month/day without a year is flagged, never guessed.
        items = RuleExtractor().extract(
            "宿題：鈴木さん、12月20日までに確認してください")
        self.assertEqual(items[0].owner, "鈴木")
        self.assertIsNone(items[0].due)
        self.assertTrue(items[0].needs_confirmation)

    # 2. Trust tier + reversible-unknown queue
    def test_external_done_does_not_complete_existing(self):
        item, _ = self.reg.add_item("action", "Ship report", owner="a",
                                    due="2026-01-20", source_ts=T0,
                                    now=T0)
        stats = core.import_records(
            self.reg,
            [Record("ext", "2026-01-13", "outsider", "Done: Ship report")],
            extractor=RuleExtractor(), now=T0, trust_tier="external")
        self.assertEqual(stats["status_updates"], 0)
        self.assertEqual(stats["conflicts"], 1)
        self.assertEqual(self.reg.get(item)["status"], "open")
        self.assertTrue(self.reg.conflicts())
        # Owner-tier Done still completes it.
        stats = core.import_records(
            self.reg,
            [Record("own", "2026-01-14", "owner", "Done: Ship report")],
            extractor=RuleExtractor(), now=T0, trust_tier="owner")
        self.assertEqual(stats["status_updates"], 1)
        self.assertEqual(self.reg.get(item)["status"], "done")

    def test_reversible_unknown_enters_owner_queue(self):
        item_id = core.add_decision(self.reg, "Unclassified call", now=T0)
        self.assertTrue(self.reg.get(item_id)["needs_confirmation"])
        self.assertIn(item_id,
                      [q["id"] for q in self.reg.decision_queue(now=T0)])
        ok_id = core.add_decision(self.reg, "Reversible call", now=T0,
                                  reversible=True)
        self.assertNotIn(ok_id,
                         [q["id"] for q in self.reg.decision_queue(now=T0)])

    # 3. Escalation cap, weight gate, prediction log/backtest
    def test_escalation_cap_and_deadline_block_only(self):
        for i in range(8):
            self.reg.add_item("action", f"Overdue {i}", owner="a",
                              due="2026-01-05", source_ts=T0, now=T0)
        # High score from missing fields only: must not escalate.
        vague, _ = self.reg.add_item("question", "Vague thing", now=T0)
        result = core.run_job(
            self.reg, {"name": "hourly-triage", "cadence_hours": 1,
                       "action": "hourly-triage"}, now=T1)
        self.assertEqual(result["status"], "ok")
        escalated = [a for a in self.reg.conn.execute(
            "SELECT item_id FROM labels WHERE label='predicted-high-risk'")]
        self.assertLessEqual(len(escalated), core.ESCALATION_CAP_PER_RUN)
        self.assertNotIn(vague, [r[0] for r in escalated])
        # Predictions were logged before outcomes.
        logged = self.reg.conn.execute(
            "SELECT COUNT(*) FROM predictions").fetchone()[0]
        self.assertGreater(logged, 0)

    def test_weight_gate_needs_30_both_classes(self):
        for i in range(29):
            self.reg.add_item("action", f"Late {i}", owner="a",
                              due="2026-01-20", source_ts=T0, now=T0)
        result = core.update_weights(self.reg, now=T1)
        self.assertFalse(result["updated"])
        self.assertIn("weight gate", result["reason"])
        for i in range(5):
            item, _ = self.reg.add_item("action", f"Done {i}", owner="a",
                                        due="2026-01-20", source_ts=T0,
                                        now=T0)
            self.reg.close_item(item, now=parse_dt("2026-01-19"))
        result = core.update_weights(self.reg, now=T1)
        self.assertTrue(result["updated"])

    def test_prediction_backtest_excludes_hindsight(self):
        late, _ = self.reg.add_item("action", "Will be late", owner="a",
                                    due="2026-01-20", source_ts=T0,
                                    now=T0)
        ontime, _ = self.reg.add_item("action", "Will finish", owner="a",
                                      due="2026-01-20", source_ts=T0,
                                      now=T0)
        preds = [core.predict_item(self.reg, late, now=T0),
                 core.predict_item(self.reg, ontime, now=T0)]
        preds[0]["risk_score"] = 0.9
        preds[1]["risk_score"] = 0.1
        core.log_predictions(self.reg, preds, now=T0)
        # Hindsight prediction after the due date: excluded.
        core.log_predictions(
            self.reg, [{"item_id": late, "risk_score": 0.99,
                        "basis": {}, "model": "x"}],
            now=parse_dt("2026-01-25"))
        self.reg.close_item(ontime, now=parse_dt("2026-01-19"))
        result = core.prediction_backtest(self.reg, now=T1)
        self.assertEqual(result["scored_items"], 2)
        self.assertEqual(result["tp"], 1)
        self.assertEqual(result["tn"], 1)
        self.assertEqual(result["precision"], 1.0)
        self.assertEqual(result["recall"], 1.0)
        self.assertGreaterEqual(
            result["excluded_hindsight_or_unknown"], 1)

    # 4. Label ledger: one source one vote, priority, auto cadence
    def test_one_source_one_vote_and_priority(self):
        item, _ = self.reg.add_item("action", "Vendor", now=T0)
        for _ in range(5):
            self.reg.add_label(item, "risk", weight=0.9, source="auto",
                               source_trust=0.5, now=T0)
        state = self.reg.label_state(item, now=T0)
        # Five auto assertions count once: 0.9 * 0.5, not 5x.
        self.assertAlmostEqual(state["risk"]["score"], 0.45)
        self.assertEqual(state["risk"]["assertions"], 5)
        # Human assertion supersedes auto on the same label.
        self.reg.add_label(item, "risk", weight=0.2, source="manual", principal=OWNER,
                           now=T0)
        state = self.reg.label_state(item, now=T0)
        # Human label weighs 10x (v1.20): 0.2 * 10.
        self.assertAlmostEqual(state["risk"]["score"], 2.0)
        # Supervisor beats auto but not human.
        item2, _ = self.reg.add_item("action", "Other", now=T0)
        self.reg.add_label(item2, "risk", weight=0.9, source="auto",
                           source_trust=0.5, now=T0)
        self.reg.add_label(item2, "risk", weight=0.6,
                           source="supervisor", now=T0)
        self.assertAlmostEqual(
            self.reg.label_state(item2, now=T0)["risk"]["score"], 0.6)

    def test_auto_label_only_on_change_or_7_days(self):
        item, _ = self.reg.add_item("question", "Decide?",
                                    due="2026-01-10", source_ts=T0,
                                    now=T0)
        first = core.auto_label(self.reg, now=T1)
        self.assertTrue(first)
        # Same derived weights next day: nothing re-asserted.
        self.assertEqual(
            core.auto_label(self.reg, now=parse_dt("2026-02-02")), [])
        # After 7 days it refreshes.
        refreshed = core.auto_label(self.reg, now=parse_dt("2026-02-09"))
        self.assertTrue(refreshed)

    # 5. Premise-gate bypasses
    def test_premise_bypasses_flag(self):
        self.reg.add_premise("diet", "no pork", keywords="pork", now=T0)
        self.assertEqual(len(self.reg.check_premises(
            "Do not avoid pork at dinner")), 1)
        self.assertEqual(len(self.reg.check_premises(
            "Avoid chicken, serve pork instead")), 1)
        self.assertEqual(len(self.reg.check_premises(
            "豚肉は禁止だが、豚肉を出すことにした")), 1)
        # Compliant forms still pass.
        self.assertEqual(self.reg.check_premises("Avoid pork"), [])
        self.assertEqual(self.reg.check_premises("豚肉は禁止です"), [])
        self.assertEqual(self.reg.check_premises(
            "pork-free menu, no fish"), [])


if __name__ == "__main__":
    unittest.main()
