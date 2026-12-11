"""File watcher: poll an inbox directory and import new files exactly
once (the register's record hashes make re-imports no-ops, so the
watcher can be restarted safely). Anti-polling: after max_idle_checks
consecutive empty passes the interval backs off exponentially up to
max_interval_seconds; any import resets it.
"""
from __future__ import annotations

import time
from pathlib import Path

from .. import core

SUFFIXES = {".txt", ".md", ".json"}


def watch_once(register, inbox_dir, now=None):
    """One pass. Returns aggregate import stats."""
    inbox = Path(inbox_dir)
    inbox.mkdir(parents=True, exist_ok=True)
    totals = {"files": 0, "records": 0, "skipped": 0, "added": 0,
              "merged": 0, "needs_confirmation": 0}
    for path in sorted(inbox.iterdir()):
        if path.is_file() and path.suffix.lower() in SUFFIXES:
            stats = core.import_records(
                register, core.load_records(path), now=now)
            totals["files"] += 1
            for key in totals:
                if key != "files":
                    totals[key] += stats.get(key, 0)
    return totals


def watch(register, inbox_dir="inbox", interval_seconds=30,
          max_interval_seconds=900, max_idle_checks=3, passes=None,
          sleep=time.sleep):
    """Loop until KeyboardInterrupt, or for `passes` passes (tests)."""
    interval = interval_seconds
    idle = 0
    done = 0
    while passes is None or done < passes:
        stats = watch_once(register, inbox_dir)
        done += 1
        if stats["records"]:
            idle = 0
            interval = interval_seconds
            print(f"watch: imported {stats}")
        else:
            idle += 1
            if idle > max_idle_checks:
                interval = min(max_interval_seconds, interval * 2)
        if passes is not None and done >= passes:
            break
        sleep(interval)
    return done
