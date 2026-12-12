"""Observability primitives: structured logging, metrics, health, doctor+.

Standard library only. Nothing in this module writes to the register:
logging goes to a stream, metrics live in memory or are derived from a
read-only snapshot (see chief.dashboard), and the doctor expansion only
inspects. Secrets are never logged or reported -- environment checks
report presence (set/unset), never values.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sqlite3
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

# Tables the dashboard/doctor expect in a healthy register. Optional
# tables (created lazily by feature modules) are reported, not required.
CORE_TABLES = ("items", "audit", "events", "conflicts", "premises",
               "research", "corrections", "job_runs", "labels")
OPTIONAL_TABLES = ("thoughts", "costs", "vision", "diagnosis",
                   "belief_edges", "proxy_shadow_log")

# Environment variables whose *presence* matters operationally. Values
# are credentials and must never appear in logs, health, or doctor.
TOKEN_ENV_VARS = ("CHIEF_WEBHOOK_TOKEN", "CHIEF_OWNER_TOKEN",
                  "CHIEF_OWNER_TOKEN_PRESENTED")

_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def is_loopback(host: str) -> bool:
    return (host or "").strip().lower() in _LOOPBACK_HOSTS


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------- structured logging

class JsonLogFormatter(logging.Formatter):
    """One JSON object per line: ts, level, logger, msg, plus any
    structured fields passed via ``extra={"fields": {...}}``."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": _utcnow_iso(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            payload.update(fields)
        if record.exc_info and record.exc_info[0] is not None:
            payload["error"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def get_logger(name: str = "chief", stream=None,
               level: int = logging.INFO) -> logging.Logger:
    """Logger emitting JSON lines. Idempotent per name: repeated calls
    do not stack handlers (which would duplicate every line)."""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False
    if not any(getattr(h, "_chief_json", False) for h in logger.handlers):
        handler = logging.StreamHandler(stream or sys.stderr)
        handler.setFormatter(JsonLogFormatter())
        handler._chief_json = True  # type: ignore[attr-defined]
        logger.addHandler(handler)
    return logger


def log_event(logger: logging.Logger, event: str, level: int = logging.INFO,
              **fields) -> None:
    logger.log(level, event, extra={"fields": fields})


# ------------------------------------------------------------------- metrics

_METRIC_NAME = re.compile(r"[^a-zA-Z0-9_]")


def _metric_name(name: str) -> str:
    cleaned = _METRIC_NAME.sub("_", str(name)).strip("_").lower()
    return cleaned or "unnamed"


def _label_text(labels: dict) -> str:
    if not labels:
        return ""
    parts = []
    for key in sorted(labels):
        value = str(labels[key]).replace("\\", "\\\\") \
                               .replace('"', '\\"').replace("\n", "\\n")
        parts.append(f'{_metric_name(key)}="{value}"')
    return "{" + ",".join(parts) + "}"


class MetricsRegistry:
    """In-memory counters/gauges with Prometheus-text and JSON export.

    Deliberately tiny: no histograms with buckets to misread, no
    persistence (the register is the system of record; process metrics
    reset on restart and say so via chief_process_uptime_seconds).
    """

    def __init__(self, prefix: str = "chief"):
        self.prefix = _metric_name(prefix)
        self._lock = threading.Lock()
        self._counters: dict[tuple, float] = {}
        self._gauges: dict[tuple, float] = {}
        self._started = datetime.now(timezone.utc)

    def _key(self, name, labels):
        return (_metric_name(name),
                tuple(sorted((str(k), str(v)) for k, v in (labels or {}).items())))

    def inc(self, name: str, value: float = 1.0, **labels) -> float:
        with self._lock:
            key = self._key(name, labels)
            self._counters[key] = self._counters.get(key, 0.0) + value
            return self._counters[key]

    def set_gauge(self, name: str, value: float, **labels) -> None:
        with self._lock:
            self._gauges[self._key(name, labels)] = float(value)

    def uptime_seconds(self) -> float:
        return (datetime.now(timezone.utc) - self._started).total_seconds()

    def to_dict(self) -> dict:
        with self._lock:
            counters = [{"name": f"{self.prefix}_{n}", "labels": dict(l),
                         "value": v}
                        for (n, l), v in sorted(self._counters.items())]
            gauges = [{"name": f"{self.prefix}_{n}", "labels": dict(l),
                       "value": v}
                      for (n, l), v in sorted(self._gauges.items())]
        return {"counters": counters, "gauges": gauges,
                "uptime_seconds": round(self.uptime_seconds(), 3)}

    def to_prometheus(self) -> str:
        data = self.to_dict()
        lines = []
        seen = set()
        for kind, entries in (("counter", data["counters"]),
                              ("gauge", data["gauges"])):
            for entry in entries:
                if entry["name"] not in seen:
                    lines.append(f"# TYPE {entry['name']} {kind}")
                    seen.add(entry["name"])
                lines.append(f"{entry['name']}{_label_text(entry['labels'])} "
                             f"{entry['value']:g}")
        lines.append(f"# TYPE {self.prefix}_process_uptime_seconds gauge")
        lines.append(f"{self.prefix}_process_uptime_seconds "
                     f"{data['uptime_seconds']:g}")
        return "\n".join(lines) + "\n"


def snapshot_metrics(snapshot: dict, registry: MetricsRegistry | None = None
                     ) -> MetricsRegistry:
    """Fold a dashboard snapshot (register/metrics/queue/traces/health)
    into a registry as gauges, so /metrics and `metrics-export` report
    register state, not just process state."""
    reg = registry or MetricsRegistry()
    metrics = snapshot.get("metrics") or {}
    for name in ("items_total", "stale_7d", "blocked", "decision_queue",
                 "conflicts_open", "needs_confirmation",
                 "research_entries", "corrections_logged",
                 "audit_entries"):
        if isinstance(metrics.get(name), (int, float)):
            reg.set_gauge(name, metrics[name])
    for status, count in (metrics.get("by_status") or {}).items():
        reg.set_gauge("items_by_status", count, status=status)
    for kind, count in (metrics.get("by_kind") or {}).items():
        reg.set_gauge("items_by_kind", count, kind=kind)
    traces = snapshot.get("traces") or {}
    if isinstance(traces.get("total"), (int, float)):
        reg.set_gauge("trace_events_total", traces["total"])
    for event_type, count in (traces.get("by_type") or {}).items():
        reg.set_gauge("trace_events_by_type", count, type=event_type)
    health = snapshot.get("health") or {}
    reg.set_gauge("health_ok", 1 if health.get("ok") else 0)
    return reg


# -------------------------------------------------------------------- health

def health_payload(checks: list[dict], version: str = "") -> dict:
    """checks: [{name, ok, detail}]. ok only if every check passes;
    degraded (some pass) is reported as ok=False with the split named,
    never rounded up to healthy."""
    passed = [c["name"] for c in checks if c.get("ok")]
    failed = [c["name"] for c in checks if not c.get("ok")]
    return {
        "ok": not failed,
        "status": "ok" if not failed else ("degraded" if passed else "down"),
        "version": version,
        "checked_at": _utcnow_iso(),
        "checks": checks,
        "failed": failed,
    }


# ------------------------------------------------------------ doctor expansion

def _ro_connect(db_path):
    """Open SQLite strictly read-only. Returns (conn, error). A missing
    file is an error, never silently created."""
    path = Path(db_path).expanduser()
    if not path.exists():
        return None, f"register not found at {path}; fix: run `chief init`"
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only=ON")
        return conn, None
    except sqlite3.Error as exc:
        return None, f"cannot open register read-only: {exc}"


def doctor_expansion(db_path="chief.db", schedule_path=None,
                     host: str = "127.0.0.1", port: int = 8792) -> list:
    """Extra checks beyond core.doctor, same (name, passed, detail)
    shape so the CLI can print both lists identically. Read-only:
    inspects the register, the filesystem, and env presence; creates
    and modifies nothing."""
    checks = []

    conn, error = _ro_connect(db_path)
    if conn is None:
        checks.append(("register opens read-only", False, error))
        checks.append(("core tables present", False,
                       "skipped: register not openable"))
    else:
        checks.append(("register opens read-only", True,
                       f"{db_path} (mode=ro; dashboard cannot mutate it)"))
        try:
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            missing = [t for t in CORE_TABLES if t not in tables]
            optional = [t for t in OPTIONAL_TABLES if t in tables]
            checks.append((
                "core tables present", not missing,
                ("all core tables present" if not missing
                 else f"missing {missing}; fix: open once with a normal "
                      "chief command to create/migrate the schema")
                + f"; optional present: {optional or 'none'}"))
            if "items" in tables:
                n = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
                checks.append(("register readable", True, f"{n} items"))
            journal = conn.execute("PRAGMA journal_mode").fetchone()[0]
            checks.append(("journal mode", True,
                           f"{journal} (WAL recommended if the dashboard "
                           "and a writer run concurrently)"))
        except sqlite3.Error as exc:
            checks.append(("core tables present", False, str(exc)))
        finally:
            conn.close()

    parent = Path(db_path).expanduser().parent
    probe_dir = parent if parent.exists() else Path(".")
    try:
        free_mb = shutil.disk_usage(probe_dir).free // (1024 * 1024)
        checks.append(("disk headroom", free_mb >= 100,
                       f"{free_mb} MB free at {probe_dir}"
                       + ("" if free_mb >= 100
                          else "; fix: free space before the register grows")))
    except OSError as exc:
        checks.append(("disk headroom", False, str(exc)))

    checks.append(("dashboard bind is loopback", is_loopback(host),
                   f"host={host} port={port}"
                   + ("" if is_loopback(host)
                      else "; non-loopback exposes item titles to the "
                           "network: only with --allow-remote behind TLS "
                           "and auth you operate")))
    checks.append(("dashboard port valid", 0 < int(port) < 65536,
                   f"port={port}"))

    present = [v for v in TOKEN_ENV_VARS if os.environ.get(v)]
    checks.append(("token env presence (values never shown)", True,
                   f"set: {present or 'none'}; unset tokens disable the "
                   "webhook/owner paths by design, they do not weaken them"))

    checks.append(("stdlib http/sqlite available", True,
                   f"Python {sys.version_info.major}.{sys.version_info.minor}"
                   f".{sys.version_info.micro}; dashboard needs no "
                   "third-party packages"))
    return checks
