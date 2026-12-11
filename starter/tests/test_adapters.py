"""Adapter tests: webhook, watcher, Graph interface, LLM extractor.
Mock transports only; no network leaves the process (webhook test
binds localhost on an ephemeral port)."""
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chief import core  # noqa: E402
from chief.adapters.graph import GraphClient  # noqa: E402
from chief.adapters.llm import LLMExtractor  # noqa: E402
from chief.adapters.watch import watch, watch_once  # noqa: E402
from chief.adapters.webhook import make_handler, records_from_payload  # noqa: E402
from chief.core import Register  # noqa: E402


class WebhookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reg = Register(str(Path(self.tmp.name) / "t.db"))
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), make_handler(self.reg, token="test-token"))
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.reg.close()
        self.tmp.cleanup()

    def _post(self, payload, token="test-token", tier=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/ingest",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json",
                     "X-Chief-Token": token,
                     **({"X-Chief-Tier": tier} if tier else {})})
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())

    def test_ingest_exactly_once_and_auth(self):
        payload = [{"timestamp": "2026-01-05T10:00:00", "author": "A",
                    "text": "Decision: pilot in two regions"}]
        status, stats = self._post(payload)
        self.assertEqual(status, 200)
        self.assertEqual(stats["added"], 1)
        _, again = self._post(payload)
        self.assertEqual(again["skipped"], 1)
        self.assertEqual(again["added"], 0)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._post(payload, token="wrong")
        self.assertEqual(ctx.exception.code, 401)

    def test_trust_tier_enforced(self):
        payload = [{"timestamp": "2026-01-05T10:00:00", "author": "A",
                    "text": "Action: @A by 2026-02-01: external request"}]
        # Default tier is external: forced needs-confirmation.
        _, stats = self._post(payload)
        self.assertEqual(stats["trust_tier"], "external")
        self.assertEqual(stats["needs_confirmation"], 1)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._post(payload, tier="superuser")
        self.assertEqual(ctx.exception.code, 400)

    def test_teams_shape_and_health(self):
        records = records_from_payload({"messages": [{
            "createdDateTime": "2026-01-05T10:00:00Z",
            "from": {"displayName": "Owner A"},
            "body": {"content": "Action: @OwnerA by 2026-02-01: ship it"}}]})
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].author, "Owner A")
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}/health", timeout=5) as r:
            self.assertTrue(json.loads(r.read())["ok"])


class WatchTest(unittest.TestCase):
    def test_watch_once_and_backoff_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp) / "inbox"
            inbox.mkdir()
            (inbox / "note.md").write_text(
                "Decision: weekly board report on Mondays\n")
            reg = Register(str(Path(tmp) / "t.db"))
            stats = watch_once(reg, inbox)
            self.assertEqual(stats["added"], 1)
            self.assertEqual(watch_once(reg, inbox)["added"], 0)
            sleeps = []
            passes = watch(reg, inbox, interval_seconds=1, passes=3,
                           sleep=sleeps.append)
            self.assertEqual(passes, 3)
            reg.close()


class GraphTest(unittest.TestCase):
    def test_channel_import_with_pagination(self):
        pages = {
            "https://graph.microsoft.com/v1.0/teams/T/channels/C/messages?$top=50": {
                "value": [{
                    "createdDateTime": "2026-01-05T10:00:00Z",
                    "from": {"user": {"displayName": "Owner A"}},
                    "body": {"content": "Decision: expand pilot"}}],
                "@odata.nextLink": "https://graph.microsoft.com/v1.0/next"},
            "https://graph.microsoft.com/v1.0/next": {
                "value": [{
                    "createdDateTime": "2026-01-06T10:00:00Z",
                    "from": {"user": {"displayName": "Owner B"}},
                    "body": {"content": "Risk: supplier delay"}}]},
        }
        client = GraphClient(token="mock",
                             transport=lambda url, token: pages[url])
        with tempfile.TemporaryDirectory() as tmp:
            reg = Register(str(Path(tmp) / "t.db"))
            stats = client.import_channel(reg, "T", "C")
            self.assertEqual(stats["added"], 2)
            self.assertEqual(client.import_channel(reg, "T", "C")["skipped"], 2)
            reg.close()


class LLMExtractorTest(unittest.TestCase):
    def test_valid_output_and_fallback(self):
        def good(url, key, payload):
            return {"choices": [{"message": {"content": json.dumps([
                {"kind": "action", "title": "Ship pilot",
                 "owner": "OwnerA", "due": "2026-02-01",
                 "explicitly_stated": True},
                {"kind": "risk", "title": "Supplier delay",
                 "owner": None, "due": None,
                 "explicitly_stated": False}])}}]}

        extractor = LLMExtractor(base_url="http://mock/v1", api_key="k",
                                 model="m", transport=good)
        items = extractor.extract("anything")
        self.assertEqual(len(items), 2)
        self.assertFalse(items[0].needs_confirmation)
        self.assertTrue(items[1].needs_confirmation)
        self.assertEqual(items[1].meta["confidence"], "guessing")

        def bad(url, key, payload):
            return {"choices": [{"message": {"content": "not json"}}]}

        extractor = LLMExtractor(base_url="http://mock/v1", api_key="k",
                                 model="m", transport=bad)
        items = extractor.extract("Decision: fall back to rules")
        self.assertEqual(extractor.fallbacks, 1)
        self.assertEqual(items[0].kind, "decision")


if __name__ == "__main__":
    unittest.main()
