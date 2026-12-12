"""File watcher: poll an inbox directory and import new files exactly
once (the register's record hashes make re-imports no-ops, so the
watcher can be restarted safely). Anti-polling: after max_idle_checks
consecutive empty passes the interval backs off exponentially up to
max_interval_seconds; any import resets it.

Parsing is dispatched by suffix through adapters.filedrop, so feeds,
mbox, .eml, and .ics drops import here too. Unlike filedrop.scan_once
the watcher never moves files; a parse failure is counted and skipped
rather than quarantined. For move/quarantine semantics use filedrop.
"""
from __future__ import annotations

import time
from pathlib import Path

from .. import core
from .filedrop import SUFFIXES, records_for_file


def watch_once(register, inbox_dir, now=None):
    """One pass. Returns aggregate import stats."""
    inbox = Path(inbox_dir)
    inbox.mkdir(parents=True, exist_ok=True)
    totals = {"files": 0, "records": 0, "skipped": 0, "added": 0,
              "merged": 0, "needs_confirmation": 0, "failed": 0}
    for path in sorted(inbox.iterdir()):
        if path.is_file() and path.suffix.lower() in SUFFIXES:
            totals["files"] += 1
            try:
                # source=path.name preserves the record hashes the
                # pre-dispatch watcher wrote, so an upgrade does not
                # re-import everything once.
                stats = core.import_records(
                    register, records_for_file(path, source=path.name),
                    now=now)
            except Exception:
                totals["failed"] += 1
                continue
            for key in totals:
                if key not in ("files", "failed"):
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
