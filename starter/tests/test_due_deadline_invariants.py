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


if __name__ == "__main__":
    unittest.main()
