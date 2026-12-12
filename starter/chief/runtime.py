"""Vessel runtime harness: actually spawn agents under the
hierarchy contracts in ``chief.hierarchy``.

Stdlib only. Two worker kinds:

- ``thread``: a builtin (or, via the Python API, a callable) run in
  a daemon thread. Threads cannot be killed; on timeout/stop the
  attempt is abandoned and its late result is discarded. Builtins
  cooperate with the stop event.
- ``subprocess``: an argv (never a shell string) run with
  ``subprocess.Popen`` in its own session. The handoff envelope is
  JSON on stdin; the agent must print one JSON object on stdout.
  Timeout/stop kills the whole process group.

Enforcement happens before spawn, never after: a complete handoff
contract, downward delegation within the depth limit, layer write
surfaces, per-layer budget shares, and layer mandates (the owner
is human and is never spawned; supervisor/judge evaluate, they do
not execute arbitrary subprocesses). A refused agent is not
spawned, and its dependents are skipped, not guessed at.

Handoffs travel through a persistent (SQLite) message bus:
publish -> claim -> ack on success, nack on failure, dead-letter
after the attempt budget. Inflight messages left by a crashed
process are requeued on open. Every attempt is a trace span
(``hierarchy.Tracer``) under one root span per run, optionally
appended to a JSONL trace file.

Honest limits: this is a local harness, not a sandbox. A
subprocess argv is operator-trusted code running with the
operator's privileges; contract checks gate *whether* it spawns,
not what it can do once running. No LLM is bundled: an "agent" is
whatever argv/callable the operator registers. Cross-host
execution and a distributed queue remain operator infrastructure.
"""
from __future__ import annotations

import json
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import hierarchy as h

STARTER_DIR = Path(__file__).resolve().parent.parent

# Builtins a layer may run. Supervisor/judge evaluate only; the
# owner is never spawned at all (see validate_agent).
EVALUATION_BUILTINS = {"evaluate", "verify"}
LAYER_BUILTINS = {
    "supervisor": EVALUATION_BUILTINS,
    "judge": EVALUATION_BUILTINS,
}
KNOWN_BUILTINS = {"echo", "sleep", "fail", "synthesize",
                  "evaluate", "verify", "count_words"}


# ------------------------------------------------------------------
# Persistent message bus
# ------------------------------------------------------------------
class PersistentMessageBus:
    """SQLite-backed handoff queue: publish/claim/ack/nack with
    dead-lettering and crash recovery of inflight messages.

    Same semantics as ``hierarchy.MessageBus``, durable across
    processes. Claim is atomic (BEGIN IMMEDIATE), so several
    harness processes may share one bus file.
    """

    def __init__(self, path, max_attempts=3, recover=True):
        self.path = str(path)
        self.max_attempts = max_attempts
        self._lock = threading.Lock()
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS messages ("
                " id TEXT PRIMARY KEY, topic TEXT NOT NULL,"
                " payload TEXT NOT NULL, from_layer TEXT,"
                " status TEXT NOT NULL DEFAULT 'queued',"
                " attempts INTEGER NOT NULL DEFAULT 0,"
                " max_attempts INTEGER NOT NULL,"
                " claimed_by TEXT, run_id TEXT,"
                " created_ts REAL NOT NULL, updated_ts REAL NOT NULL)")
            if recover:
                # A previous process died holding these; they were
                # never acked, so the work is not done: requeue.
                self._db.execute(
                    "UPDATE messages SET status='queued',"
                    " claimed_by=NULL, updated_ts=? "
                    "WHERE status='inflight'", (time.time(),))
            self._db.commit()

    def publish(self, topic, payload, from_layer="coordinator",
                max_attempts=None, run_id=None):
        msg_id = uuid.uuid4().hex[:16]
        now = time.time()
        with self._lock:
            self._db.execute(
                "INSERT INTO messages (id, topic, payload, from_layer,"
                " max_attempts, run_id, created_ts, updated_ts)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (msg_id, topic, json.dumps(payload), from_layer,
                 max_attempts or self.max_attempts, run_id, now, now))
            self._db.commit()
        return msg_id

    def claim(self, topic=None, claimed_by=None):
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT * FROM messages WHERE status='queued'"
                    + (" AND topic=?" if topic else "")
                    + " ORDER BY created_ts LIMIT 1",
                    (topic,) if topic else ()).fetchone()
                if row is None:
                    self._db.execute("COMMIT")
                    return None
                self._db.execute(
                    "UPDATE messages SET status='inflight',"
                    " attempts=attempts+1, claimed_by=?, updated_ts=?"
                    " WHERE id=?",
                    (claimed_by, time.time(), row["id"]))
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise
        msg = dict(row)
        msg["payload"] = json.loads(msg["payload"])
        msg["attempts"] += 1
        msg["status"] = "inflight"
        return msg

    def claim_id(self, msg_id, claimed_by=None):
        """Claim one specific message. The runtime uses this so
        parallel agents on one topic can never claim each other's
        handoff; claim(topic) is for external queue consumers."""
        with self._lock:
            cur = self._db.execute(
                "UPDATE messages SET status='inflight',"
                " attempts=attempts+1, claimed_by=?, updated_ts=?"
                " WHERE id=? AND status='queued'",
                (claimed_by, time.time(), msg_id))
            self._db.commit()
            if cur.rowcount != 1:
                return None
            row = self._db.execute(
                "SELECT * FROM messages WHERE id=?",
                (msg_id,)).fetchone()
        msg = dict(row)
        msg["payload"] = json.loads(msg["payload"])
        return msg

    def ack(self, msg_id):
        with self._lock:
            cur = self._db.execute(
                "UPDATE messages SET status='acked', updated_ts=?"
                " WHERE id=? AND status='inflight'",
                (time.time(), msg_id))
            self._db.commit()
            return cur.rowcount == 1

    def nack(self, msg_id):
        """Requeue, or dead-letter once the attempt budget is spent.
        Returns 'requeued', 'dead', or None if not inflight."""
        with self._lock:
            row = self._db.execute(
                "SELECT attempts, max_attempts FROM messages"
                " WHERE id=? AND status='inflight'",
                (msg_id,)).fetchone()
            if row is None:
                return None
            status = ("dead" if row["attempts"] >= row["max_attempts"]
                      else "queued")
            self._db.execute(
                "UPDATE messages SET status=?, claimed_by=NULL,"
                " updated_ts=? WHERE id=?",
                (status, time.time(), msg_id))
            self._db.commit()
            return "dead" if status == "dead" else "requeued"

    def stats(self):
        with self._lock:
            rows = self._db.execute(
                "SELECT status, COUNT(*) AS n FROM messages"
                " GROUP BY status").fetchall()
        counts = {r["status"]: r["n"] for r in rows}
        return {"queued": counts.get("queued", 0),
                "inflight": counts.get("inflight", 0),
                "acked": counts.get("acked", 0),
                "dead_letter": counts.get("dead", 0)}

    def dead_letters(self):
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM messages WHERE status='dead'"
                " ORDER BY updated_ts").fetchall()
        out = []
        for r in rows:
            msg = dict(r)
            msg["payload"] = json.loads(msg["payload"])
            out.append(msg)
        return out

    def close(self):
        with self._lock:
            self._db.close()


# ------------------------------------------------------------------
# Agent specs and contract enforcement
# ------------------------------------------------------------------
@dataclass
class AgentSpec:
    name: str
    layer: str
    kind: str = "thread"            # thread | subprocess
    builtin: str = "echo"           # thread kind (or worker entry)
    argv: list = field(default_factory=list)   # subprocess kind
    handler: object = None          # thread callable (API only)
    payload: dict = field(default_factory=dict)
    handoff: dict = field(default_factory=dict)
    depends_on: list = field(default_factory=list)
    writes: list = field(default_factory=list)
    role: str = None
    timeout_s: float = None
    max_retries: int = 0
    # One declared material change per retry, e.g.
    # ["increase_timeout", "smaller_payload"]. A retry without a
    # new changed variable is refused (hierarchy.RetryPolicy).
    retry_changes: list = field(default_factory=list)
    cwd: str = None
    env: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data):
        known = {f for f in cls.__dataclass_fields__} - {"handler"}
        unknown = set(data) - known
        if unknown:
            raise ValueError(
                f"agent '{data.get('name')}': unknown fields "
                f"{sorted(unknown)}")
        return cls(**data)


def validate_agent(spec, total_budget=None):
    """Contract enforcement at spawn time. Returns a list of
    refusal reasons; empty means the agent may spawn."""
    reasons = []
    if spec.layer not in h.LAYER_INDEX:
        return [f"unknown layer '{spec.layer}'"]
    if spec.layer == "owner":
        reasons.append("owner is human; the harness never spawns "
                       "the owner layer")
    if spec.kind not in ("thread", "subprocess"):
        reasons.append(f"unknown kind '{spec.kind}'")
    # Handoff contract: every required field, delegation direction,
    # depth. The handoff target must be this agent's layer: an
    # agent may not be spawned under someone else's contract.
    hand = h.Handoff(**{k: v for k, v in spec.handoff.items()
                        if k in h.Handoff.__dataclass_fields__})
    verdict = hand.validate()
    if verdict["missing"]:
        reasons.append("handoff missing fields: "
                       + ", ".join(verdict["missing"]))
    reasons.extend(verdict["delegation"]["reasons"])
    if hand.to_layer != spec.layer:
        reasons.append(f"handoff to_layer '{hand.to_layer}' != agent "
                       f"layer '{spec.layer}'")
    if hand.budget and hand.budget < 0:
        reasons.append("handoff budget is negative")
    if total_budget is not None and hand.budget:
        share = h.BUDGET_SHARES[spec.layer] * total_budget
        if hand.budget > share:
            reasons.append(
                f"handoff budget {hand.budget} exceeds {spec.layer} "
                f"share {share:.4g} of total {total_budget}")
    # Layer mandates: supervisor/judge evaluate, never execute.
    if spec.layer in LAYER_BUILTINS:
        if spec.kind == "subprocess":
            reasons.append(f"{spec.layer} evaluates; arbitrary "
                           "subprocess execution is refused")
        elif spec.handler is not None or \
                spec.builtin not in LAYER_BUILTINS[spec.layer]:
            reasons.append(
                f"{spec.layer} may run only "
                f"{sorted(LAYER_BUILTINS[spec.layer])} builtins, "
                f"not '{spec.builtin}'")
    if spec.kind == "subprocess":
        if not spec.argv or not all(isinstance(a, str)
                                    for a in spec.argv):
            reasons.append("subprocess argv must be a non-empty "
                           "list of strings (no shell)")
    elif spec.handler is None and spec.builtin not in KNOWN_BUILTINS:
        reasons.append(f"unknown builtin '{spec.builtin}'")
    # Write surfaces.
    for write in spec.writes:
        check = h.delegate_check(hand.from_layer, spec.layer,
                                 depth=hand.depth, role=spec.role,
                                 write=write)
        reasons.extend(r for r in check["reasons"]
                       if "write" in r or "role" in r)
    if spec.timeout_s is not None and spec.timeout_s <= 0:
        reasons.append("timeout_s must be positive")
    if spec.max_retries < 0:
        reasons.append("max_retries must be >= 0")
    # Deduplicate, keep order.
    return list(dict.fromkeys(reasons))


# ------------------------------------------------------------------
# Builtin thread workers (also the subprocess worker entrypoint)
# ------------------------------------------------------------------
def _builtin(name, ctx):
    payload = ctx["payload"]
    if name == "echo":
        return {"echo": payload, "agent": ctx["agent"],
                "layer": ctx["layer"], "attempt": ctx["attempt"]}
    if name == "count_words":
        text = str(payload.get("text", ""))
        return {"words": len(text.split()),
                "evidence": f"counted {len(text.split())} words"}
    if name == "sleep":
        seconds = float(payload.get("seconds", 1))
        # Cooperative stop: wake immediately when stopped.
        if ctx["stop_event"].wait(seconds):
            raise InterruptedError("stopped during sleep")
        return {"slept_s": seconds}
    if name == "fail":
        raise RuntimeError(str(payload.get("message", "builtin fail")))
    if name == "synthesize":
        deps = ctx["dependencies"]
        return {"synthesis_of": sorted(deps),
                "results": deps,
                "evidence": f"{len(deps)} dependency result(s) "
                            "integrated"}
    if name in ("evaluate", "verify"):
        deps = ctx["dependencies"]
        evidence = [d.get("evidence") for d in deps.values()
                    if isinstance(d, dict) and d.get("evidence")]
        claim = payload.get("claim", "dependency work is evidenced")
        verdict = h.verify_claim(
            claim, evidence,
            judge_family=payload.get("judge_family", "runtime-judge"),
            author_family=payload.get("author_family"),
            attacker_family=payload.get("attacker_family"))
        return {"verdict": "accept" if verdict["verified"]
                else "reject",
                "reasons": verdict["reasons"],
                "evidence_seen": evidence}
    raise ValueError(f"unknown builtin '{name}'")


def worker_main(argv=None):
    """Subprocess entrypoint: ``python3 -m chief.runtime --worker
    NAME`` reads the envelope JSON on stdin, prints one JSON
    object. Lets a plan spawn vessel agents without shell code."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 2 or argv[0] != "--worker":
        print(json.dumps({"error": "usage: --worker NAME"}))
        return 2
    envelope = json.load(sys.stdin)
    ctx = {"agent": envelope.get("agent"), "layer":
           envelope.get("layer"), "attempt": envelope.get("attempt", 1),
           "payload": envelope.get("payload", {}),
           "dependencies": envelope.get("dependencies", {}),
           "stop_event": threading.Event()}
    try:
        result = _builtin(argv[1], ctx)
    except Exception as exc:  # report, exit nonzero
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}))
        return 1
    result.setdefault("pid", os.getpid())
    print(json.dumps(result))
    return 0


# ------------------------------------------------------------------
# The runtime
# ------------------------------------------------------------------
class _AttemptFailure(Exception):
    def __init__(self, signature, detail, kind="failed"):
        super().__init__(detail)
        self.signature = signature
        self.detail = detail
        self.kind = kind  # failed | timeout | stopped


class VesselRuntime:
    """Spawn a plan of agents as a DAG under hierarchy contracts.

    plan = {"budget": 100, "timeout_s": 30, "max_parallel": 4,
            "max_wall_s": None, "agents": [AgentSpec dicts]}
    """

    def __init__(self, bus_path=":memory:", trace_path=None):
        self.bus = PersistentMessageBus(bus_path)
        self.trace_path = trace_path
        self.tracer = h.Tracer()
        self._stop = threading.Event()
        self._procs = set()
        self._procs_lock = threading.Lock()
        self._trace_lock = threading.Lock()

    # -- lifecycle -------------------------------------------------
    def stop(self):
        """Stop the run: subprocess groups are killed, cooperative
        thread builtins wake, no new agents spawn."""
        self._stop.set()
        with self._procs_lock:
            procs = list(self._procs)
        for proc in procs:
            self._kill(proc)

    def close(self):
        self.bus.close()

    @staticmethod
    def _kill(proc):
        if proc.poll() is not None:
            return
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                proc.kill()
            proc.wait(timeout=2)
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            try:
                if pipe and not pipe.closed:
                    pipe.close()
            except OSError:
                pass

    # -- tracing ---------------------------------------------------
    def _end_span(self, span_id, outcome, detail="", **extra):
        span = self.tracer.end(span_id, outcome=outcome,
                               detail=detail)
        if span is None:
            return None
        span.update(extra)
        if self.trace_path:
            with self._trace_lock:
                with open(self.trace_path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(span) + "\n")
        return span

    # -- one attempt -----------------------------------------------
    def _run_thread(self, spec, ctx, timeout):
        box = {}

        def target():
            try:
                fn = spec.handler or (
                    lambda c: _builtin(spec.builtin, c))
                box["result"] = fn(ctx)
            except BaseException as exc:  # noqa: BLE001 - reported
                box["error"] = exc

        thread = threading.Thread(target=target, daemon=True,
                                  name=f"chief-{spec.name}")
        thread.start()
        deadline = time.monotonic() + timeout
        while thread.is_alive():
            if self._stop.is_set():
                raise _AttemptFailure("stopped", "run stopped",
                                      kind="stopped")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                # Threads cannot be killed; abandon the attempt.
                raise _AttemptFailure(
                    f"timeout:{spec.name}",
                    f"thread attempt exceeded {timeout}s "
                    "(abandoned; result discarded)", kind="timeout")
            thread.join(min(remaining, 0.02))
        if "error" in box:
            exc = box["error"]
            if isinstance(exc, InterruptedError) and \
                    self._stop.is_set():
                raise _AttemptFailure("stopped", str(exc),
                                      kind="stopped")
            raise _AttemptFailure(
                f"{type(exc).__name__}:{exc}", str(exc))
        result = box.get("result")
        if not isinstance(result, dict):
            result = {"result": result}
        return result, None

    def _run_subprocess(self, spec, envelope, timeout):
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(
            [str(STARTER_DIR), env.get("PYTHONPATH", "")]).rstrip(
            os.pathsep)
        env.update({str(k): str(v) for k, v in spec.env.items()})
        env.update({"CHIEF_AGENT": spec.name,
                    "CHIEF_LAYER": spec.layer,
                    "CHIEF_RUN_ID": envelope["run_id"],
                    "CHIEF_ATTEMPT": str(envelope["attempt"])})
        try:
            proc = subprocess.Popen(
                spec.argv, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, cwd=spec.cwd or str(STARTER_DIR), env=env,
                start_new_session=True)
        except OSError as exc:
            raise _AttemptFailure(f"spawn:{type(exc).__name__}",
                                  f"could not spawn {spec.argv}: {exc}")
        with self._procs_lock:
            self._procs.add(proc)
        try:
            deadline = time.monotonic() + timeout
            stdin_data = json.dumps(envelope)
            while True:
                if self._stop.is_set():
                    self._kill(proc)
                    raise _AttemptFailure("stopped", "run stopped",
                                          kind="stopped")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._kill(proc)
                    raise _AttemptFailure(
                        f"timeout:{spec.name}",
                        f"subprocess exceeded {timeout}s; process "
                        "group killed", kind="timeout")
                try:
                    out, err = proc.communicate(
                        input=stdin_data,
                        timeout=min(remaining, 0.05))
                    break
                except subprocess.TimeoutExpired:
                    stdin_data = None  # already written/closed
                    continue
        finally:
            with self._procs_lock:
                self._procs.discard(proc)
        if proc.returncode != 0 and self._stop.is_set():
            raise _AttemptFailure("stopped", "run stopped",
                                  kind="stopped")
        if proc.returncode != 0:
            detail = (err or out or "").strip()[-500:]
            raise _AttemptFailure(
                f"exit:{proc.returncode}:{detail[:120]}",
                f"exit {proc.returncode}: {detail}")
        try:
            result = json.loads(out)
        except (ValueError, TypeError):
            raise _AttemptFailure(
                "bad-output:not-json",
                f"stdout is not one JSON object: {out.strip()[:200]!r}")
        if not isinstance(result, dict):
            raise _AttemptFailure("bad-output:not-object",
                                  "stdout JSON is not an object")
        return result, proc.pid

    def _drain_to_dead(self, msg_id, claimed_by):
        while self.bus.claim_id(msg_id, claimed_by=claimed_by):
            if self.bus.nack(msg_id) == "dead":
                break

    # -- one agent, with retry/stop --------------------------------
    def _run_agent(self, spec, plan, run_id, root_span, results):
        record = {"name": spec.name, "layer": spec.layer,
                  "kind": spec.kind, "status": "pending",
                  "attempts": 0, "result": None, "error": None,
                  "stop_reason": None, "pid": None, "span_ids": [],
                  "bus_message_id": None, "duration_s": None}
        started = time.monotonic()
        msg_id = self.bus.publish(
            f"handoff.{spec.layer}",
            {"agent": spec.name, "handoff": spec.handoff,
             "payload": spec.payload},
            from_layer=spec.handoff.get("from_layer", "coordinator"),
            max_attempts=spec.max_retries + 1, run_id=run_id)
        record["bus_message_id"] = msg_id
        policy = h.RetryPolicy(max_retries=spec.max_retries)
        timeout = spec.timeout_s or plan.get("timeout_s", 30)
        used_changes = []
        while True:
            if self._stop.is_set():
                record.update(status="stopped",
                              stop_reason="run stopped before spawn")
                self._drain_to_dead(msg_id, spec.name)
                break
            claimed = self.bus.claim_id(msg_id,
                                        claimed_by=spec.name)
            if claimed is None:
                # Another consumer took it, or it dead-lettered.
                record.update(status="failed",
                              error="handoff message unavailable "
                                    "on bus (claimed elsewhere or "
                                    "dead-lettered)")
                break
            record["attempts"] += 1
            attempt = record["attempts"]
            span_id = self.tracer.start(
                spec.name, spec.layer,
                f"{spec.kind}:attempt-{attempt}", parent_id=root_span)
            record["span_ids"].append(span_id)
            ctx = {"agent": spec.name, "layer": spec.layer,
                   "attempt": attempt, "payload": spec.payload,
                   "dependencies": {d: results[d]["result"]
                                    for d in spec.depends_on},
                   "stop_event": self._stop, "run_id": run_id}
            try:
                if spec.kind == "subprocess":
                    envelope = {k: ctx[k] for k in
                                ("agent", "layer", "attempt",
                                 "payload", "dependencies", "run_id")}
                    envelope["handoff"] = spec.handoff
                    result, pid = self._run_subprocess(
                        spec, envelope, timeout)
                else:
                    result, pid = self._run_thread(spec, ctx, timeout)
            except _AttemptFailure as fail:
                self._end_span(span_id, fail.kind, fail.detail,
                               attempt=attempt, kind=spec.kind,
                               signature=fail.signature)
                record["error"] = fail.detail
                outcome = self.bus.nack(msg_id)
                if fail.kind == "stopped":
                    record.update(status="stopped",
                                  stop_reason=fail.detail)
                    if outcome == "requeued":
                        self._drain_to_dead(msg_id, spec.name)
                    break
                # Retry only with a new declared changed variable.
                change = None
                idx = attempt - 1
                if idx < len(spec.retry_changes):
                    candidate = spec.retry_changes[idx]
                    if candidate not in used_changes:
                        change = candidate
                verdict = policy.record_failure(
                    fail.signature, changed_variable=change)
                if attempt > spec.max_retries or \
                        verdict["action"] == "stop" or change is None:
                    record["status"] = fail.kind  # failed | timeout
                    record["stop_reason"] = (
                        verdict["reason"] if change is not None or
                        verdict["action"] == "stop" else
                        "retry refused: no new changed variable "
                        "declared (retry_changes)")
                    if outcome == "requeued":
                        # Attempt budget spent but bus would requeue:
                        # drain it to dead-letter so no zombie work
                        # remains queued after the run.
                        self._drain_to_dead(msg_id, spec.name)
                    break
                used_changes.append(change)
                if change == "increase_timeout":
                    timeout *= 2
                record["stop_reason"] = (
                    f"retrying with changed variable: {change}")
                continue
            self._end_span(span_id, "ok", "", attempt=attempt,
                           kind=spec.kind, pid=pid)
            self.bus.ack(msg_id)
            record.update(status="ok", result=result, pid=pid,
                          error=None, stop_reason=None)
            break
        record["duration_s"] = round(time.monotonic() - started, 4)
        return record

    # -- whole plan --------------------------------------------------
    def run(self, plan):
        """Validate, then spawn. Structural plan errors raise
        ValueError; per-agent contract refusals are reported in
        the result and those agents never spawn."""
        specs = [s if isinstance(s, AgentSpec)
                 else AgentSpec.from_dict(s)
                 for s in plan.get("agents", [])]
        names = [s.name for s in specs]
        if len(names) != len(set(names)):
            raise ValueError(f"duplicate agent names: {names}")
        by_name = {s.name: s for s in specs}
        for spec in specs:
            for dep in spec.depends_on:
                if dep not in by_name:
                    raise ValueError(
                        f"agent '{spec.name}' depends on unknown "
                        f"'{dep}'")
        waits = {s.name: s.depends_on[0] for s in specs
                 if s.depends_on}
        # Full cycle check (detect_deadlock covers single-wait;
        # do a proper DFS for multi-dependency plans).
        state = {}

        def visit(node, path):
            if state.get(node) == "done":
                return
            if state.get(node) == "open":
                raise ValueError("dependency cycle: "
                                 + " -> ".join(path + [node]))
            state[node] = "open"
            for dep in by_name[node].depends_on:
                visit(dep, path + [node])
            state[node] = "done"

        for name in names:
            visit(name, [])
        _ = waits  # single-wait view kept for parity with hierarchy

        run_id = plan.get("run_id") or uuid.uuid4().hex[:12]
        total_budget = plan.get("budget")
        allocator = (h.ResourceAllocator(total_budget)
                     if total_budget is not None else None)
        refusals = {}
        for spec in specs:  # plan order: deterministic budget use
            reasons = validate_agent(spec, total_budget)
            if not reasons and allocator is not None and \
                    spec.handoff.get("budget"):
                alloc = allocator.allocate(
                    spec.layer, spec.handoff["budget"])
                if not alloc["allocated"]:
                    reasons = [f"{spec.layer} layer budget share "
                               f"exhausted (cap {alloc['cap']:.4g}, "
                               f"spent {alloc['spent']:.4g})"]
            if reasons:
                refusals[spec.name] = reasons

        root_span = self.tracer.start("runtime", "coordinator",
                                      f"run:{run_id}")
        results = {}
        for name, reasons in refusals.items():
            spec = by_name[name]
            results[name] = {
                "name": name, "layer": spec.layer, "kind": spec.kind,
                "status": "refused", "attempts": 0, "result": None,
                "error": "; ".join(reasons),
                "stop_reason": "contract enforcement at spawn",
                "pid": None, "span_ids": [], "bus_message_id": None,
                "duration_s": 0.0}
            span_id = self.tracer.start(name, spec.layer, "refused",
                                        parent_id=root_span)
            self._end_span(span_id, "refused", "; ".join(reasons),
                           kind=spec.kind)

        max_parallel = max(1, int(plan.get("max_parallel", 4)))
        max_wall = plan.get("max_wall_s")
        wall_deadline = (time.monotonic() + max_wall
                         if max_wall else None)
        pending = [s for s in specs if s.name not in results]
        running = {}  # name -> thread

        def worker(spec):
            results[spec.name] = self._run_agent(
                spec, plan, run_id, root_span, results)

        while pending or running:
            if wall_deadline and time.monotonic() > wall_deadline \
                    and not self._stop.is_set():
                self.stop()
            # Skip agents whose dependency did not succeed.
            for spec in list(pending):
                bad = [d for d in spec.depends_on
                       if d in results
                       and results[d]["status"] != "ok"]
                if bad:
                    pending.remove(spec)
                    results[spec.name] = {
                        "name": spec.name, "layer": spec.layer,
                        "kind": spec.kind, "status": "skipped",
                        "attempts": 0, "result": None,
                        "error": "dependency did not succeed: "
                                 + ", ".join(
                                     f"{d}={results[d]['status']}"
                                     for d in bad),
                        "stop_reason": "never spawn on failed "
                                       "dependency",
                        "pid": None, "span_ids": [],
                        "bus_message_id": None, "duration_s": 0.0}
                    span_id = self.tracer.start(
                        spec.name, spec.layer, "skipped",
                        parent_id=root_span)
                    self._end_span(span_id, "skipped",
                                   results[spec.name]["error"],
                                   kind=spec.kind)
            if self._stop.is_set():
                for spec in list(pending):
                    pending.remove(spec)
                    results[spec.name] = {
                        "name": spec.name, "layer": spec.layer,
                        "kind": spec.kind, "status": "stopped",
                        "attempts": 0, "result": None,
                        "error": "run stopped before spawn",
                        "stop_reason": "stop", "pid": None,
                        "span_ids": [], "bus_message_id": None,
                        "duration_s": 0.0}
            ready = [s for s in pending
                     if all(d in results
                            and results[d]["status"] == "ok"
                            for d in s.depends_on)]
            for spec in ready:
                if len(running) >= max_parallel:
                    break
                pending.remove(spec)
                thread = threading.Thread(target=worker,
                                          args=(spec,), daemon=True,
                                          name=f"chief-run-{spec.name}")
                running[spec.name] = thread
                thread.start()
            for name in list(running):
                if not running[name].is_alive():
                    running[name].join()
                    del running[name]
            if pending and not running and not ready:
                # Unreachable after cycle check unless deps failed,
                # which the skip pass above handles; fail closed.
                for spec in pending:
                    results[spec.name] = {
                        "name": spec.name, "layer": spec.layer,
                        "kind": spec.kind, "status": "skipped",
                        "attempts": 0, "result": None,
                        "error": "dependencies never became ready",
                        "stop_reason": "deadlock guard", "pid": None,
                        "span_ids": [], "bus_message_id": None,
                        "duration_s": 0.0}
                pending = []
            if running:
                time.sleep(0.005)

        ok = all(r["status"] == "ok" for r in results.values()) \
            and bool(results)
        status = ("ok" if ok else
                  "stopped" if self._stop.is_set() else "failed")
        self._end_span(root_span, "ok" if ok else status,
                       f"{sum(r['status'] == 'ok' for r in results.values())}"
                       f"/{len(results)} agents ok")
        return {
            "run_id": run_id, "ok": ok, "status": status,
            "agents": {name: results[name] for name in names},
            "refusals": refusals,
            "bus": self.bus.stats(),
            "dead_letters": [m["id"]
                             for m in self.bus.dead_letters()],
            "budget": allocator.report() if allocator else None,
            "traces": {"spans": list(self.tracer.spans),
                       "summary": self.tracer.summary()},
        }


def run_plan(plan, bus_path=":memory:", trace_path=None):
    runtime = VesselRuntime(bus_path=bus_path, trace_path=trace_path)
    try:
        return runtime.run(plan)
    finally:
        runtime.close()


def _handoff(task, from_layer, to_layer, budget=5, depth=0):
    return {"task": task, "outcome": f"{task} done with evidence",
            "context": "runtime demo (synthetic)",
            "constraints": "stdlib only; no external sending",
            "deliverable": "JSON result with evidence",
            "verification": "judge checks evidence attached",
            "budget": budget,
            "stop_conditions": "timeout or identical failure twice",
            "from_layer": from_layer, "to_layer": to_layer,
            "depth": depth}


def demo_plan():
    """Synthetic end-to-end vessel: coordinator decomposes, two
    worker subprocesses execute, a judge evaluates evidence, the
    coordinator synthesizes. All data invented."""
    worker_argv = [sys.executable, "-m", "chief.runtime",
                   "--worker", "count_words"]
    return {
        "budget": 100, "timeout_s": 10, "max_parallel": 4,
        "agents": [
            {"name": "coordinator", "layer": "coordinator",
             "kind": "thread", "builtin": "echo",
             "payload": {"plan": ["count-a", "count-b"]},
             "handoff": _handoff("decompose counting task",
                                 "owner", "coordinator", budget=10)},
            {"name": "worker-a", "layer": "worker",
             "kind": "subprocess", "argv": worker_argv,
             "payload": {"text": "user revenue transaction"},
             "depends_on": ["coordinator"], "writes": ["evidence"],
             "handoff": _handoff("count words in text A",
                                 "coordinator", "worker", budget=10)},
            {"name": "worker-b", "layer": "worker",
             "kind": "subprocess", "argv": worker_argv,
             "payload": {"text": "evidence before assertion always"},
             "depends_on": ["coordinator"], "writes": ["evidence"],
             "handoff": _handoff("count words in text B",
                                 "coordinator", "worker", budget=10)},
            {"name": "judge", "layer": "judge", "kind": "thread",
             "builtin": "evaluate",
             "payload": {"claim": "word counts are evidenced",
                         "author_family": "worker",
                         "judge_family": "runtime-judge"},
             "depends_on": ["worker-a", "worker-b"],
             "writes": ["verdict"],
             "handoff": _handoff("verify worker evidence",
                                 "coordinator", "judge", budget=5)},
            {"name": "synthesis", "layer": "coordinator",
             "kind": "thread", "builtin": "synthesize",
             "depends_on": ["worker-a", "worker-b", "judge"],
             "writes": ["synthesis"],
             "handoff": _handoff("integrate verified results",
                                 "supervisor", "coordinator",
                                 budget=5)},
        ],
    }


def run_demo(bus_path=":memory:", trace_path=None):
    result = run_plan(demo_plan(), bus_path=bus_path,
                      trace_path=trace_path)
    result["synthetic"] = True
    return result


if __name__ == "__main__":
    raise SystemExit(worker_main())
