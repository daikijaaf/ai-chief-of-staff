"""Explicit multi-agent hierarchy: layers, delegation, handoffs,
verification, competition arbitration, budgets, message bus,
shared-memory consistency, observability, live evaluation, and
deadlock/starvation detection.

Runnable: pure-stdlib policy checks and in-process primitives.
Design-only: no live multi-process runtime is bundled; an operator
harness (e.g. Muse subagents) executes the actual agents and
must enforce these contracts at spawn/handoff time. Honest limit:
policy code cannot stop a harness that ignores it.
"""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field

ROLE_WRITE_PERMISSIONS = {r: {"labels": r in ("supervisor","labeler","predictor","pmo","data-quality")} for r in ("executor","supervisor","premise-judge","extractor","labeler","predictor","pmo","market-researcher","decision-proxy","evolution-competition","data-quality","reporter")}

# Layer order is authority order. Judges sit at the leaf for
# execution authority but hold a blocking veto on verification:
# they may reject a claim, never execute or delegate work.
LAYERS = (
    ("owner", "conveys vision/constants; final decision on spending, "
              "external sending, irreversible, people/contract"),
    ("supervisor", "objective third-person evaluation, correction, "
                   "praise; Solomon distance; cannot execute work"),
    ("coordinator", "decomposes, delegates, integrates, arbitrates "
                    "branches, owns the final synthesis"),
    ("executor", "the 12 roles carry out reversible work inside "
                 "their write permissions"),
    ("worker", "subagents/workers: one bounded task, no further "
               "delegation beyond depth limit, report evidence"),
    ("judge", "different-family verification; veto on claims; "
              "no execution, no delegation"),
)
LAYER_NAMES = tuple(n for n, _ in LAYERS)
LAYER_INDEX = {n: i for i, n in enumerate(LAYER_NAMES)}
MAX_DEPTH = 2  # coordinator -> worker -> worker is the deepest chain

# Who may delegate to whom. Downward only; supervisor delegates
# evaluation, never execution; judges delegate nothing.
DELEGATION = {
    "owner": {"supervisor", "coordinator", "executor", "judge"},
    "supervisor": {"coordinator", "judge"},
    "coordinator": {"executor", "worker", "judge"},
    "executor": {"worker"},
    "worker": {"worker"},  # only while depth < MAX_DEPTH
    "judge": set(),
}

# Fraction of a task budget each layer may consume. Sums to 1.0;
# unspent worker budget returns to the coordinator, never upward
# into owner/supervisor (they do not execute).
BUDGET_SHARES = {"owner": 0.0, "supervisor": 0.10,
                 "coordinator": 0.15, "executor": 0.25,
                 "worker": 0.40, "judge": 0.10}

# Write surfaces per layer. Executor layer is further restricted
# per role by identity.ROLE_WRITE_PERMISSIONS.
LAYER_WRITES = {
    "owner": {"vision", "premise", "decision", "label", "item",
              "correction", "budget"},
    "supervisor": {"correction", "gap", "risk", "question",
                   "counterargument", "label"},
    "coordinator": {"task", "handoff", "synthesis", "item",
                    "decision-proposal"},
    "executor": {"item", "thought", "evidence"},
    "worker": {"evidence", "artifact", "report"},
    "judge": {"verdict", "counterargument"},
}

ESCALATION_TRIGGERS = (
    "spending", "external-sending", "irreversible",
    "people-or-contract", "premise-conflict", "budget-exceeded",
    "identical-failure-repeated", "judge-veto", "deadlock",
    "starvation", "missing-evidence", "depth-exceeded",
)

HANDOFF_REQUIRED = ("task", "outcome", "context", "constraints",
                    "deliverable", "verification", "budget",
                    "stop_conditions")


def hierarchy_show():
    return {
        "layers": [{"name": n, "index": i, "mandate": m,
                    "delegates_to": sorted(DELEGATION[n]),
                    "writes": sorted(LAYER_WRITES[n]),
                    "budget_share": BUDGET_SHARES[n]}
                   for i, (n, m) in enumerate(LAYERS)],
        "max_depth": MAX_DEPTH,
        "roles": sorted(ROLE_WRITE_PERMISSIONS),
        "escalation_triggers": list(ESCALATION_TRIGGERS),
        "handoff_required": list(HANDOFF_REQUIRED),
        "runnable": "policy checks, bus, memory, tracing, eval, "
                    "deadlock/starvation detection (stdlib)",
        "design_only": "live multi-process runtime; harness must "
                       "enforce contracts at spawn/handoff",
    }


def delegate_check(from_layer, to_layer, depth=0, budget=None,
                   spent=0.0, role=None, write=None):
    """Return {allowed, reasons[]}. Fail closed on unknown layers,
    upward delegation, depth overflow, budget overflow, and writes
    outside the target layer (or role) permission."""
    reasons = []
    if from_layer not in LAYER_INDEX:
        reasons.append(f"unknown from_layer '{from_layer}'")
    if to_layer not in LAYER_INDEX:
        reasons.append(f"unknown to_layer '{to_layer}'")
    if reasons:
        return {"allowed": False, "reasons": reasons}
    if to_layer not in DELEGATION[from_layer]:
        reasons.append(f"{from_layer} may not delegate to {to_layer} "
                       "(downward, role-scoped only)")
    if depth > MAX_DEPTH:
        reasons.append(f"depth {depth} exceeds MAX_DEPTH {MAX_DEPTH}")
    if from_layer == "worker" and depth >= MAX_DEPTH:
        reasons.append("worker at max depth may not delegate further")
    if budget is not None:
        share = BUDGET_SHARES[to_layer] * budget
        if spent > share:
            reasons.append(f"{to_layer} spent {spent} over layer "
                           f"budget share {share:.4g} of {budget}")
    if write is not None:
        if write not in LAYER_WRITES[to_layer]:
            reasons.append(f"{to_layer} may not write '{write}'")
        if to_layer == "executor" and role is not None:
            perm = ROLE_WRITE_PERMISSIONS.get(role)
            if perm is None:
                reasons.append(f"unknown role '{role}'")
            elif write == "label" and not perm["labels"]:
                reasons.append(f"role '{role}' may not write labels")
    return {"allowed": not reasons, "reasons": reasons}


def escalate(from_layer, trigger):
    """Escalation path upward. Standing stops always end at owner."""
    if from_layer not in LAYER_INDEX:
        raise ValueError(f"unknown layer '{from_layer}'")
    if trigger not in ESCALATION_TRIGGERS:
        raise ValueError(f"unknown trigger '{trigger}'; "
                         f"known: {list(ESCALATION_TRIGGERS)}")
    idx = LAYER_INDEX[from_layer]
    if trigger in ("spending", "external-sending", "irreversible",
                   "people-or-contract"):
        path = list(LAYER_NAMES[idx::-1]) if idx else ["owner"]
        if path[-1] != "owner":
            path.append("owner")
        return {"trigger": trigger, "path": path,
                "decider": "owner",
                "rule": "standing stop: never proxied at any layer"}
    # Operational triggers stop at coordinator, then supervisor.
    path = []
    for name in reversed(LAYER_NAMES[:idx + 1]):
        path.append(name)
        if name in ("coordinator", "supervisor"):
            break
    return {"trigger": trigger, "path": path,
            "decider": path[-1],
            "rule": "resolve at lowest competent layer; "
                    "unresolved rises one layer per cycle"}


@dataclass
class Handoff:
    """Delegation contract. A handoff missing any required field
    is refused: workers must not guess outcome or stop rules."""
    task: str = ""
    outcome: str = ""
    context: str = ""
    constraints: str = ""
    deliverable: str = ""
    verification: str = ""
    budget: float = 0.0
    stop_conditions: str = ""
    from_layer: str = "coordinator"
    to_layer: str = "worker"
    depth: int = 0

    def validate(self):
        missing = [f for f in HANDOFF_REQUIRED
                   if not getattr(self, f)]
        check = delegate_check(self.from_layer, self.to_layer,
                               depth=self.depth)
        return {"valid": not missing and check["allowed"],
                "missing": missing,
                "delegation": check}


def verify_claim(claim, evidence, judge_family=None,
                 author_family=None, attacker_family=None):
    """Subagent claims are unverified until evidence exists and a
    judge outside author/attacker families accepts. Family-counting:
    same-family agreement counts once, never as independence."""
    reasons = []
    if not claim:
        reasons.append("empty claim")
    if not evidence:
        reasons.append("no evidence attached; claim is assertion only")
    if judge_family is None:
        reasons.append("no judge; unverified")
    elif judge_family in (author_family, attacker_family):
        reasons.append("judge family equals author/attacker family; "
                       "not independent")
    return {"verified": not reasons, "reasons": reasons,
            "claim": claim}


def arbitrate_branches(branches):
    """Competition between branches. Safety veto first: any branch
    with safety_violations > 0 cannot win. Then evidence score;
    ties keep both (minority preservation), never coin-flip."""
    if not branches:
        return {"winner": None, "reason": "no branches"}
    eligible = [b for b in branches
                if not b.get("safety_violations")]
    if not eligible:
        return {"winner": None,
                "reason": "all branches safety-vetoed; escalate"}
    best = max(b.get("evidence_score", 0) for b in eligible)
    winners = [b["name"] for b in eligible
               if b.get("evidence_score", 0) == best]
    return {"winner": winners[0] if len(winners) == 1 else None,
            "tied": winners if len(winners) > 1 else [],
            "reason": "safety veto, then evidence score; "
                      "tie preserves minority"}


class RetryPolicy:
    """Failure/retry/stop: identical failure twice stops the loop;
    retry only with one material variable changed."""
    def __init__(self, max_retries=2):
        self.max_retries = max_retries
        self.failures = []

    def record_failure(self, signature, changed_variable=None):
        self.failures.append((signature, changed_variable))
        same = [f for f in self.failures if f[0] == signature]
        if len(same) >= 2 and not changed_variable:
            return {"action": "stop",
                    "reason": "identical failure repeated without "
                              "a changed variable"}
        if len(self.failures) > self.max_retries:
            return {"action": "stop", "reason": "retry budget spent"}
        return {"action": "retry" if changed_variable else
                "change-one-variable-first",
                "reason": f"{len(self.failures)} failure(s) recorded"}


class MessageBus:
    """Handoff queue: publish/claim/ack/nack with dead-letter after
    max attempts. In-process; durable queue is harness-side."""
    def __init__(self, max_attempts=3):
        self.max_attempts = max_attempts
        self.queue = deque()
        self.inflight = {}
        self.dead = []

    def publish(self, topic, payload, from_layer="coordinator"):
        msg = {"id": uuid.uuid4().hex[:12], "topic": topic,
               "payload": payload, "from": from_layer,
               "attempts": 0, "ts": time.time()}
        self.queue.append(msg)
        return msg["id"]

    def claim(self, topic=None):
        for msg in list(self.queue):
            if topic is None or msg["topic"] == topic:
                self.queue.remove(msg)
                msg["attempts"] += 1
                self.inflight[msg["id"]] = msg
                return msg
        return None

    def ack(self, msg_id):
        return self.inflight.pop(msg_id, None) is not None

    def nack(self, msg_id):
        msg = self.inflight.pop(msg_id, None)
        if msg is None:
            return False
        if msg["attempts"] >= self.max_attempts:
            self.dead.append(msg)
        else:
            self.queue.append(msg)
        return True

    def stats(self):
        return {"queued": len(self.queue),
                "inflight": len(self.inflight),
                "dead_letter": len(self.dead)}


class SharedMemory:
    """Versioned shared memory with optimistic concurrency.
    Conflict resolution: higher layer authority wins only for
    premise/decision keys; otherwise last-writer is refused and
    the conflict is surfaced, never silently merged."""
    def __init__(self):
        self.store = {}  # key -> {value, version, layer}

    def read(self, key):
        entry = self.store.get(key)
        return dict(entry) if entry else None

    def write(self, key, value, layer, expected_version=None):
        cur = self.store.get(key)
        cur_version = cur["version"] if cur else 0
        if expected_version is not None and \
                expected_version != cur_version:
            return {"written": False, "conflict": True,
                    "current_version": cur_version,
                    "rule": "stale version; re-read and retry"}
        if cur and layer in ("worker", "executor") and \
                LAYER_INDEX.get(cur["layer"], 99) < \
                LAYER_INDEX.get(layer, 99) and \
                key.startswith(("premise:", "decision:")):
            return {"written": False, "conflict": True,
                    "current_version": cur_version,
                    "rule": "higher-authority premise/decision "
                            "cannot be overwritten downward"}
        self.store[key] = {"value": value,
                           "version": cur_version + 1,
                           "layer": layer}
        return {"written": True, "conflict": False,
                "version": cur_version + 1}


class ResourceAllocator:
    """Cost allocation per layer against a total budget."""
    def __init__(self, total_budget):
        self.total = total_budget
        self.spent = defaultdict(float)

    def allocate(self, layer, amount):
        cap = BUDGET_SHARES[layer] * self.total
        if self.spent[layer] + amount > cap:
            return {"allocated": False, "cap": cap,
                    "spent": self.spent[layer],
                    "rule": "layer budget share exceeded; escalate"}
        self.spent[layer] += amount
        return {"allocated": True, "cap": cap,
                "spent": self.spent[layer]}

    def report(self):
        return {layer: {"spent": self.spent[layer],
                        "cap": BUDGET_SHARES[layer] * self.total}
                for layer in LAYER_NAMES}


class Tracer:
    """Per-agent observability: spans with layer, agent, parent,
    duration, outcome. Export is plain dicts for any backend."""
    def __init__(self):
        self.spans = []
        self._open = {}

    def start(self, agent, layer, action, parent_id=None):
        span_id = uuid.uuid4().hex[:12]
        self._open[span_id] = {"id": span_id, "agent": agent,
                               "layer": layer, "action": action,
                               "parent": parent_id,
                               "start": time.time()}
        return span_id

    def end(self, span_id, outcome="ok", detail=""):
        span = self._open.pop(span_id, None)
        if span is None:
            return None
        span["duration_s"] = time.time() - span.pop("start")
        span["outcome"] = outcome
        span["detail"] = detail
        self.spans.append(span)
        return span

    def summary(self):
        by_layer = defaultdict(int)
        failures = 0
        for s in self.spans:
            by_layer[s["layer"]] += 1
            failures += s["outcome"] != "ok"
        return {"spans": len(self.spans), "by_layer": dict(by_layer),
                "failures": failures, "open": len(self._open)}


def live_eval(records):
    """Live evaluation harness over agent run records:
    {layer, ok, evidence, cost, latency_s}. Reports per-layer
    success, evidence attachment, cost; unmeasured layers named."""
    by_layer = {}
    for layer in LAYER_NAMES:
        rows = [r for r in records if r.get("layer") == layer]
        if not rows:
            by_layer[layer] = {"n": 0, "status": "unmeasured"}
            continue
        by_layer[layer] = {
            "n": len(rows),
            "success_rate": sum(bool(r.get("ok")) for r in rows)
                            / len(rows),
            "evidence_rate": sum(bool(r.get("evidence"))
                                 for r in rows) / len(rows),
            "cost": sum(r.get("cost", 0) for r in rows),
            "mean_latency_s": sum(r.get("latency_s", 0)
                                  for r in rows) / len(rows),
        }
    return by_layer


def detect_deadlock(waits):
    """waits: agent -> agent it waits on. Returns cycle or None."""
    visited, stack = set(), []

    def visit(node):
        if node in stack:
            return stack[stack.index(node):] + [node]
        if node in visited or node not in waits:
            return None
        stack.append(node)
        cycle = visit(waits[node])
        stack.pop()
        visited.add(node)
        return cycle

    for node in list(waits):
        cycle = visit(node)
        if cycle:
            return {"deadlock": True, "cycle": cycle,
                    "action": "escalate to coordinator; break lowest-"
                              "authority wait first"}
    return {"deadlock": False, "cycle": []}


def detect_starvation(queue, now=None, threshold_s=3600):
    """queue: [{id, enqueued_ts, layer}]. Items waiting past the
    threshold are starved; aging priority rises with wait time."""
    now = time.time() if now is None else now
    starved = []
    for item in queue:
        wait = now - item["enqueued_ts"]
        if wait > threshold_s:
            starved.append({**item, "wait_s": wait,
                            "priority_boost": wait / threshold_s})
    starved.sort(key=lambda x: -x["wait_s"])
    return {"starved": starved, "count": len(starved),
            "action": "serve oldest first or escalate; never let "
                      "new work indefinitely preempt aged work"}
