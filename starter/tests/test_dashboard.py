"""Vessel phase: dashboard / observability / packaging.

The load-bearing claims under test: the dashboard cannot mutate the
register (mode=ro, GET/HEAD only, missing db is never created),
non-loopback bind is refused without explicit opt-in, health degrades
honestly, and metrics export is parseable Prometheus/JSON.
"""
import hashlib
import io
import json
import logging
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from chief import dashboard, observability
from chief.cli import main as cli_main
from chief.core import Register, parse_dt

NOW = parse_dt("2026-02-01")


def _seed(db_path):
    reg = Register(db_path)
    reg.add_item("action", "Ship <script>alert(1)</script> report",
                 owner="Ada", due="2026-02-05", now=NOW)
    reg.add_item("question", "Approve the pilot budget?", now=NOW)
    reg.add_item("action", "Blocked on vendor", owner="Bo",
                 due="2026-02-06", status="blocked", blocker="vendor",
                 now=NOW)
    reg.close()


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = str(Path(self.dir) / "chief.db")
        _seed(self.db)

    def test_snapshot_sections(self):
        snap = dashboard.collect_snapshot(self.db, now=NOW)
        self.assertTrue(snap["read_only"])
        self.assertTrue(snap["health"]["ok"], snap["health"])
        self.assertEqual(snap["register"]["items_total"], 3)
        self.assertEqual(snap["metrics"]["decision_queue"], 2)
        self.assertEqual(snap["metrics"]["blocked"], 1)
        queue_titles = {q["title"] for q in snap["queue"]}
        self.assertIn("Approve the pilot budget?", queue_titles)
        self.assertTrue(all(q["age_basis"] for q in snap["queue"]))
        self.assertGreater(snap["traces"]["total"], 0)
        self.assertIn("add", snap["traces"]["by_type"])

    def test_snapshot_does_not_mutate_register(self):
        before = _digest(self.db)
        dashboard.collect_snapshot(self.db, now=NOW)
        dashboard.render_html(dashboard.collect_snapshot(self.db, now=NOW))
        self.assertEqual(before, _digest(self.db))

    def test_missing_register_is_down_and_not_created(self):
        missing = str(Path(self.dir) / "nope.db")
        snap = dashboard.collect_snapshot(missing, now=NOW)
        self.assertFalse(snap["health"]["ok"])
        self.assertEqual(snap["health"]["status"], "down")
        self.assertFalse(Path(missing).exists())

    def test_html_escapes_titles(self):
        page = dashboard.render_html(
            dashboard.collect_snapshot(self.db, now=NOW))
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("read-only", page)

    def test_trace_type_filter_and_limit_clamp(self):
        snap = dashboard.collect_snapshot(self.db, now=NOW, limit=99999,
                                          trace_type="add")
        self.assertTrue(all(t["event_type"] == "add"
                            for t in snap["traces"]["recent"]))
        self.assertLessEqual(len(snap["register"]["recent"]),
                             dashboard.MAX_LIMIT)


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = str(Path(self.dir) / "chief.db")
        _seed(self.db)
        self.server = dashboard.make_server(self.db, port=0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def _get(self, path):
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}{path}", timeout=5) as resp:
            return resp.status, resp.headers, resp.read().decode()

    def test_endpoints(self):
        status, headers, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        for path in ("/api/snapshot", "/api/register", "/api/metrics",
                     "/api/queue", "/api/traces", "/api/doctor",
                     "/healthz", "/health"):
            status, _, body = self._get(path)
            self.assertEqual(status, 200, path)
            json.loads(body)  # must be valid JSON
        _, _, body = self._get("/api/queue")
        self.assertEqual(json.loads(body)["count"], 2)
        _, _, body = self._get("/metrics")
        self.assertIn("chief_items_total 3", body)
        self.assertIn("chief_health_ok 1", body)

    def test_write_methods_refused_and_register_unchanged(self):
        before = _digest(self.db)
        for method in ("POST", "PUT", "DELETE"):
            req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/queue",
                data=b"{}", method=method)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 405)
        self.assertEqual(before, _digest(self.db))

    def test_unknown_path_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/nope")
        self.assertEqual(ctx.exception.code, 404)


class BindSafetyTests(unittest.TestCase):
    def test_non_loopback_refused_without_opt_in(self):
        with self.assertRaises(ValueError):
            dashboard.make_server("chief.db", host="0.0.0.0", port=0)

    def test_non_loopback_allowed_only_explicitly(self):
        with self.assertRaises(ValueError):  # remote now needs auth too
            dashboard.make_server("chief.db", host="0.0.0.0", port=0,
                                  allow_remote=True)
        server = dashboard.make_server(
            "chief.db", host="0.0.0.0", port=0, allow_remote=True,
            auth_token="test-token-0123456789")
        server.server_close()


class ObservabilityTests(unittest.TestCase):
    def test_structured_json_logging(self):
        stream = io.StringIO()
        logger = observability.get_logger("chief.test-vessel",
                                          stream=stream)
        observability.log_event(logger, "dashboard_request", method="GET",
                                path="/healthz")
        line = json.loads(stream.getvalue().strip().splitlines()[-1])
        self.assertEqual(line["msg"], "dashboard_request")
        self.assertEqual(line["path"], "/healthz")
        self.assertIn("ts", line)
        # Idempotent: a second get_logger must not stack handlers.
        again = observability.get_logger("chief.test-vessel", stream=stream)
        self.assertEqual(len(again.handlers), 1)

    def test_metrics_registry_prometheus_and_json(self):
        reg = observability.MetricsRegistry()
        reg.inc("requests_total", method="GET")
        reg.inc("requests_total", method="GET")
        reg.set_gauge("queue_depth", 2)
        text = reg.to_prometheus()
        self.assertIn("# TYPE chief_requests_total counter", text)
        self.assertIn('chief_requests_total{method="GET"} 2', text)
        self.assertIn("chief_queue_depth 2", text)
        data = reg.to_dict()
        self.assertEqual(data["counters"][0]["value"], 2)

    def test_health_payload_never_rounds_up(self):
        payload = observability.health_payload(
            [{"name": "a", "ok": True, "detail": ""},
             {"name": "b", "ok": False, "detail": ""}])
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["status"], "degraded")
        self.assertEqual(payload["failed"], ["b"])

    def test_doctor_expansion_read_only_and_secret_free(self):
        import os
        tmp = tempfile.mkdtemp()
        db = str(Path(tmp) / "chief.db")
        _seed(db)
        before = _digest(db)
        os.environ["CHIEF_WEBHOOK_TOKEN"] = "super-secret-value"
        try:
            checks = observability.doctor_expansion(db)
        finally:
            del os.environ["CHIEF_WEBHOOK_TOKEN"]
        names = {n: (p, d) for n, p, d in checks}
        self.assertTrue(names["register opens read-only"][0])
        self.assertTrue(names["core tables present"][0])
        self.assertTrue(names["dashboard bind is loopback"][0])
        self.assertNotIn("super-secret-value",
                         json.dumps(checks))
        self.assertEqual(before, _digest(db))
        remote = dict((n, p) for n, p, _ in
                      observability.doctor_expansion(db, host="0.0.0.0"))
        self.assertFalse(remote["dashboard bind is loopback"])


class CliTests(unittest.TestCase):
    def test_metrics_export_prometheus_and_json(self):
        import contextlib
        tmp = tempfile.mkdtemp()
        db = str(Path(tmp) / "chief.db")
        _seed(db)
        before = _digest(db)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_main(["--db", db, "metrics-export"])
        self.assertEqual(rc, 0)
        self.assertIn("chief_items_total 3", out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_main(["--db", db, "metrics-export",
                           "--format", "json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out.getvalue())
                         ["snapshot_metrics"]["items_total"], 3)
        self.assertEqual(before, _digest(db))

    def test_metrics_export_missing_db_fails_without_creating(self):
        import contextlib
        tmp = tempfile.mkdtemp()
        db = str(Path(tmp) / "missing.db")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_main(["--db", db, "metrics-export"])
        self.assertEqual(rc, 1)
        self.assertIn("chief_health_ok 0", out.getvalue())
        self.assertFalse(Path(db).exists())

    def test_doctor_full(self):
        import contextlib
        tmp = tempfile.mkdtemp()
        db = str(Path(tmp) / "chief.db")
        _seed(db)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli_main(["--db", db, "doctor", "--full"])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn("register opens read-only", out.getvalue())


if __name__ == "__main__":
    unittest.main()
