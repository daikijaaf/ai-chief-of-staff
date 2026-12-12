"""Date-only due semantics + invariant gate (2026-12-12 evolution).

Regression: date-only due read as start-of-day marked items
overdue (weight 0.95) on the morning of their due date.
"""
import unittest
from datetime import datetime

from chief.core import Register, auto_label, due_deadline
from chief.invariants import check_invariants


class DueDeadlineTest(unittest.TestCase):
    def test_date_only_is_inclusive_day(self):
        self.assertEqual(due_deadline("2026-12-12"),
                         datetime(2026, 12, 13))

    def test_datetime_keeps_exact_instant(self):
        self.assertEqual(due_deadline("2026-12-12T09:00:00"),
                         datetime(2026, 12, 12, 9))

    def test_none_and_garbage(self):
        self.assertIsNone(due_deadline(None))
        self.assertIsNone(due_deadline("soon"))

    def test_auto_label_not_overdue_on_due_date_morning(self):
        reg = Register(":memory:")
        item_id, _ = reg.add_item("action", "due today", owner="o",
                                  due="2026-12-12")
        added = auto_label(reg, now=datetime(2026, 12, 12, 0, 30))
        weights = {a["label"]: a["weight"] for a in added
                   if a["item_id"] == item_id}
        self.assertEqual(weights.get("overdue-risk"), 0.7)  # due-soon

    def test_auto_label_overdue_day_after(self):
        reg = Register(":memory:")
        item_id, _ = reg.add_item("action", "due yesterday", owner="o",
                                  due="2026-12-12")
        added = auto_label(reg, now=datetime(2026, 12, 13, 0, 30))
        weights = {a["label"]: a["weight"] for a in added
                   if a["item_id"] == item_id}
        self.assertEqual(weights.get("overdue-risk"), 0.95)


class InvariantsTest(unittest.TestCase):
    def test_clean_register_ok_and_missing_reported(self):
        reg = Register(":memory:")
        reg.add_item("action", "no due here", owner="o")
        report = check_invariants(reg)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["missing"]["open_missing_due"], 1)

    def test_false_overdue_detected(self):
        reg = Register(":memory:")
        item_id, _ = reg.add_item("action", "x", owner="o",
                                  due="2026-12-12")
        reg.add_label(item_id, "overdue-risk", weight=0.95,
                      source="auto", now=datetime(2026, 12, 12, 1))
        report = check_invariants(reg)
        self.assertFalse(report["ok"])
        self.assertEqual(
            report["violations"]["false_overdue_on_due_date"], 1)


class DuplicateLabelTest(unittest.TestCase):
    def _seq(self, reg, item_id, weights):
        for i, w in enumerate(weights):
            reg.add_label(item_id, "overdue-risk", weight=w,
                          source="auto",
                          now=datetime(2026, 12, 11, 17 + i))

    def test_consecutive_repeat_is_duplicate(self):
        reg = Register(":memory:")
        item_id, _ = reg.add_item("action", "x", owner="o")
        self._seq(reg, item_id, [0.7, 0.7])
        r = check_invariants(reg, now=datetime(2026, 12, 12, 12))
        self.assertEqual(
            r["violations"]["duplicate_label_assertions_7d"], 1)

    def test_weight_return_is_not_duplicate(self):
        # 0.7 -> 0.95 -> 0.7: state changed and changed back.
        reg = Register(":memory:")
        item_id, _ = reg.add_item("action", "x", owner="o")
        self._seq(reg, item_id, [0.7, 0.95, 0.7])
        r = check_invariants(reg, now=datetime(2026, 12, 12, 12))
        self.assertEqual(
            r["violations"]["duplicate_label_assertions_7d"], 0)

    def test_flood_counts_adjacent_not_combinatorial(self):
        reg = Register(":memory:")
        item_id, _ = reg.add_item("action", "x", owner="o")
        self._seq(reg, item_id, [0.7, 0.7, 0.7])
        r = check_invariants(reg, now=datetime(2026, 12, 12, 12))
        self.assertEqual(
            r["violations"]["duplicate_label_assertions_7d"], 2)


class FreshnessInvariantsTest(unittest.TestCase):
    SCHED = {"jobs": [{"name": "hourly-triage", "cadence_hours": 1},
                      {"name": "weekly-x", "cadence_hours": 168}]}

    def _job(self, reg, name, ran_at, status="ok"):
        reg.conn.execute(
            "INSERT INTO job_runs(job,ran_at,status,detail) "
            "VALUES(?,?,?,'')", (name, ran_at, status))
        reg.conn.commit()

    def test_never_run_is_missing_not_violation(self):
        reg = Register(":memory:")
        r = check_invariants(reg, now=datetime(2026, 12, 12, 12),
                             schedule=self.SCHED)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["missing"]["expected_jobs_never_run_ok"], 2)
        self.assertIsNone(r["freshness"]["job_age_hours"]["weekly-x"])

    def test_stale_job_and_stale_predictions_are_violations(self):
        reg = Register(":memory:")
        item_id, _ = reg.add_item("action", "x", owner="o")
        self._job(reg, "hourly-triage", "2026-12-12T08:00:00")
        reg.conn.execute(
            "INSERT INTO predictions(item_id,predicted_at,score) "
            "VALUES(?,'2026-12-12T07:00:00',0.5)", (item_id,))
        reg.conn.commit()
        r = check_invariants(reg, now=datetime(2026, 12, 12, 12),
                             schedule=self.SCHED)
        self.assertFalse(r["ok"])
        self.assertEqual(r["violations"]["stale_expected_jobs"], 1)
        self.assertEqual(
            r["violations"]["predictions_stale_vs_last_triage"], 1)
        self.assertEqual(r["missing"]["open_without_fresh_prediction"], 1)

    def test_same_cycle_prediction_passes(self):
        reg = Register(":memory:")
        item_id, _ = reg.add_item("action", "x", owner="o")
        self._job(reg, "hourly-triage", "2026-12-12T11:30:00")
        reg.conn.execute(
            "INSERT INTO predictions(item_id,predicted_at,score) "
            "VALUES(?,'2026-12-12T11:30:00',0.5)", (item_id,))
        reg.conn.commit()
        r = check_invariants(reg, now=datetime(2026, 12, 12, 12),
                             schedule=self.SCHED)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["missing"]["open_without_fresh_prediction"], 0)

    def test_stale_job_named_with_structural_flag(self):
        # Runner every 1h, cadence 0.25h: threshold 0.5h, median
        # interval 1.0h > threshold, so staleness is structural.
        reg = Register(":memory:")
        for t in ("2026-12-12T09:00:00", "2026-12-12T10:00:00",
                  "2026-12-12T11:00:00"):
            self._job(reg, "chat-check", t)
        sched = {"jobs": [{"name": "chat-check",
                           "cadence_hours": 0.25}]}
        r = check_invariants(reg, now=datetime(2026, 12, 12, 12),
                             schedule=sched)
        self.assertEqual(r["violations"]["stale_expected_jobs"], 1)
        d = r["freshness"]["stale_jobs"][0]
        self.assertEqual(d["name"], "chat-check")
        self.assertEqual(d["age_hours"], 1.0)
        self.assertEqual(d["threshold_hours"], 0.5)
        self.assertEqual(d["median_interval_hours"], 1.0)
        self.assertTrue(d["structural"])

    def test_stopped_job_is_not_structural(self):
        # Runner matched cadence, then stopped: stale, not structural.
        reg = Register(":memory:")
        for t in ("2026-12-12T08:00:00", "2026-12-12T08:15:00",
                  "2026-12-12T08:30:00"):
            self._job(reg, "chat-check", t)
        sched = {"jobs": [{"name": "chat-check",
                           "cadence_hours": 0.25}]}
        r = check_invariants(reg, now=datetime(2026, 12, 12, 12),
                             schedule=sched)
        d = r["freshness"]["stale_jobs"][0]
        self.assertEqual(d["median_interval_hours"], 0.25)
        self.assertFalse(d["structural"])


class CompletenessTest(unittest.TestCase):
    def test_rates_and_overlap(self):
        reg = Register(":memory:")
        reg.add_item("action", "full", owner="o", due="2026-12-20",
                     source_ts="2026-12-12T09:00:00",
                     definition_of_done="shipped")
        reg.add_item("action", "bare", owner="o")
        reg.add_item("action", "due only", owner="o",
                     due="2026-12-20")
        c = check_invariants(reg)["completeness"]
        self.assertEqual(c["open_total"], 3)
        self.assertEqual(c["missing_due_rate"], round(1 / 3, 4))
        self.assertEqual(c["missing_any"], 2)
        self.assertEqual(c["missing_all"], 1)
        self.assertEqual(c["fully_specified"], 1)
        self.assertEqual(c["fully_specified_rate"], round(1 / 3, 4))

    def test_no_open_items_rate_is_none_not_zero(self):
        reg = Register(":memory:")
        c = check_invariants(reg)["completeness"]
        self.assertEqual(c["open_total"], 0)
        self.assertIsNone(c["missing_any_rate"])
        self.assertIsNone(c["fully_specified_rate"])


if __name__ == "__main__":
    unittest.main()
