"""Read-only local dashboard: register / metrics / queue / traces.

The vessel, not the brain: this server only *shows* state. It opens
the register with SQLite ``mode=ro`` + ``PRAGMA query_only``, answers
GET/HEAD only (everything else is 405), binds loopback by default, and
refuses a non-loopback bind unless the operator passes
``allow_remote=True`` explicitly. Remote auth: pass ``auth_token``
(>=16 chars) and every request must carry ``Authorization: Bearer
<token>`` (constant-time compare, per-source failure rate limit);
non-loopback without a token requires the explicit
``allow_unauthenticated_remote=True`` opt-in. TLS still belongs to
a reverse proxy the operator runs. Standard library only; no JavaScript required
(server-rendered HTML with a meta refresh).

Endpoints:
  GET /                 HTML dashboard (register, queue, traces)
  GET /healthz, /health JSON health (200 ok, 503 degraded/down)
  GET /api/snapshot     everything below in one JSON document
  GET /api/register     item counts + recent items (?limit=)
  GET /api/metrics      metrics dict (same keys as `chief metrics`)
  GET /api/queue        decision queue with age basis (?limit=)
  GET /api/traces       event-ledger traces (?limit=&type=)
  GET /api/doctor       doctor + expansion checks as JSON
  GET /metrics          Prometheus text exposition
"""
from __future__ import annotations

import html
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import observability
from .core import OPEN_STATUSES, parse_dt

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8792  # webhook `serve` owns 8791; dashboard sits beside it
MAX_LIMIT = 500


def package_version() -> str:
    try:
        from importlib.metadata import version
        return version("ai-chief-of-staff")
    except Exception:
        pass
    version_file = Path(__file__).resolve().parents[2] / "VERSION"
    try:
        return version_file.read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def _clamp_limit(raw, default=50) -> int:
    try:
        return max(1, min(MAX_LIMIT, int(raw)))
    except (TypeError, ValueError):
        return default


def _tables(conn) -> set:
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}


def _count(conn, tables, table, where="", args=()) -> int:
    if table not in tables:
        return 0
    return conn.execute(
        f"SELECT COUNT(*) FROM {table} {where}", args).fetchone()[0]


def _group_counts(conn, tables, table, column) -> dict:
    if table not in tables:
        return {}
    return {str(k): v for k, v in conn.execute(
        f"SELECT {column}, COUNT(*) FROM {table} GROUP BY {column}")}


def _rows(conn, sql, args=()) -> list[dict]:
    conn.row_factory = sqlite3.Row
    return [dict(r) for r in conn.execute(sql, args)]


def collect_snapshot(db_path, now=None, limit=50, trace_limit=50,
                     trace_type=None) -> dict:
    """One read-only snapshot. A missing/unreadable register yields a
    snapshot with health down and empty sections -- and creates
    nothing on disk."""
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    limit = _clamp_limit(limit)
    snapshot = {
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "version": package_version(),
        "db_path": str(db_path),
        "read_only": True,
        "register": {"items_total": 0, "by_status": {}, "by_kind": {},
                     "recent": []},
        "metrics": {},
        "queue": [],
        "traces": {"total": 0, "by_type": {}, "recent": []},
        "health": None,
    }
    conn, error = observability._ro_connect(db_path)
    if conn is None:
        snapshot["health"] = observability.health_payload(
            [{"name": "register opens read-only", "ok": False,
              "detail": error}], version=snapshot["version"])
        return snapshot
    try:
        tables = _tables(conn)
        missing = [t for t in observability.CORE_TABLES if t not in tables]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        checks = [
            {"name": "register opens read-only", "ok": True,
             "detail": f"{db_path} (mode=ro)"},
            {"name": "core tables present", "ok": not missing,
             "detail": "all core tables present" if not missing
                       else f"missing {missing}"},
            {"name": "register integrity", "ok": integrity == "ok",
             "detail": f"integrity_check={integrity}"},
        ]
        snapshot["health"] = observability.health_payload(
            checks, version=snapshot["version"])

        by_status = _group_counts(conn, tables, "items", "status")
        by_kind = _group_counts(conn, tables, "items", "kind")
        items_total = sum(by_status.values())
        recent = _rows(
            conn,
            "SELECT id,kind,title,owner,due,status,blocker,source_ref,"
            "needs_confirmation,created_at,updated_at FROM items "
            "ORDER BY updated_at DESC, id DESC LIMIT ?", (limit,)
        ) if "items" in tables else []
        snapshot["register"] = {
            "items_total": items_total, "by_status": by_status,
            "by_kind": by_kind, "recent": recent,
            "tables_present": sorted(tables),
        }

        open_placeholders = ",".join("?" * len(OPEN_STATUSES))
        stale_cutoff = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
        queue = _queue(conn, tables, now, limit)
        snapshot["queue"] = queue
        measured_ages = [q["age_days"] for q in queue
                         if q["age_basis"] == "source_ts"
                         and q["age_days"] is not None]
        snapshot["metrics"] = {
            "items_total": items_total,
            "by_status": by_status,
            "by_kind": by_kind,
            "stale_7d": _count(
                conn, tables, "items",
                f"WHERE status IN ({open_placeholders}) AND updated_at<?",
                (*OPEN_STATUSES, stale_cutoff)),
            "blocked": by_status.get("blocked", 0),
            "decision_queue": len(queue),
            "decision_queue_avg_age_days": (
                round(sum(measured_ages) / len(measured_ages), 1)
                if measured_ages else None),
            "decision_queue_age_unmeasured": sum(
                1 for q in queue if q["age_basis"] != "source_ts"),
            "conflicts_open": _count(conn, tables, "conflicts",
                                     "WHERE resolved=0"),
            "needs_confirmation": _count(
                conn, tables, "items",
                f"WHERE needs_confirmation=1 AND status IN "
                f"({open_placeholders})", OPEN_STATUSES),
            "research_entries": _count(conn, tables, "research"),
            "corrections_logged": _count(conn, tables, "corrections"),
            "audit_entries": _count(conn, tables, "audit"),
            "note": "read-only snapshot; decision_queue is capped at "
                    f"limit={limit}, counts are exact",
        }

        trace_where, trace_args = "", ()
        if trace_type:
            trace_where, trace_args = "WHERE event_type=?", (trace_type,)
        snapshot["traces"] = {
            "total": _count(conn, tables, "events"),
            "by_type": _group_counts(conn, tables, "events", "event_type"),
            "recent": _rows(
                conn,
                "SELECT id,ts,event_type,item_id,detail FROM events "
                f"{trace_where} ORDER BY id DESC LIMIT ?",
                (*trace_args, _clamp_limit(trace_limit))),
        } if "events" in tables else snapshot["traces"]
        return snapshot
    finally:
        conn.close()


def _queue(conn, tables, now, limit) -> list[dict]:
    """Decision queue, same membership rule as Register.decision_queue:
    open questions, needs-confirmation, and blocked items. Age keeps
    its basis label; created_at age is flagged unmeasured, not hidden."""
    if "items" not in tables:
        return []
    placeholders = ",".join("?" * len(OPEN_STATUSES))
    rows = _rows(
        conn,
        "SELECT id,kind,title,owner,due,status,blocker,source_ref,"
        "source_ts,needs_confirmation,created_at,updated_at FROM items "
        f"WHERE status IN ({placeholders}) AND (kind='question' "
        "OR needs_confirmation=1 OR status='blocked')",
        OPEN_STATUSES)
    for row in rows:
        source = parse_dt(row.get("source_ts"))
        basis = source or parse_dt(row["created_at"])
        row["age_days"] = (now - basis).days if basis else None
        row["age_basis"] = "source_ts" if source else "created_at_unmeasured"
    rows.sort(key=lambda r: -(r["age_days"] or 0))
    return rows[:limit]


# ---------------------------------------------------------------------- HTML

def _esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _table(headers, rows) -> str:
    head = "".join(f"<th>{_esc(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{_esc(c)}</td>" for c in row) + "</tr>"
        for row in rows) or (
        f"<tr><td colspan='{len(headers)}'>(none)</td></tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_html(snapshot: dict) -> str:
    health = snapshot["health"] or {}
    metrics = snapshot["metrics"]
    cards = "".join(
        f"<div class='card'><div class='n'>{_esc(metrics.get(k, 0))}</div>"
        f"<div class='l'>{_esc(label)}</div></div>"
        for k, label in (("items_total", "items"),
                         ("decision_queue", "in decision queue"),
                         ("needs_confirmation", "needs confirmation"),
                         ("stale_7d", "stale 7d"),
                         ("blocked", "blocked"),
                         ("conflicts_open", "open conflicts")))
    queue_rows = [(f"#{q['id']}", q["kind"], q["title"], q["owner"] or "?",
                   q["due"] or "?", q["status"],
                   f"{q['age_days']}d ({q['age_basis']})")
                  for q in snapshot["queue"]]
    trace_rows = [(t["ts"], t["event_type"],
                   f"#{t['item_id']}" if t["item_id"] else "-",
                   (t["detail"] or "")[:160])
                  for t in snapshot["traces"]["recent"]]
    recent_rows = [(f"#{i['id']}", i["kind"], i["title"], i["status"],
                    i["owner"] or "?", i["due"] or "?", i["updated_at"])
                   for i in snapshot["register"]["recent"]]
    checks = "".join(
        f"<li>{'PASS' if c['ok'] else 'FAIL'} {_esc(c['name'])}: "
        f"{_esc(c['detail'])}</li>" for c in health.get("checks", []))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="30">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>chief dashboard (read-only)</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem;color:#111;background:#fff}}
.cards{{display:flex;gap:1rem;flex-wrap:wrap}}
.card{{border:1px solid #ccc;border-radius:8px;padding:1rem;min-width:8rem}}
.n{{font-size:2rem;font-weight:700}} .l{{color:#555}}
table{{border-collapse:collapse;width:100%;margin:.5rem 0 2rem}}
th,td{{border-bottom:1px solid #ddd;text-align:left;padding:.35rem .5rem;
vertical-align:top}} .badge{{font-weight:700}}
</style></head><body>
<h1>chief dashboard <span class="badge">read-only</span></h1>
<p>version {_esc(snapshot['version'])} · generated
{_esc(snapshot['generated_at'])} · register {_esc(snapshot['db_path'])} ·
health <span class="badge">{_esc(health.get('status', 'unknown'))}</span></p>
<ul>{checks}</ul>
<div class="cards">{cards}</div>
<h2>Decision queue</h2>
{_table(['id', 'kind', 'title', 'owner', 'due', 'status', 'age'], queue_rows)}
<h2>Traces (event ledger, newest first)</h2>
{_table(['ts', 'type', 'item', 'detail'], trace_rows)}
<h2>Register (recently updated)</h2>
{_table(['id', 'kind', 'title', 'status', 'owner', 'due', 'updated'], recent_rows)}
<p>JSON: <a href="/api/snapshot">/api/snapshot</a> ·
<a href="/api/metrics">/api/metrics</a> · <a href="/api/queue">/api/queue</a> ·
<a href="/api/traces">/api/traces</a> · <a href="/healthz">/healthz</a> ·
<a href="/metrics">/metrics</a> (Prometheus)</p>
</body></html>"""


# --------------------------------------------------------------------- server

def make_handler(db_path, registry=None, logger=None, auth_token=None):
    gate = None
    if auth_token:
        import sys as _sys
        from pathlib import Path as _P
        _sys.path.insert(0, str(_P(__file__).resolve().parents[2]))
        from modules.vessel_hardening import AuthGate
        gate = AuthGate(auth_token)
    registry = registry or observability.MetricsRegistry()
    logger = logger or observability.get_logger("chief.dashboard")

    class Handler(BaseHTTPRequestHandler):
        server_version = "chief-dashboard"

        def log_message(self, *args):  # structured log instead
            pass

        def _send(self, code, body: bytes, content_type: str):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; "
                "base-uri 'none'; form-action 'none'")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, code, payload):
            self._send(code, json.dumps(payload, ensure_ascii=False,
                                        indent=2).encode(),
                       "application/json; charset=utf-8")

        def _route(self):
            parsed = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            limit = _clamp_limit(query.get("limit"))
            path = parsed.path.rstrip("/") or "/"
            snapshot = collect_snapshot(
                db_path, limit=limit, trace_limit=limit,
                trace_type=query.get("type"))
            if path == "/":
                self._send(200, render_html(snapshot).encode(),
                           "text/html; charset=utf-8")
            elif path in ("/healthz", "/health"):
                health = snapshot["health"]
                self._json(200 if health["ok"] else 503, health)
            elif path == "/api/snapshot":
                self._json(200, snapshot)
            elif path == "/api/register":
                self._json(200, snapshot["register"])
            elif path == "/api/metrics":
                self._json(200, snapshot["metrics"])
            elif path == "/api/queue":
                self._json(200, {"queue": snapshot["queue"],
                                 "count": len(snapshot["queue"])})
            elif path == "/api/traces":
                self._json(200, snapshot["traces"])
            elif path == "/api/doctor":
                # Expansion checks only: core.doctor opens the register
                # read-write (and probes writability), which a
                # read-only dashboard must never do. Run
                # `chief doctor --full` on the host for the full set.
                checks = [{"name": n, "ok": bool(p), "detail": d}
                          for n, p, d in
                          observability.doctor_expansion(db_path)]
                self._json(200, observability.health_payload(
                    checks, version=snapshot["version"]))
            elif path == "/metrics":
                text = observability.snapshot_metrics(
                    snapshot, registry).to_prometheus()
                self._send(200, text.encode(),
                           "text/plain; version=0.0.4; charset=utf-8")
            else:
                self._json(404, {"error": "not found", "path": path})

        def do_GET(self):
            registry.inc("dashboard_requests_total", method=self.command)
            if gate is not None and not gate.check_bearer(
                    self.headers.get("Authorization"),
                    source=self.client_address[0]):
                self._json(401, {"error": "unauthorized"})
                return
            try:
                self._route()
            except Exception as exc:  # never leak a stack to the client
                observability.log_event(logger, "dashboard_error",
                                        level=40, error=str(exc),
                                        path=self.path)
                self._json(500, {"error": "internal error"})
            else:
                observability.log_event(logger, "dashboard_request",
                                        method=self.command, path=self.path)

        do_HEAD = do_GET

        def _method_not_allowed(self):
            registry.inc("dashboard_requests_total", method=self.command)
            self._json(405, {"error": "read-only dashboard: GET/HEAD only"})

        do_POST = do_PUT = do_PATCH = do_DELETE = _method_not_allowed

    return Handler


def make_server(db_path, host=DEFAULT_HOST, port=DEFAULT_PORT,
                allow_remote=False, registry=None, logger=None,
                auth_token=None, allow_unauthenticated_remote=False):
    """Build (but do not start) the server. Non-loopback requires the
    explicit allow_remote opt-in plus an auth_token, unless the
    operator explicitly opts into unauthenticated remote; there is
    no silent exposure path."""
    if not observability.is_loopback(host) and not allow_remote:
        raise ValueError(
            f"refusing non-loopback bind {host!r}: pass allow_remote=True "
            "with auth_token, behind TLS you operate.")
    if (not observability.is_loopback(host) and not auth_token
            and not allow_unauthenticated_remote):
        raise ValueError(
            "refusing unauthenticated non-loopback bind: pass auth_token "
            "or allow_unauthenticated_remote=True explicitly.")
    return ThreadingHTTPServer(
        (host, port), make_handler(db_path, registry=registry,
                                   logger=logger, auth_token=auth_token))


def serve_dashboard(db_path, host=DEFAULT_HOST, port=DEFAULT_PORT,
                    allow_remote=False, auth_token=None) -> int:
    logger = observability.get_logger("chief.dashboard")
    try:
        server = make_server(db_path, host=host, port=port,
                             allow_remote=allow_remote, logger=logger, auth_token=auth_token)
    except ValueError as exc:
        raise SystemExit(str(exc))
    observability.log_event(logger, "dashboard_start", host=host,
                            port=server.server_address[1],
                            db_path=str(db_path), read_only=True)
    print(f"chief dashboard (read-only) on "
          f"http://{host}:{server.server_address[1]} "
          f"(register {db_path}; Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
