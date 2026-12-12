"""File-drop adapter: one drop directory for every import format.

Supersedes the narrow paths that came before it (watch.py and
core.process_inbox accept only .txt/.md/.json): a dropped file is
dispatched by suffix to the matching parser, imported exactly once,
then moved to ``processed/``. A file that fails to parse is moved to
``failed/`` with an ``.error.txt`` sidecar and the scan continues with
the next file; one bad drop never blocks the rest. Files still being
copied are deferred by a settle window on mtime, and ``.part`` /
``.tmp`` / hidden files are ignored entirely.

Trust: default tier is external, so dropped content needs owner
confirmation before it becomes work. A drop directory only the owner
writes to may pass trust_tier="owner" explicitly; that is an operator
decision, recorded here rather than assumed.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from .. import core
from .calendar_ics import records_from_ics
from .feeds import records_from_feed
from .mailbox_import import records_from_eml, records_from_mbox

SUFFIXES = {".txt", ".md", ".json", ".xml", ".rss", ".atom",
            ".mbox", ".eml", ".ics"}
_IGNORED_SUFFIXES = {".part", ".tmp", ".swp", ".crdownload"}


def records_for_file(path, source=None):
    """Dispatch one file to its parser by suffix."""
    path = Path(path)
    source = source or f"filedrop/{path.name}"
    suffix = path.suffix.lower()
    if suffix in (".txt", ".md", ".json"):
        return core.load_records(path, source=source)
    if suffix in (".xml", ".rss", ".atom"):
        return records_from_feed(path.read_bytes(), source=source)
    if suffix == ".mbox":
        return records_from_mbox(path, source=source)
    if suffix == ".eml":
        return records_from_eml(path, source=source)
    if suffix == ".ics":
        return records_from_ics(path.read_bytes(), source=source)
    raise ValueError(f"unsupported file-drop suffix: {suffix or '(none)'}")


def _move_aside(path, dest_dir):
    """Move without ever overwriting: on a name collision the content
    hash disambiguates, then a counter."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / path.name
    if dest.exists():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:8]
        dest = dest_dir / f"{path.stem}-{digest}{path.suffix}"
        counter = 2
        while dest.exists():
            dest = dest_dir / f"{path.stem}-{digest}-{counter}{path.suffix}"
            counter += 1
    path.rename(dest)
    return dest


def scan_once(register, drop_dir, now=None, trust_tier="external",
              move=True, settle_seconds=0, clock=time.time):
    """One pass over the drop directory. Returns aggregate stats;
    per-file failures are in stats['errors'] and never raise."""
    if trust_tier not in core.TRUST_TIERS:
        raise ValueError(f"unknown trust tier: {trust_tier}")
    drop = Path(drop_dir)
    drop.mkdir(parents=True, exist_ok=True)
    totals = {"files": 0, "imported_files": 0, "failed": 0,
              "deferred": 0, "skipped_unsupported": 0, "records": 0,
              "skipped": 0, "added": 0, "merged": 0,
              "needs_confirmation": 0, "errors": []}
    for path in sorted(drop.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        suffix = path.suffix.lower()
        if suffix in _IGNORED_SUFFIXES:
            continue
        if suffix not in SUFFIXES:
            totals["skipped_unsupported"] += 1
            continue
        if settle_seconds and clock() - path.stat().st_mtime < settle_seconds:
            totals["deferred"] += 1
            continue
        totals["files"] += 1
        try:
            records = records_for_file(path)
            stats = core.import_records(
                register, records, now=now,
                force_confirmation=(trust_tier != "owner"),
                trust_tier=trust_tier)
        except Exception as exc:  # quarantine, then keep scanning
            totals["failed"] += 1
            totals["errors"].append(
                {"file": path.name, "error": f"{type(exc).__name__}: {exc}"})
            if move:
                failed = _move_aside(path, drop / "failed")
                stamp = datetime.now(timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%SZ")
                (failed.with_name(failed.name + ".error.txt")).write_text(
                    f"{stamp} {type(exc).__name__}: {exc}\n",
                    encoding="utf-8")
            continue
        totals["imported_files"] += 1
        for key in ("records", "skipped", "added", "merged",
                    "needs_confirmation"):
            totals[key] += stats.get(key, 0)
        if move:
            _move_aside(path, drop / "processed")
    register.audit("filedrop", json.dumps(
        {k: v for k, v in totals.items() if k != "errors"}), now)
    return totals
