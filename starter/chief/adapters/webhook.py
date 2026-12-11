"""Webhook ingestion server (localhost by default).

POST /ingest with header X-Chief-Token: <token> and a JSON body in
either shape the file importer accepts (generic list, or
{"messages":[...]} Teams-export shape). Records go through the same
exactly-once import path as files. GET /health and /status need no
token and expose counts only, never record content.

Run: CHIEF_WEBHOOK_TOKEN=... python3 -m chief serve --port 8791
Bind stays on 127.0.0.1 unless --host is given explicitly; put a
reverse proxy with TLS in front before exposing it beyond localhost.
"""
from __future__ import annotations

import hmac
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .. import core
from ..core import Record


def records_from_payload(data, source="webhook"):
    records = []
    if isinstance(data, dict) and "messages" in data:
        for msg in data["messages"]:
            body = msg.get("body") or {}
            records.append(Record(
                source=msg.get("source", source),
                timestamp=msg.get("createdDateTime") or msg.get("timestamp"),
                author=((msg.get("from") or {}).get("displayName")
                        or msg.get("author")),
                text=body.get("content") or msg.get("text") or ""))
    elif isinstance(data, list):
        for entry in data:
            records.append(Record(
                source=entry.get("source", source),
                timestamp=entry.get("timestamp"),
                author=entry.get("author"),
                text=entry.get("text", "")))
    elif isinstance(data, dict) and "text" in data:
        records.append(Record(data.get("source", source),
                              data.get("timestamp"), data.get("author"),
                              data.get("text", "")))
    else:
        raise ValueError("unsupported payload: expected a list, "
                         "{messages:[...]}, or {text:...}")
    return [r for r in records if r.text.strip()]


def make_handler(register, token, schedule=None):
    lock = threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep stdout clean
            pass

        def _json(self, code, payload):
            body = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._json(200, {"ok": True})
            elif self.path == "/status":
                with lock:
                    items = register.list_items()
                    conflicts = len(register.conflicts())
                self._json(200, {
                    "items": len(items),
                    "open": sum(1 for i in items if i["status"] == "open"),
                    "needs_confirmation": sum(
                        1 for i in items if i["needs_confirmation"]),
                    "conflicts": conflicts,
                })
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/ingest":
                self._json(404, {"error": "not found"})
                return
            # Constant-time comparison: a plain != leaks how much of
            # the token matched through response timing.
            if not token or not hmac.compare_digest(
                    self.headers.get("X-Chief-Token") or "", token):
                self._json(401, {"error": "bad or missing X-Chief-Token"})
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 5_000_000:
                self._json(413, {"error": "body empty or over 5 MB"})
                return
            try:
                data = json.loads(self.rfile.read(length).decode("utf-8"))
                records = records_from_payload(
                    data, source=self.headers.get("X-Chief-Source", "webhook"))
            except (ValueError, UnicodeDecodeError) as exc:
                self._json(400, {"error": str(exc)})
                return
            # Trust tiers enforced, not just defined: self-declared tier
            # header must be a known tier (default external, the most
            # restricted); external/known imports are forced to
            # needs-confirmation so nothing from outside becomes work
            # without owner review. Note the header is only as trustworthy
            # as the token holder; per-source tokens are adopter work.
            tier = self.headers.get("X-Chief-Tier", "external")
            if tier not in core.TRUST_TIERS:
                self._json(400, {"error": f"unknown X-Chief-Tier: {tier}"})
                return
            with lock:
                stats = core.import_records(
                    register, records,
                    force_confirmation=(tier != "owner"),
                    trust_tier=tier)
            stats["trust_tier"] = tier
            self._json(200, stats)

    return Handler


def serve(register, host="127.0.0.1", port=8791, token=None):
    token = token or os.environ.get("CHIEF_WEBHOOK_TOKEN", "")
    if not token:
        raise SystemExit("set CHIEF_WEBHOOK_TOKEN before serving; "
                         "the ingest endpoint is never unauthenticated")
    server = ThreadingHTTPServer((host, port), make_handler(register, token))
    print(f"chief webhook on http://{host}:{port} "
          f"(POST /ingest, GET /health, GET /status)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
