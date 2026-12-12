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
  re-asserted within 7 days with no intervening assertion for that
  (item, label, source) (append-only ledger: a weight that changed
  and changed back, e.g. 0.7 -> 0.95 -> 0.7, is a state return, not
  a duplicate; counting all same-weight pairs also inflated
  combinatorially, n repeats counting n(n-1)/2);
- empty normalized titles (merge-collision risk);
- orphan labels (item_id with no item);
- false overdue: auto overdue-risk at weight >= 0.95 asserted on
  or before a date-only due date (due date is inclusive; see
  core.due_deadline). Historical rows from before that fix will
  count here until they age out of relevance; they are evidence,
  not deleted.
- stale expected jobs: a scheduled job whose last ok run is older
  than twice its cadence (the watchdog convention). A job that has
  never run ok is missing/unmeasured, not a violation: a fresh
  install has not broken anything yet. Each stale job is named in
  freshness.stale_jobs with age, cadence, threshold, the median
  interval between its ok runs, and structural=true when that median
  interval alone exceeds the threshold: the observed runner cadence
  then guarantees staleness in the tail of every cycle, which is a
  schedule/runner mismatch to fix, not a job that stopped. The count
  stays a violation either way; relaxing the cadence to green the
  gate would hide the mismatch.
- completeness: missing-field counts carry no denominator and no
  overlap, so "67 missing due" cannot distinguish 67/70 from
  67/700, nor scattered gaps from zero fully specified items.
  completeness reports open_total, per-field missing rate, and
  missing_any / missing_all / fully_specified counts with rates.
  Rates are None when there are no open items: unidentifiable is
  not zero. Counts only, never titles, so the block is safe to
  publish as an anonymized aggregate.
- predictions stale vs last triage: hourly-triage logs predictions
  in the same cycle it runs, so a newest prediction older than the
  last ok triage run (beyond a 60s tolerance) means the cycle
  claimed ok without producing its predictions. Open items without
  a fresh prediction are missing, not violations: predict_all caps
  at the top 20 by risk, so full coverage was never the design.
"""
from __future__ import annotations

import statistics
from datetime import timedelta

from .core import DEFAULT_SCHEDULE, OPEN_STATUSES, parse_dt, utcnow


def check_invariants(register, now=None, schedule=None,
                     prediction_fresh_hours=2.0):
    now = now or utcnow()
    schedule = schedule if schedule is not None else DEFAULT_SCHEDULE
    conn = register.conn
    one = lambda sql: conn.execute(sql).fetchone()[0]
    violations = {
        "duplicate_label_assertions_7d": one(
            "SELECT COUNT(*) FROM labels a JOIN labels b "
            "ON a.item_id=b.item_id AND a.label=b.label "
            "AND a.source=b.source AND a.weight=b.weight "
            "AND a.id<b.id AND a.invalidates=0 AND b.invalidates=0 "
            "AND julianday(b.created_at)-julianday(a.created_at) "
            "BETWEEN 0 AND 7 "
            "AND NOT EXISTS (SELECT 1 FROM labels c "
            "WHERE c.item_id=a.item_id AND c.label=a.label "
            "AND c.source=a.source AND a.id<c.id AND c.id<b.id)"),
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
    job_age_hours = {}
    stale_detail = []
    stale_jobs = never_run = 0
    for job in schedule.get("jobs", []):
        row = conn.execute(
            "SELECT MAX(ran_at) FROM job_runs "
            "WHERE job=? AND status='ok'", (job["name"],)).fetchone()
        last = parse_dt(row[0]) if row else None
        if last is None:
            job_age_hours[job["name"]] = None
            never_run += 1
            continue
        age_h = (now - last).total_seconds() / 3600
        job_age_hours[job["name"]] = round(age_h, 2)
        if age_h > 2 * job["cadence_hours"]:
            stale_jobs += 1
            runs = [parse_dt(r[0]) for r in conn.execute(
                "SELECT ran_at FROM job_runs WHERE job=? "
                "AND status='ok' ORDER BY ran_at", (job["name"],))]
            intervals = [(b - a).total_seconds() / 3600
                         for a, b in zip(runs, runs[1:])]
            median_iv = (round(statistics.median(intervals), 2)
                         if intervals else None)
            stale_detail.append({
                "name": job["name"],
                "age_hours": round(age_h, 2),
                "cadence_hours": job["cadence_hours"],
                "threshold_hours": 2 * job["cadence_hours"],
                "median_interval_hours": median_iv,
                "structural": bool(median_iv is not None and
                                   median_iv > 2 * job["cadence_hours"]),
            })
    violations["stale_expected_jobs"] = stale_jobs
    missing["expected_jobs_never_run_ok"] = never_run

    triage = conn.execute(
        "SELECT MAX(ran_at) FROM job_runs "
        "WHERE job='hourly-triage' AND status='ok'").fetchone()
    last_triage = parse_dt(triage[0]) if triage else None
    newest = conn.execute(
        "SELECT MAX(predicted_at) FROM predictions").fetchone()
    newest_pred = parse_dt(newest[0]) if newest else None
    violations["predictions_stale_vs_last_triage"] = int(
        last_triage is not None and (
            newest_pred is None
            or newest_pred < last_triage - timedelta(seconds=60)))
    fresh_since = now - timedelta(hours=prediction_fresh_hours)
    missing["open_without_fresh_prediction"] = conn.execute(
        "SELECT COUNT(*) FROM items i WHERE i.status IN (%s) "
        "AND NOT EXISTS (SELECT 1 FROM predictions p "
        "WHERE p.item_id=i.id AND p.predicted_at>=?)"
        % ",".join("?" * len(OPEN_STATUSES)),
        (*OPEN_STATUSES,
         fresh_since.strftime("%Y-%m-%dT%H:%M:%S"))).fetchone()[0]
    open_total = one(
        "SELECT COUNT(*) FROM items "
        "WHERE status NOT IN ('done','closed')")
    gap = ("(due IS NULL OR source_ts IS NULL "
           "OR definition_of_done IS NULL OR definition_of_done='')")
    all_gap = ("(due IS NULL AND source_ts IS NULL "
               "AND (definition_of_done IS NULL "
               "OR definition_of_done=''))")
    missing_any = one(
        "SELECT COUNT(*) FROM items WHERE status NOT IN "
        "('done','closed') AND " + gap)
    missing_all = one(
        "SELECT COUNT(*) FROM items WHERE status NOT IN "
        "('done','closed') AND " + all_gap)
    rate = lambda n: (round(n / open_total, 4)
                      if open_total else None)
    completeness = {
        "open_total": open_total,
        "missing_due_rate": rate(missing["open_missing_due"]),
        "missing_source_ts_rate": rate(
            missing["open_missing_source_ts"]),
        "missing_definition_of_done_rate": rate(
            missing["open_missing_definition_of_done"]),
        "missing_any": missing_any,
        "missing_any_rate": rate(missing_any),
        "missing_all": missing_all,
        "missing_all_rate": rate(missing_all),
        "fully_specified": open_total - missing_any,
        "fully_specified_rate": rate(open_total - missing_any),
    }
    freshness = {
        "job_age_hours": job_age_hours,
        "stale_jobs": stale_detail,
        "newest_prediction_age_hours": (
            round((now - newest_pred).total_seconds() / 3600, 2)
            if newest_pred else None),
    }
    return {"ok": all(v == 0 for v in violations.values()),
            "violations": violations, "missing": missing,
            "completeness": completeness, "freshness": freshness}
