"""Thought-level accumulation (v1.18).

Until now the register accumulated at item/event level: what was
registered, labeled, predicted, decided. The reasoning inside those
movements -- the premise relied on, the option rejected, the evidence
cited, the counterargument that won, the uncertainty admitted -- was
only prose in logs. This module accumulates at one-thought level.

A thought is one unit of reasoning:
  premise | option | evidence | counterargument | decision | uncertainty
Each thought is append-only, carries source, source trust and
confidence, links to the item / decision / correction it belongs to,
and can later receive outcome assertions (correct / overturned /
corrected). Outcomes are also append-only; a thought's effective
weight is computed on read from its base weight and its outcomes, so
history is never rewritten and past weight states are reconstructable.

Labels follow the label-ledger conventions: append-only assertions,
one source one vote (latest per source counts), priority
human > supervisor > auto, freshness decay on read. Label kinds:
type (mirrors thought_type), domain, risk.

Weight update rule (deliberately small and bounded, like the
prediction weights): base = confidence * source_trust. Each outcome
source contributes at most one vote (its latest): correct +0.10,
corrected -0.15, overturned -0.25, scaled by that source's trust.
Effective weight is clamped to [0, 1]. A thought that kept being
corrected sinks; a thought repeatedly confirmed rises; one loud
source cannot move a weight by repetition.

Backfill decomposes records that already exist -- corrections,
decision items with their why/options/premises meta, the premise
ledger, supervisor review logs -- into thought units. It invents
nothing: every thought's text is copied from the source record, and
re-running backfill adds 0 (dedup key per source record + type).
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter

from .identity import check_write
from .core import (HUMAN_LABEL_MULTIPLIER, HUMAN_SOURCES, fmt_dt,
                   label_decay, normalize_title, parse_dt, utcnow)

THOUGHT_TYPES = ("premise", "option", "evidence", "counterargument",
                 "decision", "uncertainty")
LABEL_KINDS = ("type", "domain", "risk")
OUTCOMES = ("correct", "overturned", "corrected")
OUTCOME_DELTAS = {"correct": 0.10, "corrected": -0.15, "overturned": -0.25}

THOUGHT_SCHEMA = """
CREATE TABLE IF NOT EXISTS thoughts(
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, thought_type TEXT NOT NULL,
  text TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'auto',
  source_trust REAL NOT NULL DEFAULT 1.0,
  confidence REAL NOT NULL DEFAULT 0.5,
  item_id INTEGER, decision_id INTEGER, correction_id INTEGER,
  parent_thought_id INTEGER, dedup_key TEXT NOT NULL UNIQUE,
  meta TEXT NOT NULL DEFAULT '{}');
CREATE INDEX IF NOT EXISTS thoughts_type ON thoughts(thought_type, id);
CREATE INDEX IF NOT EXISTS thoughts_item ON thoughts(item_id, id);
CREATE TABLE IF NOT EXISTS thought_labels(
  id INTEGER PRIMARY KEY, thought_id INTEGER NOT NULL,
  label TEXT NOT NULL, label_kind TEXT NOT NULL DEFAULT 'domain',
  weight REAL NOT NULL DEFAULT 1.0, source TEXT NOT NULL DEFAULT 'auto',
  source_trust REAL NOT NULL DEFAULT 1.0,
  invalidates INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS thought_labels_thought
  ON thought_labels(thought_id, label);
CREATE TABLE IF NOT EXISTS thought_outcomes(
  id INTEGER PRIMARY KEY, thought_id INTEGER NOT NULL,
  outcome TEXT NOT NULL, detail TEXT,
  source TEXT NOT NULL DEFAULT 'auto',
  source_trust REAL NOT NULL DEFAULT 1.0,
  dedup_key TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS thought_outcomes_thought
  ON thought_outcomes(thought_id, id);
"""


GENESIS_HASH = "0" * 64


def _entry_hash(prev_hash, ts, thought_type, text, source, confidence,
                dedup_key):
    raw = "|".join([prev_hash, ts, thought_type, text, source,
                    f"{float(confidence):.6f}", dedup_key])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ensure_thought_schema(register):
    register.conn.executescript(THOUGHT_SCHEMA)
    # Hash chain (competition entry, 2026-12-12): each thought
    # commits to the previous entry's hash, so editing or deleting
    # a past thought breaks verification. Existing rows are chained
    # in id order on first migration; from then on add_thought
    # extends the chain and history edits are detectable.
    cols = {r[1] for r in register.conn.execute(
        "PRAGMA table_info(thoughts)")}
    for col in ("prev_hash", "entry_hash"):
        if col not in cols:
            register.conn.execute(
                f"ALTER TABLE thoughts ADD COLUMN {col} TEXT")
    unchained = register.conn.execute(
        "SELECT COUNT(*) FROM thoughts WHERE entry_hash IS NULL"
    ).fetchone()[0]
    if unchained:
        prev = GENESIS_HASH
        for row in register.conn.execute(
                "SELECT id,ts,thought_type,text,source,confidence,"
                "dedup_key,entry_hash FROM thoughts ORDER BY id"):
            if row[7]:
                prev = row[7]
                continue
            entry = _entry_hash(prev, row[1], row[2], row[3], row[4],
                                row[5], row[6])
            register.conn.execute(
                "UPDATE thoughts SET prev_hash=?, entry_hash=? "
                "WHERE id=?", (prev, entry, row[0]))
            prev = entry
    register.conn.commit()


def verify_thought_chain(register):
    """Recompute the hash chain. Returns ok/count and the first
    broken thought id if a past entry was edited, deleted, or
    reordered. Anonymized: ids and counts only."""
    ensure_thought_schema(register)
    prev, count = GENESIS_HASH, 0
    for row in register.conn.execute(
            "SELECT id,ts,thought_type,text,source,confidence,"
            "dedup_key,prev_hash,entry_hash FROM thoughts ORDER BY id"):
        count += 1
        expected = _entry_hash(prev, row[1], row[2], row[3], row[4],
                               row[5], row[6])
        if row[7] != prev or row[8] != expected:
            return {"ok": False, "thoughts": count,
                    "broken_at": row[0]}
        prev = row[8]
    return {"ok": True, "thoughts": count, "broken_at": None,
            "head": prev[:16]}


def _rank(source):
    s = (source or "").lower()
    if s in ("manual", "human", "owner"):
        return 3
    if s == "supervisor":
        return 2
    return 1  # auto, backfill, anything else


def _dedup_key(source_ref, thought_type, text):
    raw = f"{source_ref}|{thought_type}|{normalize_title(text)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def add_thought(register, thought_type, text, source="auto",
                source_trust=1.0, confidence=0.5, item_id=None,
                decision_id=None, correction_id=None,
                parent_thought_id=None, domain_labels=(), risk_labels=(),
                source_ref=None, meta=None, now=None, principal=None):
    """Append one thought unit. Idempotent per (source_ref, type, text):
    re-adding the same thought returns (existing_id, False)."""
    ensure_thought_schema(register)
    thought_type = str(thought_type).strip().lower()
    if thought_type not in THOUGHT_TYPES:
        raise ValueError(f"thought_type must be one of {THOUGHT_TYPES}")
    check_write(source, principal, thought_type=thought_type)
    text = str(text).strip()
    if not text:
        raise ValueError("thought text must not be empty")
    for name, value in (("source_trust", source_trust),
                        ("confidence", confidence)):
        if not 0.0 <= float(value) <= 1.0:
            raise ValueError(f"{name} must be within 0..1")
    key = _dedup_key(source_ref or source, thought_type, text)
    row = register.conn.execute(
        "SELECT id FROM thoughts WHERE dedup_key=?", (key,)).fetchone()
    if row:
        return row[0], False
    ts = fmt_dt(now or utcnow())
    last = register.conn.execute(
        "SELECT entry_hash FROM thoughts ORDER BY id DESC LIMIT 1"
    ).fetchone()
    prev_hash = last[0] if last and last[0] else GENESIS_HASH
    entry_hash = _entry_hash(prev_hash, ts, thought_type, text, source,
                             confidence, key)
    cur = register.conn.execute(
        "INSERT INTO thoughts(ts,thought_type,text,source,source_trust,"
        "confidence,item_id,decision_id,correction_id,parent_thought_id,"
        "dedup_key,meta,prev_hash,entry_hash) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (ts, thought_type, text, source,
         float(source_trust), float(confidence), item_id, decision_id,
         correction_id, parent_thought_id, key,
         json.dumps(meta or {}, ensure_ascii=False),
         prev_hash, entry_hash))
    thought_id = cur.lastrowid
    # Type/domain/risk labels as weighted assertions, same ledger
    # conventions as item labels. Source 'auto' for the derived type
    # label so a human relabeling outranks it.
    add_thought_label(register, thought_id, thought_type, "type",
                      weight=float(confidence), source="auto",
                      source_trust=float(source_trust), now=now,
                      _audit=False)
    for label in domain_labels:
        add_thought_label(register, thought_id, label, "domain",
                          weight=float(confidence), source="auto",
                          source_trust=float(source_trust), now=now,
                          _audit=False)
    for label in risk_labels:
        add_thought_label(register, thought_id, label, "risk",
                          weight=float(confidence), source="auto",
                          source_trust=float(source_trust), now=now,
                          _audit=False)
    register.audit("thought-add",
                   f"thought #{thought_id} [{thought_type}] via {source}"
                   + (f" item #{item_id}" if item_id else "")
                   + (f" correction #{correction_id}"
                      if correction_id else ""),
                   now, reversible=True)
    return thought_id, True


def add_thought_label(register, thought_id, label, label_kind="domain",
                      weight=1.0, source="auto", source_trust=1.0,
                      invalidate=False, now=None, _audit=True,
                      principal=None):
    check_write(source, principal, label=True)
    ensure_thought_schema(register)
    label = str(label).strip().lower()
    if not label:
        raise ValueError("label must not be empty")
    if label_kind not in LABEL_KINDS:
        raise ValueError(f"label_kind must be one of {LABEL_KINDS}")
    if not 0.0 <= float(weight) <= 1.0:
        raise ValueError("weight must be within 0..1")
    if not 0.0 <= float(source_trust) <= 1.0:
        raise ValueError("source_trust must be within 0..1")
    if register.conn.execute("SELECT 1 FROM thoughts WHERE id=?",
                             (thought_id,)).fetchone() is None:
        raise ValueError(f"no thought #{thought_id}")
    cur = register.conn.execute(
        "INSERT INTO thought_labels(thought_id,label,label_kind,weight,"
        "source,source_trust,invalidates,created_at) VALUES(?,?,?,?,?,?,?,?)",
        (thought_id, label, label_kind, float(weight), source,
         float(source_trust), int(bool(invalidate)),
         fmt_dt(now or utcnow())))
    if _audit:
        register.audit("thought-label-add",
                       f"thought #{thought_id} {label_kind} label "
                       f"'{label}' via {source}", now, reversible=True)
    return cur.lastrowid


def thought_label_state(register, thought_id, now=None, half_life_days=30.0):
    """Weighted label distribution for one thought, computed on read:
    one source one vote, human > supervisor > auto, freshness decay.
    Same semantics as Register.label_state for items."""
    ensure_thought_schema(register)
    now = now or utcnow()
    latest, counts = {}, {}
    for a in register.conn.execute(
            "SELECT * FROM thought_labels WHERE thought_id=? ORDER BY id",
            (thought_id,)):
        a = dict(a)
        created = parse_dt(a["created_at"])
        if created is not None and created > now:
            continue
        counts[a["label"]] = counts.get(a["label"], 0) + 1
        latest[(a["label"], a["source"])] = a
    top = {}
    for (label, source) in latest:
        top[label] = max(top.get(label, 0), _rank(source))
    scores, kinds = {}, {}
    for (label, source), a in latest.items():
        if _rank(source) < top[label]:
            continue
        created = parse_dt(a["created_at"])
        age = ((now - created).total_seconds() / 86400.0
               if created is not None else 0.0)
        effective = (a["weight"] * a["source_trust"]
                     * label_decay(age, half_life_days))
        if (source or "").lower() in HUMAN_SOURCES:
            effective *= HUMAN_LABEL_MULTIPLIER
        sign = -1.0 if a["invalidates"] else 1.0
        scores[label] = scores.get(label, 0.0) + sign * effective
        kinds[label] = a["label_kind"]
    scores = {k: v for k, v in scores.items() if v > 0}
    total = sum(scores.values())
    return {label: {"score": score, "kind": kinds[label],
                    "share": score / total if total else 0.0,
                    "assertions": counts[label]}
            for label, score in sorted(scores.items(),
                                       key=lambda kv: -kv[1])}


def record_thought_outcome(register, thought_id, outcome, detail="",
                           source="auto", source_trust=1.0, now=None, principal=None):
    """Append an outcome assertion. Idempotent per
    (thought, outcome, source, detail)."""
    check_write(source, principal)
    ensure_thought_schema(register)
    outcome = str(outcome).strip().lower()
    if outcome not in OUTCOMES:
        raise ValueError(f"outcome must be one of {OUTCOMES}")
    if not 0.0 <= float(source_trust) <= 1.0:
        raise ValueError("source_trust must be within 0..1")
    if register.conn.execute("SELECT 1 FROM thoughts WHERE id=?",
                             (thought_id,)).fetchone() is None:
        raise ValueError(f"no thought #{thought_id}")
    key = _dedup_key(f"outcome:{thought_id}:{source}", outcome, detail)
    row = register.conn.execute(
        "SELECT id FROM thought_outcomes WHERE dedup_key=?",
        (key,)).fetchone()
    if row:
        return row[0], False
    cur = register.conn.execute(
        "INSERT INTO thought_outcomes(thought_id,outcome,detail,source,"
        "source_trust,dedup_key,created_at) VALUES(?,?,?,?,?,?,?)",
        (thought_id, outcome, detail, source, float(source_trust), key,
         fmt_dt(now or utcnow())))
    register.audit("thought-outcome",
                   f"thought #{thought_id} outcome {outcome} via {source}",
                   now, reversible=True)
    return cur.lastrowid, True


def thought_weight(register, thought_id):
    """Effective weight: confidence * source_trust, adjusted by outcome
    votes (latest per source, trust-scaled), clamped to [0, 1]."""
    ensure_thought_schema(register)
    row = register.conn.execute(
        "SELECT confidence,source_trust FROM thoughts WHERE id=?",
        (thought_id,)).fetchone()
    if row is None:
        raise ValueError(f"no thought #{thought_id}")
    base = row[0] * row[1]
    latest = {}
    for o in register.conn.execute(
            "SELECT outcome,source,source_trust FROM thought_outcomes "
            "WHERE thought_id=? ORDER BY id", (thought_id,)):
        latest[o[1]] = o  # one source, one vote
    delta = sum(OUTCOME_DELTAS[o[0]] * o[2] for o in latest.values())
    return {"base": round(base, 4), "outcome_delta": round(delta, 4),
            "weight": round(max(0.0, min(1.0, base + delta)), 4),
            "outcome_votes": len(latest)}


def list_thoughts(register, thought_type=None, item_id=None,
                  correction_id=None, limit=100):
    ensure_thought_schema(register)
    sql, args = "SELECT * FROM thoughts WHERE 1=1", []
    if thought_type:
        sql += " AND thought_type=?"; args.append(thought_type)
    if item_id is not None:
        sql += " AND item_id=?"; args.append(item_id)
    if correction_id is not None:
        sql += " AND correction_id=?"; args.append(correction_id)
    sql += " ORDER BY id DESC LIMIT ?"; args.append(int(limit))
    out = []
    for r in register.conn.execute(sql, args):
        d = dict(r)
        d["weight"] = thought_weight(register, d["id"])["weight"]
        out.append(d)
    return out


def thought_stats(register):
    """Anonymized aggregates only: counts and weight distribution.
    No thought text leaves through here."""
    ensure_thought_schema(register)
    conn = register.conn
    by_type = dict(conn.execute(
        "SELECT thought_type,COUNT(*) FROM thoughts "
        "GROUP BY thought_type").fetchall())
    total = sum(by_type.values())
    weights, by_type_weights = [], {}
    for tid, ttype in conn.execute("SELECT id,thought_type FROM thoughts"):
        w = thought_weight(register, tid)["weight"]
        weights.append(w)
        by_type_weights.setdefault(ttype, []).append(w)
    buckets = Counter()
    for w in weights:
        buckets[f"{min(int(w * 10), 9) / 10:.1f}-{min(int(w * 10), 9) / 10 + 0.1:.1f}"] += 1
    label_kinds = dict(conn.execute(
        "SELECT label_kind,COUNT(*) FROM thought_labels "
        "GROUP BY label_kind").fetchall())
    top_labels = {}
    for kind in LABEL_KINDS:
        # Net of invalidations: a label invalidated on a thought does
        # not count that thought.
        top_labels[kind] = dict(conn.execute(
            "SELECT label,COUNT(*) FROM ("
            " SELECT thought_id,label,SUM(CASE WHEN invalidates "
            " THEN -weight ELSE weight END) AS net FROM thought_labels "
            " WHERE label_kind=? GROUP BY thought_id,label"
            " HAVING net>0) GROUP BY label ORDER BY 2 DESC LIMIT 10",
            (kind,)).fetchall())
    outcomes = dict(conn.execute(
        "SELECT outcome,COUNT(*) FROM thought_outcomes "
        "GROUP BY outcome").fetchall())
    linked = {
        "item": conn.execute("SELECT COUNT(*) FROM thoughts "
                             "WHERE item_id IS NOT NULL").fetchone()[0],
        "decision": conn.execute("SELECT COUNT(*) FROM thoughts "
                                 "WHERE decision_id IS NOT NULL").fetchone()[0],
        "correction": conn.execute(
            "SELECT COUNT(*) FROM thoughts "
            "WHERE correction_id IS NOT NULL").fetchone()[0],
    }
    return {
        "thoughts_total": total,
        "hash_chain": verify_thought_chain(register),
        "by_type": {t: by_type.get(t, 0) for t in THOUGHT_TYPES},
        "labels_total": sum(label_kinds.values()),
        "labels_by_kind": {k: label_kinds.get(k, 0) for k in LABEL_KINDS},
        "top_labels": top_labels,
        "outcomes": {o: outcomes.get(o, 0) for o in OUTCOMES},
        "linked": linked,
        "weight": {
            "mean": round(sum(weights) / len(weights), 4) if weights else 0.0,
            "min": round(min(weights), 4) if weights else 0.0,
            "max": round(max(weights), 4) if weights else 0.0,
            "buckets": dict(sorted(buckets.items())),
            "mean_by_type": {
                t: round(sum(v) / len(v), 4)
                for t, v in sorted(by_type_weights.items())},
        },
    }


# -- backfill: decompose existing records into thought units -----------------
_DOMAIN_KEYWORDS = (
    ("premise", ("premise", "前提")),
    ("reporting", ("report", "claim", "evidence", "報告", "主張", "証拠")),
    ("data-quality", ("missing", "due", "source_ts", "欠損", "期限", "未測定")),
    ("decision-proxy", ("proxy", "decision", "代行", "判断")),
    ("prediction", ("predict", "weight", "予測", "重み")),
    ("ingestion", ("ingest", "scan", "unread", "取り込み", "未読")),
    ("labels", ("label", "ラベル")),
)


def _domains(text):
    lowered = (text or "").lower()
    return [name for name, terms in _DOMAIN_KEYWORDS
            if any(t in lowered for t in terms)]


def _risks(text):
    from .strength import classify_correction
    # 'other' is the classifier's no-match bucket, not a risk signal;
    # labeling half the ledger 'other' would drown the real risks.
    return [r for r in classify_correction(text or "") if r != "other"]


def backfill_thoughts(register, supervisor_log_text=None,
                      premise_ledger_text=None, now=None):
    """Decompose corrections, decision items, premises, and (when
    given) supervisor-log / premise-ledger markdown into thoughts.
    Text is copied from source records; nothing is invented.
    Idempotent: a second run adds 0."""
    ensure_thought_schema(register)
    added = Counter()
    before = register.conn.execute(
        "SELECT COUNT(*) FROM thoughts").fetchone()[0]

    def put(thought_type, text, **kw):
        if not text or not str(text).strip():
            return None
        tid, created = add_thought(register, thought_type, str(text).strip(),
                                   now=now, **kw)
        if created:
            added[thought_type] += 1
        return tid

    # Corrections: each is a counterargument that won against prior
    # behavior, with outcome 'corrected' from the supervisor.
    for row in register.conn.execute(
            "SELECT id,detail,applied FROM corrections ORDER BY id"):
        cid, detail, applied = row[0], row[1], row[2]
        tid = put("counterargument", detail, source="supervisor",
                  source_trust=0.9, confidence=0.9, correction_id=cid,
                  domain_labels=_domains(detail), risk_labels=_risks(detail),
                  source_ref=f"correction:{cid}")
        if tid and applied:
            record_thought_outcome(
                register, tid, "corrected",
                detail="correction recorded as applied",
                source="supervisor", source_trust=0.9, now=now)

    # Decision items: why -> decision, options -> option,
    # premises -> premise (+ uncertainty when unmeasured is admitted),
    # outcome -> evidence.
    for row in register.conn.execute(
            "SELECT id,title,meta FROM items WHERE kind='decision' "
            "ORDER BY id"):
        item_id, title, meta = row[0], row[1], row[2]
        try:
            meta = json.loads(meta or "{}")
        except json.JSONDecodeError:
            meta = {}
        common = dict(source="backfill", source_trust=0.7, confidence=0.7,
                      item_id=item_id, decision_id=item_id)
        put("decision", meta.get("why") or title,
            domain_labels=_domains(title), source_ref=f"decision:{item_id}",
            **common)
        put("option", meta.get("options"),
            domain_labels=_domains(meta.get("options") or ""),
            source_ref=f"decision:{item_id}:options", **common)
        premises = meta.get("premises") or ""
        put("premise", premises, domain_labels=_domains(premises),
            source_ref=f"decision:{item_id}:premises", **common)
        if any(t in premises for t in ("未確認", "未測定", "unmeasured",
                                        "unconfirmed", "unknown")):
            put("uncertainty", premises, domain_labels=_domains(premises),
                risk_labels=["unmeasured"], confidence=0.6,
                source="backfill", source_trust=0.7, item_id=item_id,
                decision_id=item_id,
                source_ref=f"decision:{item_id}:uncertainty")
        put("evidence", meta.get("outcome"),
            domain_labels=_domains(meta.get("outcome") or ""),
            source_ref=f"decision:{item_id}:outcome", **common)

    # Premise ledger table: owner standing rules.
    try:
        premise_rows = register.conn.execute(
            "SELECT id,subject,rule FROM premises ORDER BY id").fetchall()
    except Exception:
        premise_rows = []
    for pid, subject, rule in premise_rows:
        put("premise", f"{subject}: {rule}", source="premise-ledger",
            source_trust=1.0, confidence=0.95,
            domain_labels=_domains(rule), source_ref=f"premise:{pid}")

    # Supervisor log markdown: bullets classified by their marker.
    if supervisor_log_text:
        section = ""
        for line in supervisor_log_text.splitlines():
            if line.startswith("## "):
                section = line[3:].strip()
                continue
            m = re.match(r"^[-*]\s+(.*\S)\s*$", line)
            if not m or not section:
                continue
            text = m.group(1)
            lowered = text.lower()
            if any(t in lowered for t in ("是正", "correction")):
                ttype = "counterargument"
            elif any(t in lowered for t in ("競争", "competition", "第二案")):
                ttype = "option"
            elif any(t in lowered for t in ("自信度", "confidence")):
                ttype = "uncertainty"
            elif any(t in lowered for t in ("褒める", "praise")):
                ttype = "evidence"
            else:
                ttype = "evidence"
            put(ttype, text, source="supervisor", source_trust=0.85,
                confidence=0.8, domain_labels=_domains(text),
                risk_labels=_risks(text),
                source_ref=f"supervisor-log:{section}")

    # Premise ledger markdown: confirmed rules -> premise, admitted
    # unknowns -> uncertainty, past premise misses -> counterargument.
    if premise_ledger_text:
        section_kind = None
        for line in premise_ledger_text.splitlines():
            if line.startswith("## "):
                head = line[3:].lower()
                if any(t in head for t in ("確定前提", "confirmed")):
                    section_kind = "premise"
                elif any(t in head for t in ("未確認", "未測定", "unknown")):
                    section_kind = "uncertainty"
                elif any(t in head for t in ("ミス", "miss", "correction")):
                    section_kind = "counterargument"
                else:
                    section_kind = None
                continue
            m = re.match(r"^[-*]\s+(.*\S)\s*$", line)
            if not m or section_kind is None:
                continue
            text = m.group(1)
            put(section_kind, text,
                source="premise-ledger" if section_kind == "premise" else "supervisor",
                source_trust=0.95 if section_kind == "premise" else 0.85,
                confidence=0.9, domain_labels=_domains(text),
                risk_labels=_risks(text),
                source_ref=f"premise-ledger:{section_kind}")

    after = register.conn.execute(
        "SELECT COUNT(*) FROM thoughts").fetchone()[0]
    return {"before": before, "after": after, "added": after - before,
            "added_by_type": dict(added)}
