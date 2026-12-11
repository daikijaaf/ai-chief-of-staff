"""Four-week synthetic pilot SIMULATION through the real starter paths.

This is a simulation, not a pilot: invented company, invented chat,
deterministic generator. It proves the mechanics compose over time
(ingestion, dedup, status updates, stale detection, decision queue,
market brief, evolution review, board report) and measures counts.
It says nothing about real-world usefulness.

Run: python3 eval/pilot_simulation.py
"""
import json
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chief import core  # noqa: E402
from chief.core import Record, Register  # noqa: E402

OWNERS = ["OwnerA", "OwnerB", "OwnerC", "OwnerD"]


def day_records(day, base):
    """One synthetic day of chat + meeting notes."""
    date = base + timedelta(days=day)
    stamp = date.strftime("%Y-%m-%dT09:00:00")
    due = (date + timedelta(days=5)).strftime("%Y-%m-%d")
    lines = [
        f"Action: @{OWNERS[day % 4]} by {due}: workstream task {day}",
        f"Decision: scope choice {day} approved",
    ]
    if day % 3 == 0:
        lines.append(f"Risk: dependency {day} may slip")
    if day % 4 == 0:
        lines.append(f"Open question: owner for stream {day}?")
    if day % 5 == 0 and day > 0:
        lines.append(f"Done: workstream task {day - 5}")
    if day % 7 == 0:
        lines.append(f"Watch: market signal {day}")
    return [Record("sim-chat", stamp, OWNERS[day % 4], "\n".join(lines))]


def run_simulation():
    base = datetime(2026, 1, 5)  # core uses naive UTC datetimes
    with tempfile.TemporaryDirectory() as tmp:
        reg = Register(str(Path(tmp) / "sim.db"))
        core.set_vision(reg, "Become the trusted pilot partner",
                        constants="user, revenue, transaction",
                        horizon="12 months", now=base)
        totals = {"records": 0, "added": 0, "merged": 0, "skipped": 0,
                  "status_updates": 0, "needs_confirmation": 0}
        weekly = []
        for day in range(28):
            now = base + timedelta(days=day)
            stats = core.import_records(reg, day_records(day, base), now=now)
            for key in totals:
                totals[key] += stats[key]
            # Re-import the same day: exactly-once must skip it.
            again = core.import_records(reg, day_records(day, base), now=now)
            totals["skipped"] += again["skipped"]
            if day % 7 == 6:
                core.run_due(reg, core.load_schedule(),
                             out_dir=str(Path(tmp) / "out"), now=now)
                weekly.append({
                    "week": day // 7 + 1,
                    "open_items": len(reg.list_items(status="open")),
                    "stale_7d": len(reg.stale_items(now=now)),
                    "decision_queue": len(reg.decision_queue(now=now)),
                })
        end = base + timedelta(days=28)
        result = {
            "label": "SIMULATION (synthetic company, not a real pilot)",
            "days": 28,
            "import_totals": totals,
            "weekly": weekly,
            "metrics_at_day_28": core.metrics(reg, now=end),
            "board_report_generated": bool(core.board_report(reg, now=end)),
            "evolution_review_generated": bool(
                core.evolution_review(reg, now=end)),
        }
        reg.close()
        return result


def perf_import(n=10_000):
    """Import timing for n synthetic records on this machine."""
    with tempfile.TemporaryDirectory() as tmp:
        reg = Register(str(Path(tmp) / "perf.db"))
        records = [Record("perf", f"2026-01-05T09:{i % 60:02d}:00", "OwnerA",
                          f"Decision: item {i}") for i in range(n)]
        start = time.perf_counter()
        stats = core.import_records(reg, records)
        elapsed = time.perf_counter() - start
        reg.close()
        return {"records": n, "added": stats["added"],
                "seconds": round(elapsed, 2),
                "records_per_second": round(n / elapsed),
                "caveat": "single run on the build machine; indicative only"}


if __name__ == "__main__":
    print(json.dumps({"simulation": run_simulation(),
                      "perf": perf_import()}, indent=2))
