"""Invariant gate (supervisor correction #13, 2026-12-12).

Rules existed in a ledger file while violations recurred, because
nothing mechanical checked them. This module is that check: pure
read-only queries over the register, each returning a count that
must be zero (violations) or a measured quantity (missing fields,
reported, never silently zero). A cycle may not report "ok" while
any violation count is non-zero; missing-field counts are state,
not health, and are reported as unmeasured.

Checks:
- duplicate label assertions: same (item, label, source, weight)
  re-asserted within 7 days (append-only ledger, so re-assertion
  with a changed weight is a new claim, not a duplicate);
- empty normalized titles (merge-collision risk);
- orphan labels (item_id with no item);
- false overdue: auto overdue-risk at weight >= 0.95 asserted on
  or before a date-only due date (due date is inclusive; see
  core.due_deadline). Historical rows from before that fix will
  count here until they age out of relevance; they are evidence,
  not deleted.
"""
from __future__ import annotations


def check_invariants(register):
    conn = register.conn
    one = lambda sql: conn.execute(sql).fetchone()[0]
    violations = {
        "duplicate_label_assertions_7d": one(
            "SELECT COUNT(*) FROM labels a JOIN labels b "
            "ON a.item_id=b.item_id AND a.label=b.label "
            "AND a.source=b.source AND a.weight=b.weight "
            "AND a.id<b.id AND a.invalidates=0 AND b.invalidates=0 "
            "AND julianday(b.created_at)-julianday(a.created_at) "
            "BETWEEN 0 AND 7"),
        "empty_normalized": one(
            "SELECT COUNT(*) FROM items WHERE normalized=''"),
        "orphan_labels": one(
            "SELECT COUNT(*) FROM labels l LEFT JOIN items i "
            "ON i.id=l.item_id WHERE i.id IS NULL"),
        "false_overdue_on_due_date": one(
            "SELECT COUNT(*) FROM labels l JOIN items i "
            "ON i.id=l.item_id WHERE l.label='overdue-risk' "
            "AND l.source='auto' AND l.weight>=0.95 "
            "AND length(i.due)=10 "
            "AND date(l.created_at)<=date(i.due)"),
    }
    missing = {
        "open_missing_due": one(
            "SELECT COUNT(*) FROM items WHERE due IS NULL "
            "AND status NOT IN ('done','closed')"),
        "open_missing_source_ts": one(
            "SELECT COUNT(*) FROM items WHERE source_ts IS NULL "
            "AND status NOT IN ('done','closed')"),
        "open_missing_definition_of_done": one(
            "SELECT COUNT(*) FROM items "
            "WHERE (definition_of_done IS NULL "
            "OR definition_of_done='') "
            "AND status NOT IN ('done','closed')"),
    }
    return {"ok": all(v == 0 for v in violations.values()),
            "violations": violations, "missing": missing}
