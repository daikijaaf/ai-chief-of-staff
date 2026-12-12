"""Belief graph + synthetic-backtest isolation (v1.20).

Competition import (Gemini side, judged winning on these points):

1. Belief graph. Thoughts were a ledger, not a graph: a premise,
   the evidence supporting it, and the counterargument contradicting
   it sat side by side with no typed relation. Edges now connect
   thoughts with supports / contradicts / derives_from. An edge's
   effective weight decays with a half-life unless out-of-sample
   (OOS) improvement is recorded for it: a belief link that never
   improves predictions on data it was not built from fades instead
   of hardening into doctrine. Decay is computed on read from the
   last OOS-improvement timestamp (or creation), so history is
   append-only and past states are reconstructable.

2. Synthetic isolation. Mass-produced synthetic data (millions of
   template lines) is useful for regression and coverage, but it
   must never move operational weights: synthetic outcomes teach the
   generator's distribution, not the world. Operational weight
   updates accept only operational outcomes; synthetic samples are
   scored (Brier / log-loss, time-forward split) in isolation and
   the guard refuses to apply them.
"""
from __future__ import annotations

import hashlib
import math

from . import thoughts
from .core import fmt_dt, label_decay, parse_dt, utcnow

RELATIONS = ("supports", "contradicts", "derives_from")
EDGE_HALF_LIFE_DAYS = 30.0

BELIEF_SCHEMA = """
CREATE TABLE IF NOT EXISTS belief_edges(
  id INTEGER PRIMARY KEY, from_thought_id INTEGER NOT NULL,
  to_thought_id INTEGER NOT NULL, relation TEXT NOT NULL,
  weight REAL NOT NULL DEFAULT 0.5, source TEXT NOT NULL DEFAULT 'manual',
  source_trust REAL NOT NULL DEFAULT 1.0,
  dedup_key TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS belief_edges_from
  ON belief_edges(from_thought_id, relation);
CREATE INDEX IF NOT EXISTS belief_edges_to
  ON belief_edges(to_thought_id, relation);
CREATE TABLE IF NOT EXISTS belief_edge_evaluations(
  id INTEGER PRIMARY KEY, edge_id INTEGER NOT NULL,
  oos_delta REAL NOT NULL, detail TEXT,
  source TEXT NOT NULL DEFAULT 'manual',
  dedup_key TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS belief_edge_eval_edge
  ON belief_edge_evaluations(edge_id, id);
"""


def ensure_belief_schema(register):
    thoughts.ensure_thought_schema(register)
    register.conn.executescript(BELIEF_SCHEMA)
    register.conn.commit()


def _thought_exists(register, thought_id):
    return register.conn.execute(
        "SELECT 1 FROM thoughts WHERE id=?",
        (thought_id,)).fetchone() is not None


def add_edge(register, from_thought_id, to_thought_id, relation,
             weight=0.5, source="manual", source_trust=1.0, now=None):
    """Append a typed belief edge. Idempotent per
    (from, to, relation, source): re-adding returns (id, False).
    Self-edges and unknown thoughts/relations are refused."""
    ensure_belief_schema(register)
    relation = str(relation).strip().lower()
    if relation not in RELATIONS:
        raise ValueError(f"relation must be one of {RELATIONS}")
    if from_thought_id == to_thought_id:
        raise ValueError("belief edge must not be a self-edge")
    for tid in (from_thought_id, to_thought_id):
        if not _thought_exists(register, tid):
            raise ValueError(f"no thought #{tid}")
    for name, value in (("weight", weight), ("source_trust", source_trust)):
        if not 0.0 <= float(value) <= 1.0:
            raise ValueError(f"{name} must be within 0..1")
    key = hashlib.sha256(
        f"{from_thought_id}|{to_thought_id}|{relation}|{source}"
        .encode()).hexdigest()
    row = register.conn.execute(
        "SELECT id FROM belief_edges WHERE dedup_key=?", (key,)).fetchone()
    if row:
        return row[0], False
    cur = register.conn.execute(
        "INSERT INTO belief_edges(from_thought_id,to_thought_id,relation,"
        "weight,source,source_trust,dedup_key,created_at) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (from_thought_id, to_thought_id, relation, float(weight), source,
         float(source_trust), key, fmt_dt(now or utcnow())))
    register.audit("belief-edge-add",
                   f"thought #{from_thought_id} {relation} "
                   f"thought #{to_thought_id} via {source}",
                   now, reversible=True)
    return cur.lastrowid, True


def record_edge_evaluation(register, edge_id, oos_delta, detail="",
                           source="manual", now=None):
    """Record an out-of-sample evaluation of an edge: oos_delta > 0
    means including this edge improved prediction on data not used
    to create it. Only positive deltas reset the decay clock; a
    non-improving evaluation is recorded but does not refresh."""
    ensure_belief_schema(register)
    if register.conn.execute("SELECT 1 FROM belief_edges WHERE id=?",
                             (edge_id,)).fetchone() is None:
        raise ValueError(f"no belief edge #{edge_id}")
    key = hashlib.sha256(
        f"eval:{edge_id}|{source}|{oos_delta}|{detail}".encode()
    ).hexdigest()
    row = register.conn.execute(
        "SELECT id FROM belief_edge_evaluations WHERE dedup_key=?",
        (key,)).fetchone()
    if row:
        return row[0], False
    cur = register.conn.execute(
        "INSERT INTO belief_edge_evaluations(edge_id,oos_delta,detail,"
        "source,dedup_key,created_at) VALUES(?,?,?,?,?,?)",
        (edge_id, float(oos_delta), detail, source, key,
         fmt_dt(now or utcnow())))
    register.audit("belief-edge-eval",
                   f"edge #{edge_id} oos_delta {oos_delta} via {source}",
                   now, reversible=True)
    return cur.lastrowid, True


def edge_effective_weight(register, edge_id, now=None,
                          half_life_days=EDGE_HALF_LIFE_DAYS):
    """Base weight x trust, decayed from creation or the last
    positive OOS evaluation, whichever is later. No OOS improvement
    ever recorded -> the edge fades on the half-life clock."""
    ensure_belief_schema(register)
    now = now or utcnow()
    row = register.conn.execute(
        "SELECT weight,source_trust,created_at FROM belief_edges "
        "WHERE id=?", (edge_id,)).fetchone()
    if row is None:
        raise ValueError(f"no belief edge #{edge_id}")
    anchor = parse_dt(row[2])
    last_improvement = register.conn.execute(
        "SELECT MAX(created_at) FROM belief_edge_evaluations "
        "WHERE edge_id=? AND oos_delta>0", (edge_id,)).fetchone()[0]
    improved_at = parse_dt(last_improvement) if last_improvement else None
    if improved_at is not None and (anchor is None or improved_at > anchor):
        anchor = improved_at
    age_days = ((now - anchor).total_seconds() / 86400.0
                if anchor is not None else 0.0)
    decay = label_decay(max(0.0, age_days), half_life_days)
    return {"edge_id": edge_id,
            "base": round(row[0] * row[1], 4),
            "age_days_since_anchor": round(max(0.0, age_days), 3),
            "decay": round(decay, 4),
            "oos_improved": improved_at is not None,
            "effective_weight": round(row[0] * row[1] * decay, 4)}


def belief_strength(register, thought_id, now=None):
    """Thought weight adjusted by inbound belief edges: supports add,
    contradicts subtract, derives_from inherits a share of the
    parent's strength. All edge contributions use decayed effective
    weights, clamped to [0, 1]. One hop only: deeper propagation
    would need cycle handling and is not claimed."""
    ensure_belief_schema(register)
    base = thoughts.thought_weight(register, thought_id)["weight"]
    support = contradiction = inheritance = 0.0
    for edge_id, relation, from_id in register.conn.execute(
            "SELECT id,relation,from_thought_id FROM belief_edges "
            "WHERE to_thought_id=? ORDER BY id", (thought_id,)):
        eff = edge_effective_weight(register, edge_id, now=now)[
            "effective_weight"]
        if relation == "supports":
            support += eff * thoughts.thought_weight(
                register, from_id)["weight"]
        elif relation == "contradicts":
            contradiction += eff * thoughts.thought_weight(
                register, from_id)["weight"]
        elif relation == "derives_from":
            inheritance += 0.5 * eff * thoughts.thought_weight(
                register, from_id)["weight"]
    strength = max(0.0, min(1.0, base + support - contradiction
                            + inheritance))
    return {"thought_id": thought_id, "base_weight": base,
            "support": round(support, 4),
            "contradiction": round(contradiction, 4),
            "inheritance": round(inheritance, 4),
            "strength": round(strength, 4)}


def belief_stats(register, now=None):
    """Anonymized aggregates only: edge counts by relation, OOS
    evaluation counts, decayed-weight distribution. No text."""
    ensure_belief_schema(register)
    conn = register.conn
    by_relation = dict(conn.execute(
        "SELECT relation,COUNT(*) FROM belief_edges "
        "GROUP BY relation").fetchall())
    evals = conn.execute(
        "SELECT COUNT(*),COALESCE(SUM(oos_delta>0),0) "
        "FROM belief_edge_evaluations").fetchone()
    weights = [edge_effective_weight(register, eid, now=now)[
        "effective_weight"]
        for (eid,) in conn.execute("SELECT id FROM belief_edges")]
    return {
        "edges_total": sum(by_relation.values()),
        "by_relation": {r: by_relation.get(r, 0) for r in RELATIONS},
        "oos_evaluations": evals[0],
        "oos_improvements": int(evals[1]),
        "effective_weight": {
            "mean": round(sum(weights) / len(weights), 4) if weights else 0.0,
            "min": round(min(weights), 4) if weights else 0.0,
            "max": round(max(weights), 4) if weights else 0.0},
    }


# -- synthetic-backtest isolation -------------------------------------------
SYNTHETIC_KINDS = ("synthetic", "template", "simulated", "generated")


class SyntheticIsolationError(ValueError):
    """Synthetic data attempted to move operational weights."""


def guard_operational_update(source_kind):
    """Refuse synthetic sources for operational weight updates.
    Synthetic data may be scored; it may not teach the live system."""
    kind = str(source_kind or "operational").strip().lower()
    if kind in SYNTHETIC_KINDS:
        raise SyntheticIsolationError(
            f"source_kind '{kind}' is synthetic: it cannot move "
            "operational weights; score it in isolation "
            "(brier/log-loss) instead")
    return kind


def brier_logloss(samples):
    """Proper scoring rules for probabilistic predictions.
    samples: iterable of (probability, outcome 0/1). Returns counts
    and scores; empty input scores None, never 0-as-perfect."""
    rows = [(min(1.0, max(0.0, float(p))), int(y)) for p, y in samples]
    if not rows:
        return {"n": 0, "brier": None, "log_loss": None}
    eps = 1e-15
    brier = sum((p - y) ** 2 for p, y in rows) / len(rows)
    log_loss = -sum(y * math.log(max(p, eps))
                    + (1 - y) * math.log(max(1 - p, eps))
                    for p, y in rows) / len(rows)
    return {"n": len(rows), "brier": round(brier, 4),
            "log_loss": round(log_loss, 4)}


def time_forward_evaluate(samples):
    """Score predictions time-forward: samples are
    (timestamp, probability, outcome); they are sorted by time and
    split so the scored half is strictly later than the reference
    half. Reports Brier/log-loss for both halves and whether the
    later half improved. This is the only direction synthetic or
    operational backtests may claim foresight in."""
    rows = sorted(samples, key=lambda r: str(r[0]))
    if len(rows) < 2:
        return {"n": len(rows), "reference": brier_logloss(
            [(p, y) for _, p, y in rows]), "forward": brier_logloss([]),
            "improved": None,
            "note": "need >=2 samples for a time-forward split"}
    mid = len(rows) // 2
    reference = brier_logloss([(p, y) for _, p, y in rows[:mid]])
    forward = brier_logloss([(p, y) for _, p, y in rows[mid:]])
    improved = (forward["brier"] is not None
                and reference["brier"] is not None
                and forward["brier"] < reference["brier"])
    return {"n": len(rows), "reference": reference, "forward": forward,
            "improved": improved,
            "note": "later half scored against earlier half; "
                    "hindsight splits are not foresight"}
