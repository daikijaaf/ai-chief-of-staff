"""Connector / scheduler / backup tests (docs/20). Stdlib only, no
network: feed fetch uses an injected transport, everything else is
local files in a temp directory."""
import json
import os
import socket
import sys
import tempfile
import threading
import unittest
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from chief import backup, cli, core  # noqa: E402
from chief.adapters.calendar_ics import import_ics, records_from_ics  # noqa: E402
from chief.adapters.feeds import import_feed, records_from_feed  # noqa: E402
from chief.adapters.filedrop import scan_once  # noqa: E402
from chief.adapters.mailbox_import import (  # noqa: E402
    import_mbox, records_from_mbox)
from chief.core import Register  # noqa: E402
from chief.scheduler import (  # noqa: E402
    FileLock, LockHeld, notify_systemd, run_scheduler, watchdog_status)

RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>Example</title>
<item><title>Supplier prices rising</title>
<description>&lt;p&gt;Watch &lt;b&gt;Q3&lt;/b&gt; renewals&lt;/p&gt;</description>
<link>https://example.com/a</link><guid>urn:1</guid>
<pubDate>Mon, 05 Jan 2026 10:00:00 +0900</pubDate></item>
<item><title>Second entry</title><link>https://example.com/b</link>
<guid>urn:2</guid><pubDate>Mon, 05 Jan 2026 11:00:00 GMT</pubDate></item>
</channel></rss>"""

ATOM = """<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Example</title>
<entry><title>Atom entry</title><id>urn:atom:1</id>
<link rel="self" href="https://example.com/self"/>
<link rel="alternate" href="https://example.com/atom"/>
<author><name>Owner A</name></author>
<published>2026-01-06T09:30:00+09:00</published>
<summary>Summary text</summary></entry></feed>"""

MBOX = """From sender@example.com Mon Jan  5 10:00:00 2026
From: Sender <sender@example.com>
Subject: =?utf-8?q?Pilot_=E2=80=94_action?=
Date: Mon, 05 Jan 2026 10:00:00 +0900
Message-ID: <m1@example.com>
Content-Type: text/plain; charset=utf-8

Action: @OwnerA by 2026-02-01: send the pilot plan

From other@example.com Tue Jan  6 10:00:00 2026
From: Other <other@example.com>
Subject: HTML only
Date: Tue, 06 Jan 2026 10:00:00 +0000
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary="BB"

--BB
Content-Type: text/html; charset=utf-8

<html><body><p>Risk: HTML body risk</p><script>ignore()</script></body></html>
--BB
Content-Type: application/pdf; name="plan.pdf"
Content-Disposition: attachment; filename="plan.pdf"

JVBERi0=
--BB--
"""

ICS = "\r\n".join([
    "BEGIN:VCALENDAR", "VERSION:2.0",
    "BEGIN:VEVENT", "UID:evt-1", "SUMMARY:Pilot review\\, Q1",
    "DTSTART;TZID=Asia/Tokyo:20260201T100000",
    "DTEND;TZID=Asia/Tokyo:20260201T110000",
    "LOCATION:Room 3", "ORGANIZER:mailto:owner@example.com",
    "DESCRIPTION:Decision: renew the pilot for two",
    "  regions",  # folded continuation line (marker + space)
    "RRULE:FREQ=WEEKLY", "END:VEVENT",
    "BEGIN:VEVENT", "UID:evt-2", "SUMMARY:Cancelled thing",
    "DTSTART:20260202T100000Z", "STATUS:CANCELLED", "END:VEVENT",
    "BEGIN:VEVENT", "UID:evt-3", "SUMMARY:All day deadline",
    "DTSTART;VALUE=DATE:20260203", "END:VEVENT",
    "END:VCALENDAR", ""])


class FeedTest(unittest.TestCase):
    def test_rss_and_atom_records(self):
        rss = records_from_feed(RSS, source="feed:test")
        self.assertEqual(len(rss), 2)
        self.assertTrue(rss[0].text.startswith("Watch: Supplier"))
        self.assertIn("Watch Q3 renewals", rss[0].text)
        self.assertEqual(rss[0].timestamp, "2026-01-05T01:00:00")
        atom = records_from_feed(ATOM, source="feed:test")
        self.assertEqual(atom[0].author, "Owner A")
        self.assertIn("https://example.com/atom", atom[0].text)
        self.assertEqual(atom[0].timestamp, "2026-01-06T00:30:00")

    def test_doctype_rejected_and_import_exactly_once(self):
        with self.assertRaises(ValueError):
            records_from_feed(
                '<!DOCTYPE rss [<!ENTITY x "y">]>' + RSS)
        with tempfile.TemporaryDirectory() as tmp:
            reg = Register(str(Path(tmp) / "t.db"))
            stats = import_feed(reg, "https://example.com/feed",
                                transport=lambda url: RSS.encode())
            self.assertEqual(stats["added"], 2)
            self.assertEqual(stats["needs_confirmation"], 2)  # external
            again = import_feed(reg, "https://example.com/feed",
                                transport=lambda url: RSS.encode())
            self.assertEqual(again["skipped"], 2)
            reg.close()


class MailboxTest(unittest.TestCase):
    def test_mbox_records_and_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mail.mbox"
            path.write_text(MBOX, encoding="utf-8")
            records = records_from_mbox(path)
            self.assertEqual(len(records), 2)
            self.assertIn("Pilot", records[0].text)
            self.assertEqual(records[0].timestamp, "2026-01-05T01:00:00")
            self.assertIn("Risk: HTML body risk", records[1].text)
            self.assertIn("plan.pdf", records[1].text)
            self.assertNotIn("ignore()", records[1].text)
            reg = Register(str(Path(tmp) / "t.db"))
            stats = import_mbox(reg, path)
            self.assertEqual(stats["records"], 2)
            self.assertEqual(import_mbox(reg, path)["skipped"], 2)
            reg.close()


class CalendarTest(unittest.TestCase):
    def test_ics_records(self):
        records = records_from_ics(ICS, source="ics:test")
        self.assertEqual(len(records), 2)  # cancelled skipped
        self.assertIn("Watch: Pilot review, Q1", records[0].text)
        self.assertEqual(records[0].timestamp, "2026-02-01T01:00:00")
        self.assertIn("two regions", records[0].text)
        self.assertIn("Recurrence (not expanded): FREQ=WEEKLY",
                      records[0].text)
        self.assertEqual(records[1].timestamp, "2026-02-03")

    def test_import_ics(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cal.ics"
            path.write_text(ICS, encoding="utf-8")
            reg = Register(str(Path(tmp) / "t.db"))
            self.assertEqual(import_ics(reg, path)["added"], 3)  # watch + decision line + all-day
            self.assertEqual(import_ics(reg, path)["skipped"], 2)
            reg.close()


class FileDropTest(unittest.TestCase):
    def test_scan_moves_quarantines_and_defers(self):
        with tempfile.TemporaryDirectory() as tmp:
            drop = Path(tmp) / "inbox"
            drop.mkdir()
            (drop / "note.md").write_text("Decision: drop works\n")
            (drop / "feed.xml").write_text(RSS)
            (drop / "bad.json").write_text("{not json")
            (drop / "skip.bin").write_bytes(b"\x00\x01")
            (drop / "partial.md.part").write_text("Decision: not yet\n")
            reg = Register(str(Path(tmp) / "t.db"))
            stats = scan_once(reg, drop, trust_tier="owner")
            self.assertEqual(stats["imported_files"], 2)
            self.assertEqual(stats["failed"], 1)
            self.assertEqual(stats["skipped_unsupported"], 1)
            self.assertTrue((drop / "processed" / "note.md").exists())
            self.assertTrue((drop / "failed" / "bad.json").exists())
            self.assertTrue(
                (drop / "failed" / "bad.json.error.txt").exists())
            self.assertTrue((drop / "partial.md.part").exists())
            # Settle window defers a just-written file.
            (drop / "fresh.md").write_text("Decision: fresh\n")
            deferred = scan_once(reg, drop, settle_seconds=3600)
            self.assertEqual(deferred["deferred"], 1)
            self.assertTrue((drop / "fresh.md").exists())
            reg.close()

    def test_processed_name_collision_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            drop = Path(tmp) / "inbox"
            (drop / "processed").mkdir(parents=True)
            (drop / "processed" / "note.md").write_text("old\n")
            (drop / "note.md").write_text("Decision: new\n")
            reg = Register(str(Path(tmp) / "t.db"))
            scan_once(reg, drop, trust_tier="owner")
            kept = sorted(p.name for p in (drop / "processed").iterdir())
            self.assertEqual(len(kept), 2)
            self.assertIn("note.md", kept)
            reg.close()


class SchedulerTest(unittest.TestCase):
    def test_lock_held_and_stale_takeover(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path = Path(tmp) / "s.lock"
            with FileLock(lock_path):
                with self.assertRaises(LockHeld):
                    FileLock(lock_path).acquire()
            self.assertFalse(lock_path.exists())
            # Dead pid on this host: takeover succeeds.
            lock_path.write_text(json.dumps({
                "pid": 4194304 + 12345, "host": socket.gethostname(),
                "token": "old", "started_at": "2026-01-01T00:00:00"}))
            with FileLock(lock_path):
                pass
            self.assertFalse(lock_path.exists())

    def test_loop_backoff_heartbeat_and_watchdog(self):
        with tempfile.TemporaryDirectory() as tmp:
            heartbeat = Path(tmp) / "hb.json"
            calls, sleeps = [], []

            def tick(now):
                calls.append(now)
                if len(calls) < 3:
                    raise RuntimeError("register busy")
                return "done"

            summary = run_scheduler(
                tick, interval_seconds=10,
                lock_path=Path(tmp) / "s.lock",
                heartbeat_path=heartbeat, max_ticks=3,
                sleep=sleeps.append, install_signals=False,
                log=lambda *a: None)
            self.assertEqual(summary["ticks"], 3)
            self.assertEqual(summary["failures"], 2)
            self.assertEqual(sleeps, [20, 40])  # exponential backoff
            payload = json.loads(heartbeat.read_text())
            self.assertEqual(payload["last_status"], "ok")
            self.assertEqual(payload["consecutive_failures"], 0)
            beat = datetime.strptime(payload["last_tick_at"],
                                     "%Y-%m-%dT%H:%M:%S")
            self.assertTrue(watchdog_status(
                heartbeat, 300, now=beat + timedelta(seconds=60)
            )["healthy"])
            self.assertFalse(watchdog_status(
                heartbeat, 300, now=beat + timedelta(hours=2)
            )["healthy"])
            self.assertFalse(watchdog_status(
                Path(tmp) / "missing.json")["healthy"])

    def test_notify_systemd_datagram(self):
        with tempfile.TemporaryDirectory() as tmp:
            sock_path = str(Path(tmp) / "notify.sock")
            server = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            server.bind(sock_path)
            server.settimeout(5)
            received = []
            thread = threading.Thread(
                target=lambda: received.append(server.recv(64)),
                daemon=True)
            thread.start()
            old = os.environ.get("NOTIFY_SOCKET")
            os.environ["NOTIFY_SOCKET"] = sock_path
            try:
                self.assertTrue(notify_systemd("WATCHDOG=1"))
            finally:
                if old is None:
                    os.environ.pop("NOTIFY_SOCKET", None)
                else:
                    os.environ["NOTIFY_SOCKET"] = old
            thread.join(5)
            server.close()
            self.assertEqual(received, [b"WATCHDOG=1"])


class BackupTest(unittest.TestCase):
    def _register_with_item(self, path):
        reg = Register(str(path))
        reg.add_item("action", "Ship pilot", owner="OwnerA",
                     due="2026-02-01")
        reg.close()

    def test_backup_verify_restore_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "chief.db"
            self._register_with_item(db)
            extra = Path(tmp) / "schedule.json"
            extra.write_text('{"jobs": []}')
            manifest = backup.create_backup(
                db, Path(tmp) / "backups", include=[extra])
            archive = Path(manifest["archive"])
            self.assertTrue(archive.exists())
            self.assertTrue(Path(str(archive) + ".sha256").exists())
            self.assertEqual(manifest["tables"]["items"], 1)
            verdict = backup.verify_backup(archive)
            self.assertTrue(verdict["ok"], verdict["errors"])
            self.assertTrue(verdict["sidecar_ok"])

            restored = Path(tmp) / "restored.db"
            result = backup.restore_backup(
                archive, restored, extract_dir=Path(tmp) / "extract")
            self.assertEqual(result["restored_db"], str(restored))
            reg = Register(str(restored))
            self.assertEqual(len(reg.list_items()), 1)
            reg.close()
            self.assertTrue(
                (Path(tmp) / "extract" / "0-schedule.json").exists())

            # Overwrite protection, then forced restore keeps a copy.
            with self.assertRaises(FileExistsError):
                backup.restore_backup(archive, restored)
            forced = backup.restore_backup(archive, restored, force=True)
            self.assertTrue(Path(forced["pre_restore_copy"]).exists())

    def test_tampered_archive_fails_verify_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "chief.db"
            self._register_with_item(db)
            manifest = backup.create_backup(db, Path(tmp) / "b.zip")
            archive = Path(manifest["archive"])
            tampered = Path(tmp) / "tampered.zip"
            with zipfile.ZipFile(archive) as src, \
                    zipfile.ZipFile(tampered, "w") as dst:
                for name in src.namelist():
                    data = src.read(name)
                    if name == "chief.db":
                        data = data[:100] + bytes([data[100] ^ 0xFF]) + data[101:]
                    dst.writestr(name, data)
            verdict = backup.verify_backup(tampered)
            self.assertFalse(verdict["ok"])
            self.assertTrue(any("sha256" in e for e in verdict["errors"]))
            with self.assertRaises(ValueError):
                backup.restore_backup(tampered, Path(tmp) / "x.db")

    def test_cli_backup_verify_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "chief.db"
            self._register_with_item(db)
            archive = Path(tmp) / "cli.zip"
            self.assertEqual(cli.main(
                ["--db", str(db), "backup", "--out", str(archive)]), 0)
            self.assertEqual(cli.main(["backup-verify", str(archive)]), 0)
            target = Path(tmp) / "target.db"
            self.assertEqual(cli.main(
                ["--db", str(target), "restore", str(archive)]), 0)
            self.assertTrue(target.exists())
            # Second restore without --force is refused, not silent.
            with self.assertRaises(SystemExit):
                cli.main(["--db", str(target), "restore", str(archive)])


class CliConnectorTest(unittest.TestCase):
    def test_cli_mbox_ics_filedrop_scheduler(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "t.db")
            mbox = Path(tmp) / "mail.mbox"
            mbox.write_text(MBOX, encoding="utf-8")
            self.assertEqual(cli.main(
                ["--db", db, "import-mbox", str(mbox)]), 0)
            ics = Path(tmp) / "cal.ics"
            ics.write_text(ICS, encoding="utf-8")
            self.assertEqual(cli.main(
                ["--db", db, "import-ics", str(ics)]), 0)
            drop = Path(tmp) / "inbox"
            drop.mkdir()
            (drop / "note.md").write_text("Decision: via cli\n")
            self.assertEqual(cli.main(
                ["--db", db, "filedrop", "--dir", str(drop),
                 "--tier", "owner"]), 0)
            schedule = Path(tmp) / "schedule.json"
            schedule.write_text(json.dumps({"jobs": [
                {"name": "chat-check", "cadence_hours": 0.25,
                 "action": "stale-report"}]}))
            self.assertEqual(cli.main(
                ["--db", db, "scheduler", "--schedule", str(schedule),
                 "--interval", "1", "--max-ticks", "1",
                 "--lockfile", str(Path(tmp) / "s.lock"),
                 "--heartbeat", str(Path(tmp) / "hb.json"),
                 "--inbox", str(drop)]), 0)
            self.assertEqual(cli.main(
                ["scheduler-status", "--heartbeat",
                 str(Path(tmp) / "hb.json")]), 0)


if __name__ == "__main__":
    unittest.main()
