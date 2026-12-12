"""Scheduler daemon loop: the always-on alternative to OS timers.

run-due remains the one-shot path (cron / systemd timer / launchd).
This module adds the resident loop for hosts where a daemon is
simpler: tick, heartbeat, sleep, with three honesty mechanisms.

- Lockfile: one daemon per register. The lock carries pid/host/token;
  a lock whose pid is dead on this host, or older than stale_after,
  may be taken over. Release only removes a lock we still own.
- Heartbeat: a JSON file rewritten atomically every tick, so an
  external watchdog (or `chief scheduler-status`) can tell a live
  daemon from a hung one by heartbeat age alone.
- Backoff: consecutive tick failures sleep exponentially up to a cap
  instead of hammering a broken register; failures are counted in the
  heartbeat, never swallowed silently.

Under systemd (Type=notify) READY=1 and WATCHDOG=1 are sent to
NOTIFY_SOCKET when present, so WatchdogSec can restart a hung daemon.
Outside systemd that is a no-op. Stdlib only; clock and sleep are
injectable for tests.
"""
from __future__ import annotations

import json
import os
import signal
import socket
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _fmt(value):
    return value.strftime("%Y-%m-%dT%H:%M:%S")


class LockHeld(RuntimeError):
    """Another live scheduler holds the lockfile."""


def _pid_alive(pid):
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, owned by someone else
    except (OSError, ValueError, OverflowError):
        return False
    return True


class FileLock:
    def __init__(self, path, stale_after_seconds=900, now_fn=_utcnow):
        self.path = Path(path)
        self.stale_after = stale_after_seconds
        self.now_fn = now_fn
        self.token = uuid.uuid4().hex
        self.acquired = False

    def _payload(self):
        return {"pid": os.getpid(), "host": socket.gethostname(),
                "token": self.token, "started_at": _fmt(self.now_fn())}

    def _read_existing(self):
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _is_stale(self, existing):
        if existing is None:
            # Unreadable lock: stale only once it is old, so a daemon
            # mid-write is not robbed.
            try:
                age = time.time() - self.path.stat().st_mtime
            except OSError:
                return True
            return age > self.stale_after
        if existing.get("host") == socket.gethostname() \
                and not _pid_alive(existing.get("pid")):
            return True
        started = existing.get("started_at")
        try:
            age = (self.now_fn() - datetime.strptime(
                started, "%Y-%m-%dT%H:%M:%S")).total_seconds()
        except (TypeError, ValueError):
            return False
        # A live pid on this host is never stale by age alone: the
        # heartbeat, not the lock, is the liveness signal. Age only
        # breaks locks from other hosts (shared filesystem) whose
        # pid cannot be checked here.
        return (existing.get("host") != socket.gethostname()
                and age > self.stale_after)

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _attempt in range(2):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                existing = self._read_existing()
                if not self._is_stale(existing):
                    raise LockHeld(
                        f"scheduler lock held by pid "
                        f"{(existing or {}).get('pid')} on "
                        f"{(existing or {}).get('host')} ({self.path})")
                # Take over: rename the stale lock aside first so two
                # contenders cannot both delete and both create.
                aside = self.path.with_name(
                    f"{self.path.name}.stale-{self.token[:8]}")
                try:
                    self.path.rename(aside)
                except OSError:
                    continue
                aside.unlink(missing_ok=True)
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self._payload(), handle)
            self.acquired = True
            return self
        raise LockHeld(f"could not acquire scheduler lock {self.path}")

    def release(self):
        if not self.acquired:
            return
        existing = self._read_existing()
        if existing and existing.get("token") == self.token:
            self.path.unlink(missing_ok=True)
        self.acquired = False

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *exc):
        self.release()
        return False


def write_heartbeat(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(path)


def watchdog_status(heartbeat_path, max_age_seconds=300, now=None):
    """Judge daemon liveness from heartbeat age. A missing or
    unreadable heartbeat is unhealthy, with the reason named."""
    now = now or _utcnow()
    path = Path(heartbeat_path)
    if not path.exists():
        return {"healthy": False, "reason": "no heartbeat file",
                "heartbeat": str(path)}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        beat = datetime.strptime(payload["last_tick_at"],
                                 "%Y-%m-%dT%H:%M:%S")
    except (OSError, ValueError, KeyError) as exc:
        return {"healthy": False, "reason": f"unreadable heartbeat: {exc}",
                "heartbeat": str(path)}
    age = (now - beat).total_seconds()
    return {"healthy": age <= max_age_seconds,
            "reason": "heartbeat fresh" if age <= max_age_seconds
                      else "heartbeat stale: daemon hung or dead",
            "age_seconds": round(age, 1),
            "max_age_seconds": max_age_seconds,
            "pid": payload.get("pid"), "tick": payload.get("tick"),
            "last_status": payload.get("last_status"),
            "consecutive_failures": payload.get("consecutive_failures"),
            "heartbeat": str(path)}


def notify_systemd(message):
    """Best-effort sd_notify. Returns True when a notification socket
    existed and the datagram was sent; never raises."""
    address = os.environ.get("NOTIFY_SOCKET")
    if not address:
        return False
    if address.startswith("@"):
        address = "\0" + address[1:]
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.connect(address)
            sock.sendall(message.encode())
        return True
    except OSError:
        return False


def run_scheduler(tick_fn, interval_seconds=60, lock_path=None,
                  heartbeat_path=None, max_ticks=None,
                  max_backoff_seconds=900, stale_after_seconds=900,
                  sleep=time.sleep, now_fn=_utcnow,
                  install_signals=True, log=print):
    """Run tick_fn(now) on an interval until stopped or max_ticks.

    tick_fn returns a detail value recorded in the heartbeat; raising
    counts as a failed tick and backs off. Returns a summary dict.
    SIGTERM/SIGINT finish the current tick, then stop cleanly."""
    if interval_seconds <= 0:
        raise ValueError("interval_seconds must be positive")
    lock = FileLock(lock_path, stale_after_seconds, now_fn) \
        if lock_path else None
    if lock is not None:
        lock.acquire()
    stop = {"requested": False}
    previous_handlers = {}
    if install_signals and threading.current_thread() is threading.main_thread():
        def _request_stop(signum, frame):
            stop["requested"] = True
        for sig in (signal.SIGTERM, signal.SIGINT):
            previous_handlers[sig] = signal.signal(sig, _request_stop)
    ticks = failures = consecutive = 0
    try:
        notify_systemd("READY=1")
        while not stop["requested"] and \
                (max_ticks is None or ticks < max_ticks):
            ticks += 1
            now = now_fn()
            try:
                detail = tick_fn(now)
                status, consecutive = "ok", 0
            except Exception as exc:  # recorded, backed off, not hidden
                detail = f"{type(exc).__name__}: {exc}"
                status = "failed"
                failures += 1
                consecutive += 1
            delay = interval_seconds if status == "ok" else min(
                max_backoff_seconds,
                interval_seconds * (2 ** consecutive))
            if heartbeat_path:
                write_heartbeat(heartbeat_path, {
                    "pid": os.getpid(), "host": socket.gethostname(),
                    "tick": ticks, "last_tick_at": _fmt(now),
                    "last_status": status,
                    "consecutive_failures": consecutive,
                    "next_sleep_seconds": delay,
                    "detail": str(detail)[:500]})
            notify_systemd("WATCHDOG=1")
            log(f"scheduler tick {ticks}: {status} {detail}")
            if stop["requested"] or \
                    (max_ticks is not None and ticks >= max_ticks):
                break
            sleep(delay)
    finally:
        for sig, handler in previous_handlers.items():
            signal.signal(sig, handler)
        if lock is not None:
            lock.release()
    return {"ticks": ticks, "failures": failures,
            "stopped_by_signal": stop["requested"]}
