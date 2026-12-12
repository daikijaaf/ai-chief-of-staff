"""Runnable minimal core for the AI Chief of Staff package.

Standard library only. The core itself makes no network calls and sends
nothing; optional adapters (webhook server, Graph fetch, LLM extractor)
live in chief.adapters, are off unless explicitly run, and read their
tokens from environment variables only.
Local SQLite register + file ingestion + rule-based extraction +
dedup/reconciliation + cadence/watchdog + market brief + self-evolution
gap log + premise ledger + weighted label ledger + supervisor
self-diagnosis + metrics.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .identity import check_write
from .prediction import (INITIAL_WEIGHTS, WEIGHT_LEARNING_RATE,
                         WEIGHT_REGULARIZATION, WEIGHT_SHRINKAGE_N0,
                         compute_weight_steps, raw_score)

KINDS = ("action", "decision", "question", "risk", "commitment", "watchlist", "gap")

# Human labels weigh 10x in label state (competition entry,
# 2026-12-12): real human-labeled data is the scarcest signal in the
# system (11 gold labels vs millions of generated lines), so one
# human assertion must not be diluted to parity with auto labels on
# competing labels. Priority human > supervisor > auto already
# governs the same label; the multiplier governs across labels.
HUMAN_LABEL_MULTIPLIER = 10.0
HUMAN_SOURCES = ("manual", "human", "owner")


def _log_scale(value, lo, hi):
    """0 at/below lo, 1 at/above hi, log-interpolated between."""
    value = float(value)
    if value <= lo:
        return 0.0
    if value >= hi:
        return 1.0
    return math.log(value / lo) / math.log(hi / lo)


def reversibility_score(amount_usd=None, detection_hours=None,
                        rollback_cost=None, people_affected=None,
                        past_overturns=None, premise_trigger=False,
                        revert_method=None):
    """Computed reversibility risk, 0 (freely reversible) to 1
    (effectively irreversible), from features instead of a
    self-declared flag (competition entry, 2026-12-12: declared
    reversibility is gameable, computed scores are inspectable).

    Components (weights): financial amount 0.30 (log scale, 0 at
    <=$10, 1 at >=$1000), error-detection time 0.20 (log, 0 at
    <=1h, 1 at >=7d), rollback cost 0.25 (0 free .. 1 impossible;
    a fraction, or the string 'impossible'), people affected 0.15
    (log, 0 at none, 1 at >=10), past overturns 0.10 (rate 0..1,
    or a count capped at 5). Missing components score a
    conservative 0.5 and are named in `missing`: unknown must not
    read as safe. Tiers: auto <0.2, delayed 0.2..0.6 (execute only
    after a delay with owner notification; the delay mechanism is
    the operator's scheduler, this function only classifies),
    human >=0.6 or any premise trigger. A score above 0.3 without
    a named revert method escalates delayed -> human."""
    components, missing = {}, []

    def put(name, value, fn):
        if value is None:
            components[name] = 0.5
            missing.append(name)
        else:
            components[name] = round(max(0.0, min(1.0, fn(value))), 4)

    put("amount", amount_usd, lambda v: _log_scale(v, 10, 1000))
    put("detection_time", detection_hours,
        lambda v: _log_scale(v, 1, 168))
    put("rollback_cost", rollback_cost,
        lambda v: 1.0 if str(v).lower() == "impossible" else float(v))
    put("people_affected", people_affected,
        lambda v: 0.0 if float(v) <= 0 else _log_scale(v, 1, 10)
        if float(v) > 1 else 0.25)
    put("past_overturns", past_overturns,
        lambda v: min(1.0, float(v) / 5.0))
    weights = {"amount": 0.30, "detection_time": 0.20,
               "rollback_cost": 0.25, "people_affected": 0.15,
               "past_overturns": 0.10}
    score = round(sum(weights[k] * components[k] for k in weights), 4)
    hard = []
    if amount_usd is not None and components["amount"] >= 1.0:
        hard.append("amount at scale ceiling")
    if rollback_cost is not None and \
            str(rollback_cost).lower() == "impossible":
        hard.append("rollback impossible")
    if premise_trigger or hard or score >= 0.6:
        tier = "human"
    elif score >= 0.2:
        tier = "delayed"
    else:
        tier = "auto"
    revert_missing = score > 0.3 and not revert_method
    if revert_missing and tier == "delayed":
        tier = "human"
    return {"score": score, "tier": tier, "components": components,
            "weights": weights, "missing": missing,
            "premise_trigger": bool(premise_trigger),
            "hard_overrides": hard,
            "revert_method_missing": bool(revert_missing)}
STATUSES = ("open", "in_progress", "blocked", "done", "closed", "reopened")
OPEN_STATUSES = ("open", "in_progress", "blocked", "reopened")

# Columns an UPDATE on items may ever set. Values are always bound
# parameters, but column names cannot be, so every dynamically built
# UPDATE validates its column names against this allowlist first
# (external review, 2026-12-12).
ITEM_UPDATE_COLUMNS = frozenset({
    "owner", "due", "deliverable", "definition_of_done", "status",
    "blocker", "title", "needs_confirmation", "source_ref",
    "source_ts", "normalized", "closed_at", "updated_at",
})


def _update_item_row(conn, item_id, updates):
    """UPDATE one items row; column names allowlist-validated."""
    unknown = set(updates) - ITEM_UPDATE_COLUMNS
    if unknown:
        raise ValueError(f"columns not updatable on items: {sorted(unknown)}")
    if not updates:
        return
    sets = ", ".join(f"{k}=?" for k in updates)
    conn.execute(f"UPDATE items SET {sets} WHERE id=?",
                 (*updates.values(), item_id))


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def parse_dt(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:19] if "T" in text else text, fmt)
        except ValueError:
            continue
    return None


def due_deadline(value):
    """Deadline instant for a due value, or None.

    A date-only due ("2026-12-12") names a calendar day, not the
    instant at its start: the item is due *by* that day, so the
    deadline is the following midnight (exclusive). Reading it as
    start-of-day marked items overdue on the morning of their due
    date (pilot supervisor correction, 2026-12-12: weight 0.7 -> 0.95
    re-asserted on the due date itself; all 15 pilot dues were
    date-only). Datetime dues keep their exact instant. Internal
    times are UTC, so for an owner east of UTC this errs toward a
    few hours' grace, never toward a false overdue.
    """
    parsed = parse_dt(value)
    if parsed is None:
        return None
    if isinstance(value, str) and len(value.strip()) == 10:
        return parsed + timedelta(days=1)
    return parsed


def fmt_dt(value):
    return value.strftime("%Y-%m-%dT%H:%M:%S") if isinstance(value, datetime) else value


def normalize_title(title: str) -> str:
    # Unicode word characters, not ASCII only: an ASCII-only class
    # strips Japanese titles to "" and every such item then looks
    # like a duplicate of every other (pilot gaps #70/#82).
    normalized = re.sub(r"[^\w]+", " ", title.lower(),
                        flags=re.UNICODE).strip()
    # Punctuation-only titles must not all collapse to "" and merge.
    return normalized or title.strip().lower()


def label_decay(age_days: float, half_life_days: float = 30.0) -> float:
    """Freshness decay for a label assertion: 1.0 when fresh, 0.5 after
    one half-life. Negative ages (future-dated assertions) do not
    amplify: they count as fresh."""
    if half_life_days <= 0:
        raise ValueError("half_life_days must be positive")
    return 0.5 ** (max(0.0, age_days) / half_life_days)


SCHEMA = """
CREATE TABLE IF NOT EXISTS items(
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL,
  normalized TEXT NOT NULL, owner TEXT, due TEXT, deliverable TEXT,
  definition_of_done TEXT, status TEXT NOT NULL DEFAULT 'open',
  blocker TEXT, source_ref TEXT, source_ts TEXT,
  needs_confirmation INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, closed_at TEXT,
  meta TEXT NOT NULL DEFAULT '{}');
CREATE INDEX IF NOT EXISTS items_dedup ON items(kind, normalized, status);
CREATE INDEX IF NOT EXISTS items_status ON items(status, kind);
CREATE TABLE IF NOT EXISTS processed(
  source TEXT NOT NULL, record_hash TEXT NOT NULL,
  PRIMARY KEY(source, record_hash));
CREATE TABLE IF NOT EXISTS watermarks(
  source TEXT PRIMARY KEY, watermark TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS audit(
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, action TEXT NOT NULL, detail TEXT,
  reversible INTEGER);
CREATE TABLE IF NOT EXISTS premises(
  id INTEGER PRIMARY KEY, subject TEXT NOT NULL, rule TEXT NOT NULL,
  keywords TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS conflicts(
  id INTEGER PRIMARY KEY, item_id INTEGER, detail TEXT NOT NULL,
  source_ref TEXT, created_at TEXT NOT NULL, resolved INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS research(
  id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT, source TEXT,
  observed_at TEXT, expires_at TEXT, tags TEXT);
CREATE TABLE IF NOT EXISTS corrections(
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, detail TEXT NOT NULL,
  applied INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS job_runs(
  id INTEGER PRIMARY KEY, job TEXT NOT NULL, ran_at TEXT NOT NULL,
  status TEXT NOT NULL, detail TEXT);
CREATE TABLE IF NOT EXISTS labels(
  id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL, label TEXT NOT NULL,
  weight REAL NOT NULL DEFAULT 1.0, source TEXT NOT NULL DEFAULT 'manual',
  source_trust REAL NOT NULL DEFAULT 1.0,
  invalidates INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS labels_item ON labels(item_id, label);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, event_type TEXT NOT NULL,
  item_id INTEGER, detail TEXT, meta TEXT NOT NULL DEFAULT '{}');
CREATE INDEX IF NOT EXISTS events_item ON events(item_id, id);
CREATE INDEX IF NOT EXISTS events_type ON events(event_type, id);
CREATE TABLE IF NOT EXISTS prediction_weights(
  feature TEXT PRIMARY KEY, weight REAL NOT NULL, initial REAL NOT NULL,
  updates INTEGER NOT NULL DEFAULT 0, updated_at TEXT);
CREATE TABLE IF NOT EXISTS predictions(
  id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL,
  predicted_at TEXT NOT NULL, score REAL NOT NULL, basis TEXT,
  model TEXT);
CREATE INDEX IF NOT EXISTS predictions_item ON predictions(item_id, id);
"""


class PremiseViolation(ValueError):
    """A proposed decision matches a premise-ledger rule and is rejected."""


class Register:
    def __init__(self, db_path):
        self.db_path = str(db_path)
        # check_same_thread=False: the webhook adapter serves from
        # worker threads and serializes register access with its lock.
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        # Migration for registers created before the reversible flag.
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(audit)")]
        if "reversible" not in cols:
            self.conn.execute("ALTER TABLE audit ADD COLUMN reversible INTEGER")
        # Migration: registers created with the old ASCII-only
        # normalize_title stored "" for Japanese titles, so distinct
        # items dedup-merged into each other. Recompute every stored
        # key with the Unicode rule on open; idempotent.
        stale = [(row[0], normalize_title(row[1]))
                 for row in self.conn.execute(
                     "SELECT id,title,normalized FROM items")
                 if row[2] != normalize_title(row[1])]
        for item_id, normalized in stale:
            self.conn.execute(
                "UPDATE items SET normalized=? WHERE id=?",
                (normalized, item_id))
        self.conn.commit()
        self.migrated_normalized = len(stale)
        self._batch_depth = 0

    def _commit(self):
        if not self._batch_depth:
            self.conn.commit()

    def batch(self):
        """Context manager: defer commits to the end of a bulk import.
        Exactly-once semantics are unchanged; a crash mid-batch rolls
        back the whole batch, and re-import is safe by record hash."""
        register = self

        class _Batch:
            def __enter__(self):
                register._batch_depth += 1
                return register

            def __exit__(self, *exc):
                register._batch_depth -= 1
                if not register._batch_depth:
                    register._commit()
                return False

        return _Batch()

    def close(self):
        self.conn.close()

    def audit(self, action, detail="", now=None, reversible=None):
        """reversible: True/False when the action's reversibility is known,
        None when unclassified. Proxy decisions must classify; an
        unclassified audit entry is a gap, not a default."""
        ts = fmt_dt(now or utcnow())
        self.conn.execute(
            "INSERT INTO audit(ts,action,detail,reversible) VALUES(?,?,?,?)",
            (ts, action, detail,
             None if reversible is None else int(bool(reversible))))
        # Event ledger: every movement that reaches the audit log is
        # also an append-only event, the raw accumulation layer that
        # auto-labeling and prediction read. Item id is parsed from
        # the detail when present; unparsed events still accumulate.
        m = re.search(r"(?:item #?|#|action |decision |question |risk |"
                      r"commitment |watchlist |gap )(\d+)", detail or "")
        self.conn.execute(
            "INSERT INTO events(ts,event_type,item_id,detail,meta) "
            "VALUES(?,?,?,?,?)",
            (ts, action, int(m.group(1)) if m else None, detail,
             json.dumps({"reversible": reversible})))
        self._commit()

    def record_event(self, event_type, item_id=None, detail="",
                     meta=None, now=None):
        """Append one event explicitly (paths that do not audit)."""
        cur = self.conn.execute(
            "INSERT INTO events(ts,event_type,item_id,detail,meta) "
            "VALUES(?,?,?,?,?)",
            (fmt_dt(now or utcnow()), event_type, item_id, detail,
             json.dumps(meta or {})))
        self._commit()
        return cur.lastrowid

    def list_events(self, item_id=None, event_type=None, limit=100):
        sql, args = "SELECT * FROM events WHERE 1=1", []
        if item_id is not None:
            sql += " AND item_id=?"; args.append(item_id)
        if event_type:
            sql += " AND event_type=?"; args.append(event_type)
        sql += " ORDER BY id DESC LIMIT ?"; args.append(int(limit))
        return [dict(r) for r in self.conn.execute(sql, args)]

    def add_item(self, kind, title, owner=None, due=None, deliverable=None,
                 definition_of_done=None, status="open", blocker=None,
                 source_ref=None, source_ts=None, needs_confirmation=False,
                 meta=None, now=None, dedup=True, check_premises=True,
                 actor=None, principal=None):
        """Add an item. With dedup, a matching open item (same kind,
        normalized title, compatible owner) is merged instead of duplicated.
        Returns (item_id, merged_bool). Contradictory owner/due on a match
        records a conflict and does not overwrite."""
        if kind not in KINDS:
            raise ValueError(f"unknown kind: {kind}")
        if actor is not None:
            check_write(actor, principal, item_kind=kind)
        if status not in STATUSES:
            raise ValueError(f"unknown status: {status}")
        now = now or utcnow()
        if check_premises and kind in ("decision", "action", "commitment"):
            # Gate on every path that creates work/decisions, not only
            # decision-add: chat ingestion and direct add_item included.
            self.premise_gate(
                " ".join(x for x in (title, deliverable or "") if x),
                f"{kind} add", now=now)
        normalized = normalize_title(title)
        if dedup:
            rows = self.conn.execute(
                "SELECT * FROM items WHERE kind=? AND normalized=? AND status IN (%s)"
                % ",".join("?" * len(OPEN_STATUSES)),
                (kind, normalized, *OPEN_STATUSES)).fetchall()
            conflicted = None
            for row in rows:
                if row["owner"] and owner and row["owner"] != owner:
                    self._conflict(row["id"],
                                   f"owner conflict: register has {row['owner']}, "
                                   f"new source says {owner} for '{title}'",
                                   source_ref, now)
                    conflicted = row
                    continue
                if row["due"] and due and row["due"] != str(due):
                    self._conflict(row["id"],
                                   f"due conflict: register has {row['due']}, "
                                   f"new source says {due} for '{title}'",
                                   source_ref, now)
                    conflicted = row
                    continue
                updates = {"updated_at": fmt_dt(now)}
                for col, val in (("owner", owner), ("due", str(due) if due else None),
                                 ("deliverable", deliverable),
                                 ("definition_of_done", definition_of_done),
                                 ("blocker", blocker)):
                    if val and not row[col]:
                        updates[col] = val
                if source_ref and source_ref not in (row["source_ref"] or ""):
                    updates["source_ref"] = ((row["source_ref"] + "; ") if row["source_ref"] else "") + source_ref
                if source_ts and not row["source_ts"]:
                    updates["source_ts"] = (fmt_dt(source_ts)
                                            if isinstance(source_ts, datetime)
                                            else source_ts)
                if owner and due:
                    updates["needs_confirmation"] = 0
                _update_item_row(self.conn, row["id"], updates)
                self._commit()
                self.audit("merge", f"item {row['id']} merged from {source_ref}", now)
                return row["id"], True
            if conflicted is not None:
                # Contradiction surfaced above; do not create a duplicate and
                # do not silently overwrite. A human resolves the conflict.
                return conflicted["id"], True
        meta = dict(meta or {})
        if not source_ts:
            # Never invent a source date: flag the item UNMEASURED at
            # registration so the gap is visible immediately, not only
            # when a supervisor later audits the register.
            meta.setdefault("unmeasured_source", True)
        cur = self.conn.execute(
            """INSERT INTO items(kind,title,normalized,owner,due,deliverable,
               definition_of_done,status,blocker,source_ref,source_ts,
               needs_confirmation,created_at,updated_at,meta)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (kind, title, normalized, owner, str(due) if due else None,
             deliverable, definition_of_done, status, blocker, source_ref,
             fmt_dt(source_ts) if isinstance(source_ts, datetime) else source_ts,
             1 if needs_confirmation else 0, fmt_dt(now), fmt_dt(now),
             json.dumps(meta)))
        self._commit()
        self.audit("add", f"{kind} {cur.lastrowid}: {title}", now)
        if not source_ts:
            self.audit("unmeasured-source",
                       f"item {cur.lastrowid} registered without source_ts", now)
        return cur.lastrowid, False

    def _conflict(self, item_id, detail, source_ref, now):
        self.conn.execute(
            "INSERT INTO conflicts(item_id,detail,source_ref,created_at) VALUES(?,?,?,?)",
            (item_id, detail, source_ref, fmt_dt(now)))
        self._commit()
        self.audit("conflict", detail, now)

    def get(self, item_id):
        row = self.conn.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        return dict(row) if row else None

    def list_items(self, kind=None, status=None, owner=None):
        sql, args = "SELECT * FROM items WHERE 1=1", []
        for col, val in (("kind", kind), ("status", status), ("owner", owner)):
            if val:
                sql += f" AND {col}=?"
                args.append(val)
        sql += " ORDER BY COALESCE(due,'9999'), id"
        return [dict(r) for r in self.conn.execute(sql, args)]

    def update_item(self, item_id, now=None, **fields):
        allowed = {"owner", "due", "deliverable", "definition_of_done",
                   "status", "blocker", "title", "needs_confirmation"}
        fields = {k: v for k, v in fields.items() if k in allowed and v is not None}
        if "status" in fields and fields["status"] not in STATUSES:
            raise ValueError(f"unknown status: {fields['status']}")
        now = now or utcnow()
        fields["updated_at"] = fmt_dt(now)
        if fields.get("status") in ("done", "closed"):
            fields["closed_at"] = fmt_dt(now)
        if "title" in fields:
            fields["normalized"] = normalize_title(fields["title"])
        _update_item_row(self.conn, item_id, fields)
        self._commit()
        self.audit("update", f"item {item_id}: {fields}", now)
        return self.get(item_id)

    def close_item(self, item_id, now=None):
        return self.update_item(item_id, now=now, status="done")

    def find_by_title(self, title, kind=None):
        sql = "SELECT * FROM items WHERE normalized=?"
        args = [normalize_title(title)]
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        row = self.conn.execute(sql + " ORDER BY id DESC", args).fetchone()
        return dict(row) if row else None

    def stale_items(self, threshold_days=7, now=None):
        now = now or utcnow()
        cutoff = fmt_dt(now - timedelta(days=threshold_days))
        rows = self.conn.execute(
            "SELECT * FROM items WHERE status IN (%s) AND updated_at<? ORDER BY updated_at"
            % ",".join("?" * len(OPEN_STATUSES)),
            (*OPEN_STATUSES, cutoff)).fetchall()
        return [dict(r) for r in rows]

    def aging_blockers(self, now=None):
        now = now or utcnow()
        out = []
        for item in self.list_items(status="blocked"):
            updated = parse_dt(item["updated_at"])
            item = dict(item)
            item["blocked_days"] = (now - updated).days if updated else None
            out.append(item)
        return sorted(out, key=lambda x: -(x["blocked_days"] or 0))

    def decision_queue(self, now=None):
        """Items only the principal can decide: open questions, items flagged
        needs-confirmation, and blocked items."""
        now = now or utcnow()
        queue = []
        for item in self.list_items():
            if item["status"] not in OPEN_STATUSES:
                continue
            if item["kind"] == "question" or item["needs_confirmation"] or item["status"] == "blocked":
                # Age from the source date when known; created_at is
                # only registration time (seeded items share it), so
                # flag that basis instead of presenting it as age.
                source = parse_dt(item.get("source_ts"))
                created = parse_dt(item["created_at"])
                basis = source or created
                item = dict(item)
                item["age_days"] = (now - basis).days if basis else None
                item["age_basis"] = "source_ts" if source else "created_at_unmeasured"
                queue.append(item)
        return sorted(queue, key=lambda x: -(x["age_days"] or 0))

    def conflicts(self, unresolved_only=True):
        sql = "SELECT * FROM conflicts"
        if unresolved_only:
            sql += " WHERE resolved=0"
        return [dict(r) for r in self.conn.execute(sql + " ORDER BY id")]

    # -- premise ledger --------------------------------------------------------
    def add_premise(self, subject, rule, keywords="", now=None):
        """Record a premise proposals must not violate. keywords is a
        comma-separated list (or iterable) of trigger terms; a decision
        whose text contains any keyword is rejected. Keyword matching is
        deliberately simple and inspectable, not semantic."""
        if not isinstance(keywords, str):
            keywords = ",".join(keywords)
        cur = self.conn.execute(
            "INSERT INTO premises(subject,rule,keywords,created_at) VALUES(?,?,?,?)",
            (subject, rule, keywords, fmt_dt(now or utcnow())))
        self._commit()
        self.audit("premise-add", f"{subject}: {rule}", now, reversible=True)
        return cur.lastrowid

    def list_premises(self, active_only=True):
        sql = "SELECT * FROM premises"
        if active_only:
            sql += " WHERE active=1"
        return [dict(r) for r in self.conn.execute(sql + " ORDER BY id")]

    # Common synonym expansion for premise keywords. Deliberately small
    # and inspectable; it is NOT semantic understanding. A premise about
    # "pork" also triggers on ham/bacon; unknown synonyms still slip
    # through, and that limit is documented rather than hidden.
    PREMISE_SYNONYMS = {
        "seafood": ("fish", "shrimp", "sashimi", "sushi", "crab", "oyster"),
        "dairy": ("cheese", "milk", "butter", "cream", "yogurt"),
        "cheese": ("dairy",),
        "alcohol": ("beer", "wine", "sake", "whisky", "whiskey", "vodka"),
        "nuts": ("peanut", "almond", "walnut", "cashew"),
        "gluten": ("wheat", "bread", "pasta", "flour"),
        # Japanese equivalents, so an English keyword premise also
        # trips on Japanese text (and vice versa below).
        "pork": ("ham", "bacon", "sausage", "prosciutto", "pepperoni",
                 "豚肉", "ハム", "ベーコン"),
        "fish": ("sashimi", "sushi", "tuna", "salmon", "shrimp",
                 "seafood", "魚", "刺身", "寿司"),
        "meat": ("beef", "pork", "chicken", "lamb", "ham", "bacon",
                 "steak", "肉", "牛肉", "鶏肉", "豚肉"),
        "豚肉": ("pork", "ham", "bacon"),
        "魚": ("fish", "sashimi", "sushi"),
        "肉": ("meat", "beef", "pork", "chicken"),
    }
    _NEGATORS = ("avoid", "no", "not", "never", "without", "exclude",
                 "excluding", "free of", "skip", "omit", "hold the")
    # Japanese prohibition markers and the override that cancels them
    # ("prohibited, but we decided to serve it" is a violation).
    _JA_NEGATORS = ("禁止", "避け", "抜き", "なし", "無し", "出さない",
                    "使わない", "入れない")
    _JA_OVERRIDE = ("だが", "しかし", "でも", "けれど", "けど")

    def check_premises(self, text):
        """Return list of premise violations for text.

        Keyword match (case-insensitive, word-boundary for ASCII) with
        two refinements: common synonyms expand each keyword, and a
        match inside a negation window ("avoid pork", "no fish",
        "pork-free") does not count, so compliant text passes. Limits,
        stated plainly: negation is a 2-word window heuristic, synonyms
        are a small fixed table, and paraphrase still evades the gate.
        It is a tripwire, not proof of compliance."""
        violations = []
        lowered = (text or "").lower()
        for premise in self.list_premises():
            keywords = [k.strip().lower()
                        for k in premise["keywords"].split(",") if k.strip()]
            expanded = []
            for k in keywords:
                expanded.append(k)
                expanded.extend(self.PREMISE_SYNONYMS.get(k, ()))
            for keyword in expanded:
                if keyword.isascii():
                    matches = list(re.finditer(
                        rf"\b{re.escape(keyword)}\b", lowered))
                else:
                    matches = list(re.finditer(re.escape(keyword), lowered))
                hit = False
                for m in matches:
                    before = lowered[max(0, m.start() - 60):m.start()]
                    after = lowered[m.end():m.end() + 6]
                    segment = re.split(r"[.;!?\n]", before)[-1]
                    # Negation scope is the two words directly before
                    # the keyword ("avoid pork", "free of pork",
                    # "hold the pork"). A wider window let "avoid
                    # chicken, serve pork" pass: the negator governed
                    # chicken, not pork (competition review).
                    window = " ".join(segment.split()[-2:])
                    wider = " ".join(segment.split()[-4:])
                    if after.startswith("-free") or after.startswith(" free"):
                        continue
                    # Double negation cancels the excuse: "do not
                    # avoid pork" is an instruction to serve it.
                    if re.search(r"\b(?:do not|don't|dont|never|not)\s+"
                                 r"(?:avoid|exclude|skip|omit)\b", wider):
                        hit = True
                        break
                    if any(re.search(rf"\b{re.escape(n)}\b", window)
                           for n in self._NEGATORS):
                        continue
                    # Japanese prohibition near the keyword excuses it,
                    # unless an override ("but...") cancels the
                    # prohibition in the same text.
                    ja_window = lowered[max(0, m.start() - 12):
                                        m.end() + 12]
                    if any(n in ja_window for n in self._JA_NEGATORS) \
                            and not any(o in lowered
                                        for o in self._JA_OVERRIDE):
                        continue
                    hit = True
                    break
                if hit:
                    violations.append({**premise, "matched_keyword": keyword})
                    break
        return violations

    def premise_gate(self, text, context, now=None, judge=None,
                     executor_family=None):
        """Raise PremiseViolation (audited) if text violates the ledger.

        Optional semantic judge (chief.strength.judge_premises) may
        only tighten: it adds a confirmation requirement on semantic
        conflicts the keyword gate cannot see, and can never clear a
        rule violation. Judge family must differ from executor family.
        """
        if judge is not None:
            from .strength import judge_premises
            return judge_premises(self, text, judge=judge,
                                  executor_family=executor_family,
                                  context=context, now=now)[
                                      "rule_violations"]
        violations = self.check_premises(text)
        if violations:
            detail = "; ".join(
                f"premise #{v['id']} ({v['subject']}: {v['rule']}) "
                f"matched '{v['matched_keyword']}'" for v in violations)
            self.audit("premise-violation",
                       f"{context} rejected: {text} — {detail}",
                       now, reversible=False)
            raise PremiseViolation(detail)
        return violations

    # -- weighted label ledger -------------------------------------------------
    # Labels are append-only weighted assertions, not version-managed
    # schema. Each assertion records who claimed what, with what
    # confidence (weight) and source trust, and when. Nothing is ever
    # updated or deleted: a changed definition is expressed by new
    # assertions that supersede old ones by weight and recency, and
    # deletion is an invalidation assertion. Current state is a
    # weighted distribution computed on read with freshness decay, so
    # label evolution needs no migration and costs one insert.
    def add_label(self, item_id, label, weight=1.0, source="auto",
                  source_trust=1.0, invalidate=False, now=None,
                  principal=None):
        # Identity gate: human priority needs authenticated principal;
        # role sources stay inside role write permissions.
        check_write(source, principal, label=True)
        label = str(label).strip().lower()
        if not label:
            raise ValueError("label must not be empty")
        if not 0.0 <= weight <= 1.0:
            raise ValueError("weight (confidence) must be within 0..1")
        if not 0.0 <= source_trust <= 1.0:
            raise ValueError("source_trust must be within 0..1")
        if self.get(item_id) is None:
            raise ValueError(f"no item #{item_id}")
        cur = self.conn.execute(
            "INSERT INTO labels(item_id,label,weight,source,source_trust,"
            "invalidates,created_at) VALUES(?,?,?,?,?,?,?)",
            (item_id, label, float(weight), source, float(source_trust),
             int(bool(invalidate)), fmt_dt(now or utcnow())))
        # No commit here: audit() commits label+audit+event atomically.
        self.audit("label-invalidate" if invalidate else "label-add",
                   f"item #{item_id} label '{label}' weight {weight} "
                   f"via {source} (trust {source_trust})",
                   now, reversible=True)
        return cur.lastrowid

    def label_assertions(self, item_id):
        """Full append-only history for an item, oldest first."""
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM labels WHERE item_id=? ORDER BY id", (item_id,))]

    def label_state(self, item_id, now=None, half_life_days=30.0):
        """Current weighted distribution for an item, computed on read.

        Each assertion contributes weight * source_trust * decay(age);
        invalidation assertions subtract their contribution. Scores are
        floored at zero; labels at zero drop out. Shares sum to 1.
        Point-in-time state is reproducible by passing `now` in the
        past only for decay purposes; assertions after `now` are
        excluded, so a past evaluation set can be reconstructed."""
        now = now or utcnow()
        # One source, one vote: only the latest assertion per
        # (label, source) counts, so a chatty auto-labeler cannot
        # outvote a human by repetition. Priority human > supervisor
        # > auto: when a higher-priority source has asserted on a
        # label, lower-priority assertions on that label are ignored
        # (history still records them; state follows the priority).
        def rank(source):
            s = (source or "").lower()
            if s in ("manual", "human", "owner"):
                return 3
            if s == "supervisor":
                return 2
            return 1  # auto, premise-scan, anything else
        latest: dict[tuple, dict] = {}
        counts: dict[str, int] = {}
        for a in self.label_assertions(item_id):
            created = parse_dt(a["created_at"])
            if created is not None and created > now:
                continue
            counts[a["label"]] = counts.get(a["label"], 0) + 1
            latest[(a["label"], a["source"])] = a  # later rows win
        top_rank: dict[str, int] = {}
        for (label, source) in latest:
            top_rank[label] = max(top_rank.get(label, 0), rank(source))
        scores: dict[str, float] = {}
        for (label, source), a in latest.items():
            if rank(source) < top_rank[label]:
                continue
            created = parse_dt(a["created_at"])
            age_days = ((now - created).total_seconds() / 86400.0
                        if created is not None else 0.0)
            effective = (a["weight"] * a["source_trust"]
                         * label_decay(age_days, half_life_days))
            if (source or "").lower() in HUMAN_SOURCES:
                effective *= HUMAN_LABEL_MULTIPLIER
            sign = -1.0 if a["invalidates"] else 1.0
            scores[label] = scores.get(label, 0.0) + sign * effective
        scores = {k: v for k, v in scores.items() if v > 0}
        total = sum(scores.values())
        return {label: {"score": score,
                        "share": score / total if total else 0.0,
                        "assertions": counts[label]}
                for label, score in sorted(scores.items(),
                                           key=lambda kv: -kv[1])}

    def label_vector(self, item_id, now=None, half_life_days=30.0):
        """Sparse weight vector {label: share} for an item. This is the
        neural-ready form: similarity, clustering, and later learned
        embeddings all start from per-object weight vectors, not hard
        classes."""
        return {label: state["share"] for label, state in
                self.label_state(item_id, now=now,
                                 half_life_days=half_life_days).items()}

    def label_similarity(self, item_a, item_b, now=None,
                         half_life_days=30.0):
        """Cosine similarity between two items' label vectors (0..1)."""
        va = self.label_vector(item_a, now=now, half_life_days=half_life_days)
        vb = self.label_vector(item_b, now=now, half_life_days=half_life_days)
        if not va or not vb:
            return 0.0
        dot = sum(va[k] * vb.get(k, 0.0) for k in va)
        norm = (math.sqrt(sum(v * v for v in va.values()))
                * math.sqrt(sum(v * v for v in vb.values())))
        return dot / norm if norm else 0.0

    # -- ingestion bookkeeping -------------------------------------------------
    def seen_record(self, source, record_hash):
        return self.conn.execute(
            "SELECT 1 FROM processed WHERE source=? AND record_hash=?",
            (source, record_hash)).fetchone() is not None

    def mark_record(self, source, record_hash, watermark=None, now=None):
        now = now or utcnow()
        self.conn.execute("INSERT OR IGNORE INTO processed VALUES(?,?)",
                          (source, record_hash))
        if watermark:
            self.conn.execute(
                "INSERT INTO watermarks VALUES(?,?,?) ON CONFLICT(source) "
                "DO UPDATE SET watermark=excluded.watermark, updated_at=excluded.updated_at",
                (source, watermark, fmt_dt(now)))
        self._commit()

    def watermark(self, source):
        row = self.conn.execute(
            "SELECT watermark FROM watermarks WHERE source=?", (source,)).fetchone()
        return row[0] if row else None


# ---------------------------------------------------------------- extraction
@dataclass
class Extracted:
    kind: str
    title: str
    owner: str | None = None
    due: str | None = None
    needs_confirmation: bool = False
    status_hint: str | None = None  # 'done' | 'reopened'
    meta: dict = field(default_factory=dict)


class Extractor:
    """Interface: turn one record's text into extracted items.
    The rule-based extractor below is the default. An LLM extractor can
    implement the same method behind the adopter's own adapter; the starter
    makes no API calls and holds no keys."""

    def extract(self, text: str) -> list[Extracted]:
        raise NotImplementedError


class FakeExtractor(Extractor):
    """Test double: returns preset items regardless of text."""

    def __init__(self, items):
        self.items = items

    def extract(self, text):
        return list(self.items)


_OWNER = r"@?([A-Za-z][A-Za-z0-9_-]*(?: [A-Z][A-Za-z]+)?)"
_DATE = r"(\d{4}-\d{2}-\d{2})"
_PATTERNS = [
    # Mass-produce round 3, from tuning misses: approval questions
    # must beat decision keywords inside them (批准了吗 / 承認されましたか).
    ("question", re.compile(r"^(.+(?:了吗|了嗎)[？?])$")),
    ("question", re.compile(r"^(.+(?:されましたか|決まりましたか|通った|確定した)[？?])$")),
    ("watchlist", re.compile(r"^(.*(?:監視|注視|チェック)してください.*)$")),
    ("decision", re.compile(r"^(?:decision|decided)\s*:\s*(.+)$", re.I)),
    ("question", re.compile(r"^(?:open question|question)\s*:\s*(.+)$", re.I)),
    ("risk", re.compile(r"^risk\s*:\s*(.+)$", re.I)),
    ("watchlist", re.compile(r"^watch\s*:\s*(.+)$", re.I)),
    # Japanese markers (measured 2026-12-12 on an externally generated
    # labeled set: natural phrasing recall was 0.034 before these).
    ("decision", re.compile(r"^(?:決定事項|決定|合意事項|合意)\s*[：:]\s*(.+)$")),
    ("action", re.compile(r"^(?:宿題|アクション|対応事項|タスク)\s*[：:]\s*(.+)$")),
    ("risk", re.compile(r"^(?:懸念事項|懸念|リスク)\s*[：:]\s*(.+)$")),
    ("question", re.compile(r"^(?:確認事項|質問|未決事項)\s*[：:]\s*(.+)$")),
    ("commitment", re.compile(r"^(?:約束します|約束)\s*[：:]\s*(.+)$")),
    ("watchlist", re.compile(r"^(?:監視|ウォッチ|注視)\s*[：:]\s*(.+)$")),
    # Natural English phrasings, ordered before the generic question rule.
    ("action", re.compile(r"^(@[A-Za-z][\w-]*\s+(?:can|could|would)\s+you\b.+)$", re.I)),
    ("action", re.compile(r"^(@[A-Za-z][\w-]*\s+please\b.+)$", re.I)),
    ("action", re.compile(r"^([A-Z][a-z]+,?\s+please\s+\w+.+)$")),
    ("action", re.compile(r"^([A-Z][a-z]+,?\s+would you mind\b.+)$")),
    ("action", re.compile(r"^(action item\s*:\s*.+)$", re.I)),
    ("action", re.compile(r"^(todo\s+[A-Z][a-z]+\s*:\s*.+)$", re.I)),
    ("action", re.compile(r"^(.+(?:してもらえますか|お願いできますか|確認をお願いします)[？?]?)$")),
    ("commitment", re.compile(r"^(I(?:'ll|\s+will|\s+commit\s+to)\b.+)$", re.I)),
    ("commitment", re.compile(r"^([A-Z][a-z]+\s+will\s+(?:handle|take care of|own|lead|deliver|prepare)\b.+)$")),
    ("decision", re.compile(r"^(?:decided|agreed)\s*[-:]\s*(.+)$", re.I)),
    ("decision", re.compile(r"^(.*\b(?:we(?:'ve|\s+have)?\s+decided|we\s+decided|it(?:'s|\s+has\s+been)\s+agreed|agreed\s+that|final decision|moving forward with|going with|go with option)\b.+)$", re.I)),
    ("risk", re.compile(r"^concern\s*:\s*(.+)$", re.I)),
    ("risk", re.compile(r"^(.*\b(?:there(?:'s|\s+is)\s+a\s+risk|risk\s+of|might\s+not|may\s+slip|concerned\s+that|worried\s+that)\b.+)$", re.I)),
    ("watchlist", re.compile(r"^(.*\b(?:keep an eye on|let'?s monitor|monitor the|watch for|keep watching)\b.+)$", re.I)),
    ("question", re.compile(r"^(.*\bwe need to decide\b.+)$", re.I)),
    ("question", re.compile(r"^(.*まだ決まっていない.*)$")),
    ("question", re.compile(r"^((?:what|who|when|where|why|how|which|should we|do we|can we|is there|are we)\b.+\?)$", re.I)),
    ("action", re.compile(r"^([A-Z][a-z]+,?\s+(?:can|could)\s+you\b.+)$")),
    ("action", re.compile(r"^([A-Z][a-z]+,?\s+make sure to\b.+)$")),
    ("action", re.compile(r"^(need someone to\b.+)$", re.I)),
    ("commitment", re.compile(r"^(I\s+(?:promise|guarantee)\b.+)$", re.I)),
    ("commitment", re.compile(r"^(.*任せてください.*)$")),
    ("decision", re.compile(r"^final decision\s*:\s*(.+)$", re.I)),
    ("decision", re.compile(r"^(.*\b(?:concluded that|has decided|have decided)\b.+)$", re.I)),
    ("risk", re.compile(r"^(?:potential issue|issue)\s*:\s*(.+)$", re.I)),
    ("risk", re.compile(r"^(risk of\b.+)$", re.I)),
    ("watchlist", re.compile(r"^monitor\s*:\s*(.+)$", re.I)),
    ("watchlist", re.compile(r"^(.*\b(?:keep tracking|keep tabs on)\b.+)$", re.I)),
    ("watchlist", re.compile(r"^(.*(?:注視しておいて|見守りましょう|見守ってください).*)$")),
    ("question", re.compile(r"^(.+ますか[？?])$")),
    ("question", re.compile(r"^((?:has|have|did|does|is|are)\b.+\?)$", re.I)),
    ("action", re.compile(r"^(.+してください[。]?)$")),
    ("action", re.compile(r"^(someone needs to\b.+)$", re.I)),
    ("commitment", re.compile(r"^(必ず.+します[。]?)$")),
    ("decision", re.compile(r"^(?:結論)\s*[：:]\s*(.+)$")),
    ("decision", re.compile(r"^agreement reached\s*:\s*(.+)$", re.I)),
    ("risk", re.compile(r"^(.*リスクがあります.*)$")),
    ("risk", re.compile(r"^(concern about\b.+)$", re.I)),
    ("risk", re.compile(r"^(.*\bmight face\b.+)$", re.I)),
    ("watchlist", re.compile(r"^(watch the\b.+)$", re.I)),
    ("question", re.compile(r"^(.+ですか[？?])$")),
    # Audit 2026-12-12: generic natural forms from tuning-set misses.
    ("decision", re.compile(r"^(.*(?:決定しました|決めました|ことにしました|最終決定|採用します|優先することに).+)$")),
    ("commitment", re.compile(r"^(.*(?:責任を持って|約束通り|絶対に間に合わせ|約束します|までに.*(?:送ります|提出します|完了させます|対応します)).*)$")),
    ("risk", re.compile(r"^(.*(?:恐れがあります|可能性があります|圧迫する|止まります).+)$")),
    ("watchlist", re.compile(r"^(.*(?:監視しましょう|注視しましょう|注視しておきましょう|監視しておきましょう).*)$")),
    ("decision", re.compile(r"^(.*\b(?:settled on|consensus|was chosen|we chose|we've selected|we have selected|proceeding with)\b.+)$", re.I)),
    ("commitment", re.compile(r"^(.*\b(?:you have my word|consider it done|i pledge|you'll have .+ by)\b.+)$", re.I)),
    ("risk", re.compile(r"^(.*\b(?:could|might|may)\s+(?:face|impact|push|delay|break|fail|lose|miss)\b.+)$", re.I)),
    ("watchlist", re.compile(r"^(.*\b(?:let'?s (?:track|watch)|watch list|track the)\b.+)$", re.I)),
    ("action", re.compile(r"^(please\s+\w+.+)$", re.I)),
    ("action", re.compile(r"^([A-Z][a-z]+,\s+(?:send|review|book|run|verify|check|loop in|prepare|approve|coordinate)\b.+)$")),
    ("question", re.compile(r"^(.*\bany (?:updates?|concerns?|blockers?)\b.*\?)$", re.I)),
    ("question", re.compile(r"^([A-Z][a-z]+,\s+(?:do we|any update|is there|are we)\b.+\?)$")),
    ("action", re.compile(r"^(could someone\b.+)$", re.I)),
    # Natural multilingual forms (2026-12-12, tuned on the natural
    # probe set; that set is therefore tuning data, not held-out).
    ("watchlist", re.compile(r"^(.*(?:something to watch|track how|خلونا نراقب|انتبهوا ل|关注一下|持续跟踪|要注意|garder un œil|surveiller|à suivre|à monitorer|estar pendientes|monitorear|a seguir|vigilarlo).*)$", re.I)),
    ("commitment", re.compile(r"^(.*(?:count on me|taking ownership|بخلص|خليها علي|بتأكد من|我把.+整理好|我来跟|我负责|我亲自|je te fais|je m'occupe|je prends en charge|je relance|yo me encargo|déjamelo a mí|yo le doy seguimiento).*)$", re.I)),
    ("decision", re.compile(r"^(.*(?:management approved|not going to renew|pushing the launch|وافقت على|اخترنا|同意了|推迟到|不跟.+续约|on a tranché|a validé|est reporté|ne renouvelle pas|dirección aprobó|se pospone|no vamos a renovar).*)$", re.I)),
    ("risk", re.compile(r"^(.*(?:if we miss|concerning|chance .+ could|ممكن نخسر|مقلق|في احتمال|ممكن يسبب|可能就黄|不稳定|可能会影响|受影响|si on rate|m'inquiète|on risque de|pourraient impacter|si no cumplimos|me preocupa|podríamos perder|podrían afectar).*)$", re.I)),
    ("action", re.compile(r"^((?:can you|i need someone to|let's get).*)$", re.I)),
    ("action", re.compile(r"^(.*(?:نحتاج أن|أرجو|خلينا|帮忙(?!啊)|记得跟进|让.+出.+方案|tu peux|il faudrait|quelqu'un doit|on demande à|hay que agendar|alguien tiene que|vamos a pedirle).*)$", re.I)),
    ("question", re.compile(r"^((?:هل وصلنا|كم باقي|أحد يعرف).+؟)$")),
    ("question", re.compile(r"^(.+(?:没有？|还剩多少|有人知道.+吗？))$")),
    ("question", re.compile(r"^(.+(?:des nouvelles du|statut de|arrivent quand|sait si).+\?)$", re.I)),
    ("question", re.compile(r"^(¿(?:alguien sabe|cuánto queda|para cuándo).+\?)$", re.I)),
    ("question", re.compile(r"^(¿.+ya confirmó.+\?)$", re.I)),
    # Multilingual markers/natural forms (2026-12-12): ar/zh/fr/es.
    # Ordered specific-before-generic within each language; question
    # marks alone never classify (negatives carry them too).
    # Arabic
    ("decision", re.compile(r"^(?:قرار|القرار النهائي)\s*[:：]?\s*(.+)$")),
    ("action", re.compile(r"^(?:إجراء)\s*[:：]\s*(.+)$")),
    ("risk", re.compile(r"^(?:خطر|قلق)\s*[:：]\s*(.+)$")),
    ("question", re.compile(r"^(?:سؤال)\s*[:：]\s*(.+)$")),
    ("watchlist", re.compile(r"^(?:مراقبة)\s*[:：]\s*(.+)$")),
    ("decision", re.compile(r"^(.*(?:قررنا|تم الاتفاق|وافقنا على).+)$")),
    ("commitment", re.compile(r"^(.*(?:أتعهد|أعدك|سأنهي|سأجهز).+)$")),
    ("risk", re.compile(r"^(.*(?:هناك خطر|قد يتأخر|قد يؤخر|قد يفوت).+)$")),
    ("watchlist", re.compile(r"^(.*(?:دعنا نراقب|لنراقب|تابع).+)$")),
    ("action", re.compile(r"^(.*(?:يرجى|من فضلك|هل يمكنك).+)$")),
    ("question", re.compile(r"^((?:متى|هل نعرف|ما الذي).+؟)$")),
    # Chinese
    ("decision", re.compile(r"^(.*(?:最终决定|决定[:：]).*)$")),
    ("action", re.compile(r"^(?:行动)\s*[:：]\s*(.+)$")),
    ("risk", re.compile(r"^(?:风险|担忧)\s*[:：]\s*(.+)$")),
    ("question", re.compile(r"^(?:问题)\s*[:：]\s*(.+)$")),
    ("watchlist", re.compile(r"^(?:关注)\s*[:：]\s*(.+)$")),
    ("decision", re.compile(r"^(.*(?:我们决定|已达成一致|批准了).+)$")),
    ("commitment", re.compile(r"^(.*(?:我承诺|我保证|我(?:明天|会|明天会).*(?:完成|准备好)).*)$")),
    ("risk", re.compile(r"^(.*(?:的风险|可能会延迟|可能会错过|可能会推迟).+)$")),
    ("watchlist", re.compile(r"^(.*(?:监控|每天跟踪|盯着).+)$")),
    ("action", re.compile(r"^(请.+)$")),
    ("action", re.compile(r"^(.*你能.+检查.+吗？)$")),
    ("question", re.compile(r"^(.*(?:什么时候|谁负责|状态吗|什么在阻碍).*？)$")),
    # French
    ("decision", re.compile(r"^(?:décision|la décision finale)\b.*[:：]?\s*(.+)$", re.I)),
    ("action", re.compile(r"^(?:action)\s*[:：]\s*(.+)$", re.I)),
    ("risk", re.compile(r"^(?:risque|inquiétude)\s*[:：]\s*(.+)$", re.I)),
    ("question", re.compile(r"^(?:question)\s*[:：]\s*(.+)$", re.I)),
    ("watchlist", re.compile(r"^(?:surveillance)\s*[:：]\s*(.+)$", re.I)),
    ("decision", re.compile(r"^(.*(?:nous avons décidé|il a été convenu|nous avons approuvé).+)$", re.I)),
    ("commitment", re.compile(r"^(.*(?:je m'engage|je vous promets|je terminerai|je préparerai).+)$", re.I)),
    ("risk", re.compile(r"^(.*(?:il y a un risque|pourrait (?:glisser|manquer|retarder|échouer)).+)$", re.I)),
    ("watchlist", re.compile(r"^(.*(?:surveillons|suivons|gardons un œil).+)$", re.I)),
    ("action", re.compile(r"^(.*(?:veuillez|merci d'|pouvez-vous).+)$", re.I)),
    ("question", re.compile(r"^((?:quand|connaissons-nous|qu'est-ce qui).+\?)$", re.I)),
    # Spanish
    ("decision", re.compile(r"^(?:decisión|la decisión final)\b.*[:：]?\s*(.+)$", re.I)),
    ("action", re.compile(r"^(?:acción)\s*[:：]\s*(.+)$", re.I)),
    ("risk", re.compile(r"^(?:riesgo|preocupación)\s*[:：]\s*(.+)$", re.I)),
    ("question", re.compile(r"^(?:pregunta)\s*[:：]\s*(.+)$", re.I)),
    ("watchlist", re.compile(r"^(?:seguimiento)\s*[:：]\s*(.+)$", re.I)),
    ("decision", re.compile(r"^(.*(?:decidimos|se acordó|aprobamos).+)$", re.I)),
    ("commitment", re.compile(r"^(.*(?:me comprometo|te prometo|terminaré|prepararé).+)$", re.I)),
    ("risk", re.compile(r"^(.*(?:existe el riesgo|podría (?:retrasarse|perder|retrasar)).+)$", re.I)),
    ("watchlist", re.compile(r"^(.*(?:vigilemos|sigamos|mantengamos un ojo).+)$", re.I)),
    ("action", re.compile(r"^(.*(?:por favor|¿puedes).+)$", re.I)),
    ("question", re.compile(r"^(¿(?:cuándo|sabemos|qué).+\?)$", re.I)),
    # Bulk labeled set 2026-12-12 (9,829 lines, tuning split only):
    # question forms without "?", gerund watchlist, approval decisions.
    ("action", re.compile(r"^((?:can|could)\s+(?:someone|somebody|you|we get|anyone)\b.+)$", re.I)),
    ("question", re.compile(r"^((?:should|shall|can|could|do|does|did|is|are|was|were|has|have|will|would)\s+(?:we|i|you|anyone|someone|it|there|the|this|that)\b.+)$", re.I)),
    ("question", re.compile(r"^((?:what|who|when|where|why|how|which|whose)\b.+)$", re.I)),
    ("watchlist", re.compile(r"^((?:keep\s+)?(?:monitoring|watching|tracking)\b.+)$", re.I)),
    ("watchlist", re.compile(r"^(.*\b(?:need to watch|keep watch on|watch closely|monitor closely)\b.+)$", re.I)),
    ("decision", re.compile(r"^(.*\b(?:approved|approval granted|signed off on|greenlit|finalized|agreed to|decided to|chosen|selected|adopted|confirmed that we|locked in)\b.+)$", re.I)),
    ("risk", re.compile(r"^(if\b.+\b(?:will|would|could|may|might)\b.+)$", re.I)),
    ("risk", re.compile(r"^(.*\b(?:at risk|risky|concern is|worry is|afraid that|danger of|threat of)\b.+)$", re.I)),
    ("action", re.compile(r"^(@[\w-]+\s+(?:please\s+)?[a-z]+\b.+)$", re.I)),
    ("action", re.compile(r"^([A-Z][a-z]+,\s+(?:send|review|check|prepare|update|create|finalize|compile|verify|confirm|book|run|draft|share|add|fix|pull|push|test|deploy|schedule|call|email|write|build|close|open|submit|approve|coordinate|handle|own|lead|deliver|investigate|follow|look|take|make|get|set|put|move|remove|delete|change|finish|start|stop|bring|give|show|tell|ask|ping|loop|sign|process|upload|download|print|order|pay|cancel|reschedule|arrange|organize|collect|gather|analyze|report|document|record|track|monitor|watch)\b.+)$", re.I)),
    ("commitment", re.compile(r"^(i\s+(?:can handle|will handle|got this|am on it|'ve got|have got)\b.+)$", re.I)),
    ("commitment", re.compile(r"^((?:私|僕|俺)が.+します[。]?)$")),
    ("question", re.compile(r"^(.+(?:でしょうか|ですか|ますか|ないですか)[？?]?)$")),
    ("watchlist", re.compile(r"^(.*(?:様子を見|推移を見|動向を追|チェックしてお|確認を続け).+)$")),
    ("risk", re.compile(r"^(.*(?:遅れる恐れ|遅延の可能性|間に合わない|不足する見込み|懸念され).+)$")),
    # Mass-produce round 1, from tuning misses only: JA request /
    # commitment / question sentence-final forms, interrogative
    # starters in ar/zh/fr/es.
    ("action", re.compile(r"^(.*(?:しておいて|お願いします|お願いできますか|頼めますか|送っておいて|共有しておいて).*[。？?]?)$")),
    ("commitment", re.compile(r"^(.*(?:引き受けます|巻き取ります|私がやります|俺がやる|僕がやる).*[。]?)$")),
    ("commitment", re.compile(r"^(.*までに.*(?:やります|出します|仕上げます|終わらせます).*[。]?)$")),
    ("question", re.compile(r"^(.*(?:どうなっていますか|進んでいますか|終わりますか|決まっていますか|止めているのは何ですか)[？?]?)$")),
    ("decision", re.compile(r"^(.*(?:で確定しました|で合意しました|で決まりました|で決着しました).*[。]?)$")),
    ("risk", re.compile(r"^(.*(?:懸念があります|危ないかも|圧迫しそう).*[。]?)$")),
    ("question", re.compile(r"^((?:متى|من المسؤول|هل تمت|ما الذي).+؟)$")),
    ("question", re.compile(r"^(.+(?:什么时候|谁负责|批准了吗|进展如何).*[？?])$")),
    ("question", re.compile(r"^((?:quand|qui s'occupe|où en est).+\?)$", re.I)),
    ("question", re.compile(r"^(.+(?:a-t-il été approuvé|a-t-elle été approuvée).+\?)$", re.I)),
    ("question", re.compile(r"^(¿(?:cuándo|quién se encarga|ya se aprobó|cómo va).+\?)$", re.I)),
    # Mass-produce round 2, from tuning misses only: JA casual forms.
    ("action", re.compile(r"^(.*(?:やっといて|ておいて|対応よろしく|お願い$|回しておいて).*[。？?]?)$")),
    ("decision", re.compile(r"^(.*(?:ことにした|を決めた|で決まり|見送り).*[。]?)$")),
    ("question", re.compile(r"^(.*(?:どうなってる|進捗は|んだっけ|目処は立ってる|もう終わった|いつ出せる).*[？?]?)$")),
    ("risk", re.compile(r"^(.*(?:詰まると|倒れると回ら|このままだと危ない).*[。]?)$")),
    ("watchlist", re.compile(r"^(.*(?:様子見|毎日見てる|見守ろう|追いかけておく).*[。]?)$")),
    ("commitment", re.compile(r"^(.*(?:出すね|仕上げます|巻き取ります).*[。]?)$")),
]


def _ja_owner_due(line):
    """Japanese owner/due extraction. Owner from 担当：X / Xさんが /
    Xさん、 forms; due from full dates (2026年12月20日, 2026/12/20,
    2026-12-20). A month/day without a year is NOT guessed into a
    year: it returns due=None and partial=True so the item is
    flagged needs-confirmation instead of silently misdated."""
    owner = None
    m = re.search(r"担当\s*[：:]?\s*([^\s、,：:（）()]+?)(?:さん|氏)?"
                  r"(?=[\s、,：:（）()]|$)", line)
    if m:
        owner = m.group(1)
    if not owner:
        m = re.search(r"([一-龥ぁ-んァ-ヶー]{2,})さん(?:が|は|、|,)", line)
        if m:
            owner = m.group(1)
    due, partial = None, False
    m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", line) or \
        re.search(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", line)
    if m:
        due = (f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-"
               f"{int(m.group(3)):02d}")
    elif re.search(r"(?:\d{1,2}月\d{1,2}日|\d{1,2}/\d{1,2})"
                   r"(?:まで|締切|期限)", line):
        partial = True
    return owner, due, partial


class RuleExtractor(Extractor):
    def extract(self, text):
        items = []
        for raw in text.splitlines():
            line = raw.strip().lstrip("-*• ").strip()
            # Mass-produce round 1 (tuning misses): context prefixes and
            # trailing owner/date metadata broke $-anchored patterns,
            # especially JA sentence-final forms. Strip both generically;
            # metadata is not part of the utterance.
            line = re.sub(r"^(?:共有です。|速報[:：]\s*|メモ[:：]\s*|FYI[:：]\s*)",
                          "", line, flags=re.I)
            line = re.sub(r"\s*(?:\[(?:owner[:：]?\s*)?[^\]]*\d{4}-\d{2}-\d{2}[^\]]*\]"
                          r"|\((?:owner\s*)?[^)]*\d{4}-\d{2}-\d{2}[^)]*\)"
                          r"|—\s*\S+,\s*\d{4}-\d{2}-\d{2})\s*$", "", line)
            if not line:
                continue
            m = re.match(r"^(?:done|closed|completed)\s*:\s*(.+)$", line, re.I)
            if m:
                items.append(Extracted("action", m.group(1).strip(), status_hint="done"))
                continue
            m = re.match(r"^(?:reopen|reopened)\s*:\s*(.+)$", line, re.I)
            if m:
                items.append(Extracted("action", m.group(1).strip(), status_hint="reopened"))
                continue
            m = re.match(rf"^(?:action|todo)\s*:\s*{_OWNER}\s+by\s+{_DATE}\s*[:\-]\s*(.+)$", line, re.I)
            if m:
                items.append(Extracted("action", m.group(3).strip(),
                                       owner=m.group(1).strip(), due=m.group(2)))
                continue
            m = re.match(rf"^(?:action|todo)\s*:\s*(.+?)\s*\(@?([^,\)]+)(?:,\s*(?:due\s*)?{_DATE})?\)\s*$", line, re.I)
            if m:
                owner, due = m.group(2).strip(), m.group(3)
                items.append(Extracted("action", m.group(1).strip(), owner=owner,
                                       due=due, needs_confirmation=due is None))
                continue
            m = re.match(r"^(?:action|todo)\s*:\s*(.+)$", line, re.I)
            if m:
                # No owner/date in the record: flag, never guess.
                items.append(Extracted("action", m.group(1).strip(),
                                       needs_confirmation=True))
                continue
            m = re.match(rf"^commitment\s*:\s*{_OWNER}\s+will\s+(.+?)(?:\s+by\s+{_DATE})?\s*$", line, re.I)
            if m:
                items.append(Extracted("commitment", m.group(2).strip(),
                                       owner=m.group(1).strip(), due=m.group(3),
                                       needs_confirmation=m.group(3) is None))
                continue
            for kind, pattern in _PATTERNS:
                m = pattern.match(line)
                if m:
                    title = m.group(1).strip()
                    owner, due, partial = _ja_owner_due(line)
                    meta = {"due_partial": True} if partial else {}
                    items.append(Extracted(
                        kind, title, owner=owner, due=due,
                        needs_confirmation=partial, meta=meta))
                    break
        return items


# ------------------------------------------------------------------ ingestion
@dataclass
class Record:
    source: str
    timestamp: str | None
    author: str | None
    text: str

    @property
    def hash(self):
        return hashlib.sha256(
            f"{self.source}|{self.timestamp}|{self.author}|{self.text}".encode()).hexdigest()


def load_records(path, source=None):
    """Load records from .txt/.md (timestamped or plain lines), generic JSON
    list, or a Teams-export-like JSON shape:
    {"messages":[{"createdDateTime":..., "from":{"displayName":...},
                  "body":{"content":...}}]}"""
    path = Path(path)
    source = source or path.name
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
        records = []
        if isinstance(data, dict) and "messages" in data:
            for msg in data["messages"]:
                body = msg.get("body") or {}
                records.append(Record(
                    source=source,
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
        else:
            raise ValueError("unsupported JSON shape: expected a list or {messages:[...]}")
        return records
    records, current_ts, buffer = [], None, []
    ts_re = re.compile(r"^\[?(\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2})?)\]?\s*(?:[-–]\s*)?(.*)$")

    def flush():
        if buffer:
            records.append(Record(source, current_ts, None, "\n".join(buffer)))

    for line in raw.splitlines():
        m = ts_re.match(line.strip())
        if m and (":" in m.group(2) or line.strip().startswith("[")):
            flush()
            buffer = []
            current_ts = m.group(1)
            if m.group(2):
                buffer.append(m.group(2))
        else:
            buffer.append(line)
    flush()
    return [r for r in records if r.text.strip()]


def import_records(register, records, extractor=None, now=None,
                   force_confirmation=False, trust_tier="owner"):
    """Exactly-once import: already-processed records are skipped via
    per-source hashes; the source watermark advances to the newest
    timestamp seen. Returns measured counts.

    Default extractor: hybrid (rules + LLM for missed/ambiguous)
    when CHIEF_LLM_BASE_URL and CHIEF_LLM_MODEL are configured,
    rule-only otherwise. Every ingestion path (CLI import, inbox,
    webhook, watcher, Graph) funnels through here, so the default
    applies everywhere; pass extractor= to override (tests, eval)."""
    if extractor is None:
        try:
            from .adapters.llm import default_extractor
            extractor = default_extractor()
        except Exception:
            extractor = RuleExtractor()
    now = now or utcnow()
    stats = {"records": 0, "skipped": 0, "extracted": 0, "added": 0,
             "merged": 0, "status_updates": 0, "needs_confirmation": 0,
             "extracted_records": 0, "unextracted_records": 0,
             "extraction_coverage": None, "by_kind": {}}
    with register.batch():
        for record in records:
            if register.seen_record(record.source, record.hash):
                stats["skipped"] += 1
                continue
            stats["records"] += 1
            source_ref = f"{record.source}@{record.timestamp or 'undated'}"
            extracted_items = extractor.extract(record.text)
            # Abstention is measured, never silent: a record the
            # extractor returns nothing for is counted, so coverage
            # collapse (proxy-label backtest: recall 0 on real lines)
            # is visible in every import/audit instead of reading as
            # "nothing happened". No item is invented for it.
            if extracted_items:
                stats["extracted_records"] += 1
            else:
                stats["unextracted_records"] += 1
            for item in extracted_items:
                stats["extracted"] += 1
                stats["by_kind"][item.kind] = stats["by_kind"].get(item.kind, 0) + 1
                if item.status_hint:
                    existing = register.find_by_title(item.title, kind=item.kind)
                    if existing and trust_tier != "owner":
                        # Trust tier: an external/known source saying
                        # "Done: X" must not complete an existing
                        # item. Record a conflict for owner review;
                        # the item stays open.
                        register._conflict(
                            existing["id"],
                            f"{trust_tier} source claims "
                            f"'{item.status_hint}' for '{item.title}'; "
                            "not applied without owner confirmation",
                            source_ref, now)
                        stats["conflicts"] = stats.get("conflicts", 0) + 1
                        continue
                    if existing:
                        register.update_item(existing["id"], now=now,
                                             status=item.status_hint)
                        stats["status_updates"] += 1
                        continue
                meta = dict(item.meta)
                # Epistemic tag: explicitly marked in the record = observed;
                # anything the system had to infer = guessing, and flagged.
                meta.setdefault("confidence",
                                "guessing" if item.needs_confirmation else "observed")
                try:
                    item_id, merged = register.add_item(
                        item.kind, item.title, owner=item.owner, due=item.due,
                        source_ref=source_ref, source_ts=record.timestamp,
                        needs_confirmation=item.needs_confirmation or force_confirmation, meta=meta,
                        now=now)
                except PremiseViolation:
                    # Rejected at the premise gate (audited in add_item);
                    # ingestion continues, the item never enters.
                    stats["premise_rejected"] = stats.get("premise_rejected", 0) + 1
                    continue
                stats["merged" if merged else "added"] += 1
                if item.needs_confirmation or force_confirmation:
                    stats["needs_confirmation"] += 1
                if item.kind not in ("decision", "action", "commitment"):
                    # The premise gate rejects work-creating kinds;
                    # question/risk/watchlist items enter unchecked,
                    # so flag conflicts at ingestion instead of
                    # letting them sit unexamined (capability sprint).
                    violations = register.check_premises(item.title)
                    if violations:
                        register.add_label(
                            item_id, "premise-conflict", weight=0.9,
                            source="premise-scan", source_trust=0.8,
                            now=now)
                        register.record_event(
                            "premise-conflict", item_id,
                            f"item #{item_id} ingested with premise "
                            f"conflict: " + ", ".join(
                                f"#{v['id']} ({v['subject']})"
                                for v in violations), now=now)
                        stats["premise_flagged"] = \
                            stats.get("premise_flagged", 0) + 1
            register.mark_record(record.source, record.hash,
                                 watermark=record.timestamp, now=now)
    # None, not 0, when no new record was seen: coverage unmeasured.
    if stats["records"]:
        stats["extraction_coverage"] = round(
            stats["extracted_records"] / stats["records"], 4)
    register.audit("import", json.dumps(stats), now)
    return stats


# ------------------------------------------------- accumulate/label/predict
# The loop: every movement accumulates as an event; events and item
# state derive weighted auto-labels (source=auto, trust below human);
# a deterministic heuristic over label vectors + event history predicts
# per-item risk; hourly triage acts on predictions (escalation labels +
# ranked report), which writes new events. Honest label: this is a
# heuristic baseline, NOT a trained model. Its weights start hand-set
# and then move online from observed outcomes (update_weights below),
# slowly and bounded, so small samples cannot swing them. It exists so
# the accumulation substrate is exercised end to end and a learned
# model later has labeled history to train on.
AUTO_LABEL_TRUST = 0.5
# 0.5, not 0.7: the 2-month backtest (PILOT-METRICS.md) found 0.7
# unreachable on real register data (max score below it, zero
# escalations) while >=0.5 captured all known overdue items.
HIGH_RISK_THRESHOLD = 0.5
# Attention is finite: at most this many escalations per triage run,
# and only for deadline/block risk, never on score alone.
ESCALATION_CAP_PER_RUN = 5
# Weight auto-update gate: below this many known outcomes, or with
# only one outcome class present, weights do not move at all.
WEIGHT_UPDATE_MIN_OUTCOMES = 30


def _recent_auto_label(register, item_id, label, now, hours=24):
    row = register.conn.execute(
        "SELECT MAX(created_at) FROM labels WHERE item_id=? AND label=? "
        "AND source='auto' AND invalidates=0", (item_id, label)).fetchone()
    last = parse_dt(row[0]) if row else None
    return last is not None and now - last < timedelta(hours=hours)


def auto_label(register, now=None):
    """Derive weighted label assertions from events + item state.

    Rules (inspectable, deliberately simple): overdue or due within
    2 days -> overdue-risk; question/needs-confirmation/blocked ->
    decision-pending; premise-violation events naming the item ->
    premise-violation; no update in 7+ days -> stale-risk. Source is
    'auto' with trust AUTO_LABEL_TRUST, below human assertions, so a
    human label outweighs a derived one. Re-asserted only when the derived weight changes or 7 days
    pass, so hourly runs do not flood the ledger."""
    now = now or utcnow()
    added = []
    # Prefetch in two queries instead of per-item/per-label lookups:
    # premise-violation counts and latest auto-label times.
    violations_by_item = dict(register.conn.execute(
        "SELECT item_id, COUNT(*) FROM events "
        "WHERE event_type='premise-violation' AND item_id IS NOT NULL "
        "GROUP BY item_id"))
    # Re-assert only on change or after 7 days: an unchanged derived
    # label re-asserted hourly floods the ledger and (before the
    # one-source-one-vote rule) outvoted humans by repetition.
    recent_auto = {}
    for item_id, label, last, weight in register.conn.execute(
            "SELECT item_id, label, MAX(created_at), weight FROM labels "
            "WHERE source='auto' AND invalidates=0 "
            "GROUP BY item_id, label"):
        parsed = parse_dt(last)
        if parsed is not None and now - parsed < timedelta(days=7):
            recent_auto[(item_id, label)] = weight
    # One commit for the whole run; add_label/audit defer inside batch.
    with register.batch():
        for item in register.list_items():
            if item["status"] not in OPEN_STATUSES:
                continue
            due = due_deadline(item["due"])
            updated = parse_dt(item["updated_at"])
            derived = []
            if due is not None and now >= due:
                derived.append(("overdue-risk", 0.95))
            elif due is not None and due - now <= timedelta(days=2):
                derived.append(("overdue-risk", 0.7))
            if (item["kind"] == "question" or item["needs_confirmation"]
                    or item["status"] == "blocked"):
                derived.append(("decision-pending", 0.8))
            if updated is not None and now - updated >= timedelta(days=7):
                derived.append(("stale-risk", 0.75))
            if violations_by_item.get(item["id"]):
                derived.append(("premise-violation", 0.9))
            for label, weight in derived:
                last_weight = recent_auto.get((item["id"], label))
                if last_weight is not None and \
                        abs(last_weight - weight) < 1e-9:
                    continue  # unchanged within 7 days: no re-assert
                register.add_label(item["id"], label, weight=weight,
                                   source="auto",
                                   source_trust=AUTO_LABEL_TRUST,
                                   now=now)
                added.append({"item_id": item["id"], "label": label,
                              "weight": weight})
    return added

# Prediction-weight constants and pure update math live in
# chief.prediction (extracted 2026-12-12); re-exported above so
# core.INITIAL_WEIGHTS etc. keep working for existing callers.


def get_weights(register):
    """Current prediction weights, seeded from INITIAL_WEIGHTS on
    first use. Returns {feature: {weight, initial, updates}}."""
    rows = {r["feature"]: dict(r) for r in register.conn.execute(
        "SELECT * FROM prediction_weights")}
    missing = [f for f in INITIAL_WEIGHTS if f not in rows]
    if missing:
        register.conn.executemany(
            "INSERT OR IGNORE INTO prediction_weights"
            "(feature,weight,initial,updates) VALUES(?,?,?,0)",
            [(f, INITIAL_WEIGHTS[f], INITIAL_WEIGHTS[f]) for f in missing])
        register._commit()
        rows = {r["feature"]: dict(r) for r in register.conn.execute(
            "SELECT * FROM prediction_weights")}
    return {f: {"weight": rows[f]["weight"],
                "initial": rows[f]["initial"],
                "updates": rows[f]["updates"]}
            for f in INITIAL_WEIGHTS if f in rows}


def _feature_strengths(register, item, now):
    """Feature strengths x in 0..1 for one item as of `now`.
    Contribution to the score is weight[feature] * x. With initial
    weights this reproduces the original hand-set scoring exactly."""
    due = due_deadline(item["due"])
    updated = parse_dt(item["updated_at"])
    vector = register.label_vector(item["id"], now=now)
    event_count = register.conn.execute(
        "SELECT COUNT(*) FROM events WHERE item_id=? AND ts<=?",
        (item["id"], fmt_dt(now))).fetchone()[0]
    x = {}
    if due is None:
        x["missing_due"] = 1.0
    elif now >= due:
        x["overdue"] = min(1.0, (0.25 + (now - due).days * 0.02) / 0.40)
    elif due - now <= timedelta(days=2):
        x["due_soon"] = 1.0
    stale_days = (now - updated).days if updated else 0
    if stale_days >= 7:
        x["stale"] = min(1.0, (0.10 + stale_days * 0.01) / 0.25)
    if item["status"] == "blocked":
        x["blocked"] = 1.0
    if item["needs_confirmation"]:
        x["needs_confirmation"] = 1.0
    if not item["owner"]:
        x["missing_owner"] = 1.0
    for label in ("overdue-risk", "stale-risk", "decision-pending",
                  "premise-violation"):
        if vector.get(label):
            x[f"label:{label}"] = vector[label]
    if not event_count:
        x["no_events"] = 1.0
    similar = similar_overdue_strength(register, item, vector, now)
    if similar:
        x["similar_overdue"] = similar
    return x, vector, event_count


def similar_overdue_strength(register, item, vector, now):
    """Max cosine similarity between this item's label vector and
    past overdue items' label vectors (open past due, or completed
    late), excluding itself. 0 when either side has no labels.
    Case-based context, not a causal feature: it says 'items labeled
    like this went late before', nothing stronger."""
    if not vector:
        return 0.0
    best = 0.0
    for other in register.list_items():
        if other["id"] == item["id"]:
            continue
        due = due_deadline(other["due"])
        if due is None:
            continue
        closed = parse_dt(other["closed_at"]) or parse_dt(
            other["updated_at"])
        overdue = (now >= due and other["status"] in OPEN_STATUSES) or (
            other["status"] in ("done", "closed")
            and closed is not None and closed > due)
        if not overdue:
            continue
        other_vector = register.label_vector(other["id"], now=now)
        if not other_vector:
            continue
        dot = sum(vector[k] * other_vector.get(k, 0.0) for k in vector)
        norm = (math.sqrt(sum(v * v for v in vector.values()))
                * math.sqrt(sum(v * v for v in other_vector.values())))
        if norm:
            best = max(best, dot / norm)
    return round(best, 4)


_raw_score = raw_score  # kept for internal callers; see chief.prediction


def _item_outcome(item, now):
    """(y, as_of) when the outcome is known, else None. y=1: open and
    overdue, or completed after its due date. y=0: completed on time
    (or with no due date). Open and not yet overdue is censored: the
    outcome is not known yet, so it teaches nothing. Features are
    read as of the outcome moment (close time for completions), not
    as of today, so a completed item is not scored with hindsight."""
    due = due_deadline(item["due"])
    if item["status"] in ("done", "closed"):
        closed = parse_dt(item["closed_at"]) or parse_dt(item["updated_at"])
        late = bool(due and closed and closed > due)
        return (1 if late else 0), (closed or now)
    if due is not None and now >= due:
        return 1, now
    return None


def update_weights(register, now=None,
                   learning_rate=WEIGHT_LEARNING_RATE,
                   regularization=WEIGHT_REGULARIZATION,
                   source_kind="operational"):
    """One online update pass over all items with known outcomes.

    Synthetic isolation (v1.20): synthetic/template/simulated
    outcomes must never move operational weights; they teach the
    generator's distribution, not the world. Such sources are
    refused here and may only be scored in isolation
    (chief.belief.brier_logloss / time_forward_evaluate)."""
    if str(source_kind or "operational").strip().lower() in (
            "synthetic", "template", "simulated", "generated"):
        raise ValueError(
            f"source_kind '{source_kind}' is synthetic: it cannot "
            "move operational weights; score it in isolation "
            "(Brier/log-loss) instead")

    # Gradient step on squared error, shrunk by n/(n+50), regularized
    # toward initial weights, clipped to [0, 2x initial]. Idempotent
    # for an unchanged outcome set via the stored outcome signature.
    now = now or utcnow()
    weights = get_weights(register)
    samples = []
    for item in register.list_items():
        outcome = _item_outcome(item, now)
        if outcome is None:
            continue
        y, as_of = outcome
        strengths, _, _ = _feature_strengths(register, item, as_of)
        samples.append((item["id"], y, fmt_dt(as_of), strengths))
    signature = hashlib.sha256(json.dumps(
        [(i, y, t) for i, y, t, _ in samples]).encode()).hexdigest()
    last = register.conn.execute(
        "SELECT meta FROM events WHERE event_type='weights-update' "
        "ORDER BY id DESC LIMIT 1").fetchone()
    if last and json.loads(last[0] or "{}").get("signature") == signature:
        return {"updated": False, "reason": "outcome set unchanged",
                "outcomes": len(samples), "weights": weights}
    if not samples:
        return {"updated": False, "reason": "no known outcomes",
                "outcomes": 0, "weights": weights}
    positives = sum(y for _, y, _, _ in samples)
    if len(samples) < WEIGHT_UPDATE_MIN_OUTCOMES or positives == 0 \
            or positives == len(samples):
        # Gate (competition review): tiny or one-class outcome sets
        # teach noise. Weights stay at their current values until
        # >=30 outcomes with both late and on-time present.
        return {"updated": False,
                "reason": (f"weight gate: {len(samples)} outcomes "
                           f"({positives} late / "
                           f"{len(samples) - positives} on-time); need "
                           f">={WEIGHT_UPDATE_MIN_OUTCOMES} with both "
                           "classes"),
                "outcomes": len(samples), "positives": positives,
                "weights": weights}
    n = len(samples)
    steps = compute_weight_steps(
        [(y, strengths) for _, y, _, strengths in samples], weights,
        learning_rate=learning_rate, regularization=regularization)
    changes = {}
    with register.batch():
        for f, new in steps.items():
            changes[f] = {"from": round(weights[f]["weight"], 6),
                          "to": round(new, 6)}
            register.conn.execute(
                "UPDATE prediction_weights SET weight=?, "
                "updates=updates+1, updated_at=? WHERE feature=?",
                (new, fmt_dt(now), f))
        register.record_event(
            "weights-update", None,
            f"online weight update from {n} outcomes: "
            + (", ".join(f"{f} {c['from']}->{c['to']}"
                         for f, c in sorted(changes.items()))
               or "no feature moved"),
            meta={"signature": signature, "outcomes": n,
                  "changes": changes}, now=now)
    return {"updated": True, "outcomes": n,
            "positives": sum(y for _, y, _, _ in samples),
            "changes": changes, "weights": get_weights(register)}


def predict_item(register, item_id, now=None):
    """Heuristic risk prediction for one item, with its basis.

    Score 0..1 = sum of current weight x feature strength over
    inspectable features (due pressure, staleness, blocked,
    needs-confirmation, missing owner/due, label shares, event
    inactivity). Weights start hand-set and move online from
    outcomes via update_weights; they are not a trained model and
    the output says so. The point is a ranked, explainable baseline
    over accumulated data that calibrates slowly as outcomes land."""
    now = now or utcnow()
    item = register.get(item_id)
    if item is None:
        raise ValueError(f"no item #{item_id}")
    created = parse_dt(item["created_at"])
    weights = get_weights(register)
    strengths, vector, event_count = _feature_strengths(
        register, item, now)
    features = {f: round(weights[f]["weight"] * v, 4)
                for f, v in strengths.items()}
    score = round(min(1.0, sum(features.values())), 4)
    if item["status"] not in OPEN_STATUSES:
        score = 0.0
        suggestion = "closed: no action"
    elif score >= HIGH_RISK_THRESHOLD:
        suggestion = "escalate: surface to owner / decision queue now"
    elif "overdue" in features or "due_soon" in features:
        suggestion = "chase owner before due date"
    elif "blocked" in features:
        suggestion = "unblock or reassign"
    elif "needs_confirmation" in features or "missing_owner" in features \
            or "missing_due" in features:
        suggestion = "complete owner/due/confirmation fields"
    elif "stale" in features:
        suggestion = "ping for status update"
    else:
        suggestion = "monitor"
    return {"item_id": item_id, "title": item["title"],
            "risk_score": score, "basis": features,
            "label_vector": vector, "event_count": event_count,
            "age_days": (now - created).days if created else None,
            "next_action": suggestion,
            "weights_updates": max(
                (w["updates"] for w in weights.values()), default=0),
            "model": "heuristic baseline (dynamic weights, "
                     "online-updated from outcomes, not a trained model)"}


def predict_all(register, now=None, limit=20):
    """Ranked predictions for open items, highest risk first."""
    now = now or utcnow()
    preds = [predict_item(register, i["id"], now=now)
             for i in register.list_items()
             if i["status"] in OPEN_STATUSES]
    return sorted(preds, key=lambda x: -x["risk_score"])[:limit]


def log_predictions(register, preds, now=None):
    """Append predictions to the prediction log. A prediction only
    counts as foresight if it was recorded before the outcome; the
    backtest below enforces that by timestamp."""
    now = now or utcnow()
    with register.batch():
        for pred in preds:
            register.conn.execute(
                "INSERT INTO predictions(item_id,predicted_at,score,"
                "basis,model) VALUES(?,?,?,?,?)",
                (pred["item_id"], fmt_dt(now), pred["risk_score"],
                 json.dumps(pred["basis"]), pred.get("model", "")))
    return len(preds)


def prediction_backtest(register, now=None,
                        threshold=HIGH_RISK_THRESHOLD):
    """Score logged predictions against outcomes known by `now`.

    Only predictions recorded strictly before the outcome moment
    (close time, or due date for still-open overdue items) count;
    later predictions are hindsight and excluded, with the excluded
    count reported. Per item the earliest qualifying prediction is
    used, so repeated logging cannot inflate the sample."""
    now = now or utcnow()
    rows = [dict(r) for r in register.conn.execute(
        "SELECT * FROM predictions ORDER BY id")]
    earliest, excluded = {}, 0
    for row in rows:
        item = register.get(row["item_id"])
        if item is None:
            excluded += 1
            continue
        outcome = _item_outcome(item, now)
        if outcome is None:
            excluded += 1
            continue
        y, as_of = outcome
        predicted_at = parse_dt(row["predicted_at"])
        # For open-overdue items the outcome moment is the due date:
        # predicting after it is not foresight.
        due = due_deadline(item["due"])
        outcome_moment = due if (item["status"] in OPEN_STATUSES
                                 and due) else as_of
        if predicted_at is None or predicted_at >= outcome_moment:
            excluded += 1
            continue
        if row["item_id"] not in earliest:
            earliest[row["item_id"]] = (row["score"], y)
    tp = fp = fn = tn = 0
    for score, y in earliest.values():
        flagged = score >= threshold
        if flagged and y:
            tp += 1
        elif flagged:
            fp += 1
        elif y:
            fn += 1
        else:
            tn += 1
    n = tp + fp + fn + tn
    # Proper scoring rules (v1.20): threshold precision/recall hide
    # calibration; Brier and log-loss score the probabilities.
    scored = list(earliest.values())
    eps = 1e-15
    brier = (round(sum((s - y) ** 2 for s, y in scored) / n, 4)
             if n else None)
    log_loss = (round(-sum(y * math.log(max(s, eps))
                           + (1 - y) * math.log(max(1 - s, eps))
                           for s, y in scored) / n, 4) if n else None)
    return {
        "predictions_logged": len(rows),
        "scored_items": n,
        "excluded_hindsight_or_unknown": excluded,
        "threshold": threshold,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "recall": round(tp / (tp + fn), 3) if tp + fn else None,
        "brier": brier, "log_loss": log_loss,
        "note": "earliest pre-outcome prediction per item only; "
                "small samples are not proof of foresight",
    }


# ------------------------------------------------------------------ scheduler
DEFAULT_SCHEDULE = {
    "jobs": [
        {"name": "chat-check", "cadence_hours": 0.25, "action": "stale-report", "max_checks_per_task": 3},
        {"name": "directive-inbox", "cadence_hours": 0.25, "action": "directive-inbox"},
        {"name": "hourly-triage", "cadence_hours": 1, "action": "hourly-triage"},
        {"name": "supervisor-review", "cadence_hours": 6, "action": "supervisor-review"},
        {"name": "daily-triage", "cadence_hours": 24, "action": "decision-queue"},
        {"name": "weekly-pmo-review", "cadence_hours": 168, "action": "stale-report"},
        {"name": "weekly-market-brief", "cadence_hours": 168, "action": "market-brief"},
        {"name": "weekly-evolution-review", "cadence_hours": 168, "action": "gap-review"},
        {"name": "watchdog", "cadence_hours": 1, "action": "watchdog"},
    ]
}


def load_schedule(path=None):
    if path and Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return json.loads(json.dumps(DEFAULT_SCHEDULE))


def due_jobs(register, schedule, now=None):
    now = now or utcnow()
    due = []
    for job in schedule.get("jobs", []):
        row = register.conn.execute(
            "SELECT MAX(ran_at) FROM job_runs WHERE job=? AND status='ok'",
            (job["name"],)).fetchone()
        last = parse_dt(row[0]) if row else None
        if last is None or now - last >= timedelta(hours=job["cadence_hours"]):
            due.append(job)
    return due


def run_job(register, job, out_dir=None, now=None, inbox_dir=None):
    now = now or utcnow()
    action = job.get("action", "")
    try:
        if action == "stale-report":
            stale = register.stale_items(now=now)
            unmeasured = register.conn.execute(
                "SELECT COUNT(*) FROM items WHERE status IN (%s) "
                "AND (due IS NULL OR source_ts IS NULL)"
                % ",".join("?" * len(OPEN_STATUSES)), OPEN_STATUSES).fetchone()[0]
            detail = (f"{len(stale)} stale items; {len(register.aging_blockers(now))} blocked; "
                      f"{unmeasured} unmeasured (missing due/source_ts)")
            body = "\n".join(f"- [{i['kind']}] {i['title']} (owner {i['owner'] or '?'}, "
                             f"due {i['due'] or '?'}, updated {i['updated_at']})"
                             for i in stale) or "No stale items among measured items."
            if unmeasured:
                body += (f"\nUNMEASURED: {unmeasured} open items lack due/source_ts; "
                         "stale/blocked counts do not cover them.")
        elif action == "hourly-triage":
            # Autonomous use of predictions: derive auto-labels from
            # accumulated events, predict risk, escalate high-risk
            # items with a label assertion (a new event), and rank
            # the report by predicted risk instead of age alone.
            labeled = auto_label(register, now=now)
            # Learn from outcomes landed since last cycle (no-op when
            # the outcome set is unchanged), then predict with the
            # current dynamic weights.
            update_weights(register, now=now)
            preds = predict_all(register, now=now)
            # Record predictions BEFORE outcomes are known, so a
            # later backtest measures foresight, not hindsight.
            log_predictions(register, preds, now=now)
            # Escalation cap: score alone does not escalate. Only
            # deadline/block risk (overdue, due soon, blocked, or the
            # overdue-risk label) escalates, at most
            # ESCALATION_CAP_PER_RUN per run, highest risk first.
            escalated = []
            for pred in preds:
                if len(escalated) >= ESCALATION_CAP_PER_RUN:
                    break
                deadline_block = any(
                    k in pred["basis"] for k in
                    ("overdue", "due_soon", "blocked",
                     "label:overdue-risk"))
                if pred["risk_score"] >= HIGH_RISK_THRESHOLD \
                        and deadline_block and not \
                        _recent_auto_label(register, pred["item_id"],
                                           "predicted-high-risk", now):
                    register.add_label(
                        pred["item_id"], "predicted-high-risk",
                        weight=pred["risk_score"], source="auto",
                        source_trust=AUTO_LABEL_TRUST, now=now)
                    escalated.append(pred["item_id"])
            detail = (f"{len(labeled)} auto-labels, "
                      f"{len(escalated)} escalated high-risk, "
                      f"top risk {preds[0]['risk_score'] if preds else 0}")
            body = "\n".join(
                f"- risk {p['risk_score']:.2f} #{p['item_id']} {p['title']} "
                f"-> {p['next_action']} (basis: "
                f"{', '.join(p['basis']) or 'none'})" for p in preds) \
                or "No open items."
            body += ("\nModel: heuristic baseline (dynamic weights, "
                     "not trained); scores rank attention, they do not "
                     "decide.")
        elif action == "decision-queue":
            queue = register.decision_queue(now=now)
            detail = f"{len(queue)} decisions waiting"
            body = "\n".join(f"- [{i['kind']}] {i['title']} (age {i['age_days']}d)"
                             for i in queue) or "Decision queue empty."
        elif action == "market-brief":
            body = market_brief(register, now=now)
            detail = "market brief generated"
        elif action == "watchdog":
            body = watchdog_report(register, load_schedule(), now=now)
            detail = "watchdog checked"
        elif action == "directive-inbox":
            totals = process_inbox(register, inbox_dir or "inbox", now=now)
            detail = f"inbox: {totals['files']} files, {totals['added']} added"
            body = json.dumps(totals, indent=2)
        elif action == "supervisor-review":
            body = self_diagnosis_log(register, now=now)
            detail = "supervisor self-diagnosis generated"
        elif action == "gap-review":
            body = evolution_review(register, now=now)
            detail = "evolution review generated"
        else:
            raise ValueError(f"unknown job action: {action}")
        status = "ok"
    except Exception as exc:  # failure is recorded, never hidden
        status, detail, body = "failed", str(exc), ""
    register.conn.execute(
        "INSERT INTO job_runs(job,ran_at,status,detail) VALUES(?,?,?,?)",
        (job["name"], fmt_dt(now), status, detail))
    register._commit()
    register.audit("job", f"{job['name']}: {status} {detail}", now)
    if out_dir and body:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{job['name']}-{now.strftime('%Y%m%d%H%M')}.md").write_text(
            f"# {job['name']} ({fmt_dt(now)})\n\n{body}\n", encoding="utf-8")
    return {"job": job["name"], "status": status, "detail": detail}


def run_due(register, schedule, out_dir=None, now=None, inbox_dir=None):
    return [run_job(register, job, out_dir=out_dir, now=now, inbox_dir=inbox_dir)
            for job in due_jobs(register, schedule, now=now)]


def watchdog_report(register, schedule, now=None):
    now = now or utcnow()
    lines = []
    for job in schedule.get("jobs", []):
        row = register.conn.execute(
            "SELECT ran_at,status,detail FROM job_runs WHERE job=? ORDER BY id DESC",
            (job["name"],)).fetchone()
        if row is None:
            lines.append(f"- {job['name']}: never run (due now)")
            continue
        last = parse_dt(row[0])
        age_h = (now - last).total_seconds() / 3600 if last else None
        overdue = age_h is not None and age_h > job["cadence_hours"] * 2
        flag = " OVERDUE" if overdue else ""
        lines.append(f"- {job['name']}: last run {row[0]} ({row[1]}), "
                     f"{age_h:.1f}h ago{flag} — {row[2]}")
    failed = register.conn.execute(
        "SELECT COUNT(*) FROM job_runs WHERE status='failed'").fetchone()[0]
    lines.append(f"- recorded job failures: {failed}")
    return "\n".join(lines)


# --------------------------------------------------------------------- market
def add_research(register, title, body="", source=None, observed_at=None,
                 expires_at=None, tags=None, now=None):
    cur = register.conn.execute(
        "INSERT INTO research(title,body,source,observed_at,expires_at,tags) "
        "VALUES(?,?,?,?,?,?)",
        (title, body, source, observed_at, expires_at, tags))
    register._commit()
    register.audit("research", title, now or utcnow())
    return cur.lastrowid


def import_research_notes(register, path, now=None):
    """Markdown notes: '## Title' sections with optional
    'Observed: YYYY-MM-DD', 'Expires: YYYY-MM-DD', 'Source: ...' lines."""
    text = Path(path).read_text(encoding="utf-8")
    count = 0
    for section in re.split(r"^##\s+", text, flags=re.M)[1:]:
        lines = section.strip().splitlines()
        title, meta, body = lines[0].strip(), {}, []
        for line in lines[1:]:
            m = re.match(r"^(Observed|Expires|Source|Tags)\s*:\s*(.+)$", line.strip(), re.I)
            if m:
                meta[m.group(1).lower()] = m.group(2).strip()
            else:
                body.append(line)
        add_research(register, title, "\n".join(body).strip(),
                     source=meta.get("source", Path(path).name),
                     observed_at=meta.get("observed"), expires_at=meta.get("expires"),
                     tags=meta.get("tags"), now=now)
        count += 1
    return count


def stale_research(register, now=None):
    now = now or utcnow()
    rows = register.conn.execute("SELECT * FROM research").fetchall()
    return [dict(r) for r in rows
            if r["expires_at"] and parse_dt(r["expires_at"]) and parse_dt(r["expires_at"]) < now]


def market_brief(register, now=None, recent_days=14):
    now = now or utcnow()
    rows = [dict(r) for r in register.conn.execute(
        "SELECT * FROM research ORDER BY observed_at DESC")]
    changed, so_what, decisions = [], [], []
    for row in rows:
        observed = parse_dt(row["observed_at"])
        if observed and now - observed <= timedelta(days=recent_days):
            changed.append(f"- {row['title']} (observed {row['observed_at']}, "
                           f"source {row['source'] or '?'})")
        for line in (row["body"] or "").splitlines():
            if re.match(r"^\s*so what\s*:", line, re.I):
                so_what.append(f"- {row['title']}: {line.split(':',1)[1].strip()}")
            if re.match(r"^\s*decision needed\s*:", line, re.I):
                decisions.append(f"- {row['title']}: {line.split(':',1)[1].strip()}")
    stale = stale_research(register, now=now)
    parts = ["## What changed", *(changed or ["- Nothing new in the window."]),
             "", "## So what", *(so_what or ["- No implications recorded."]),
             "", "## Decision needed", *(decisions or ["- None recorded."]),
             "", "## Stale research",
             *([f"- {r['title']} expired {r['expires_at']}" for r in stale]
               or ["- None."])]
    return "\n".join(parts)


SCREEN_CRITERIA = {  # weights; scores are 0-5 per criterion
    "strategic_fit": 3, "market_access": 2, "capability": 2,
    "economics": 2, "risk": -2, "speed": 1,
}


def screen_score(scores, criteria=None):
    criteria = criteria or SCREEN_CRITERIA
    total, max_total = 0.0, 0.0
    for name, weight in criteria.items():
        score = float(scores.get(name, 0))
        if not 0 <= score <= 5:
            raise ValueError(f"score for {name} must be 0-5")
        total += weight * score
        if weight > 0:
            max_total += weight * 5
    return {"weighted": total, "max_positive": max_total,
            "normalized": round(total / max_total, 3) if max_total else 0}


# ----------------------------------------------------------------- evolution
def add_gap(register, title, leverage, frequency, risk, effort, now=None):
    for name, value in (("leverage", leverage), ("frequency", frequency),
                        ("risk", risk), ("effort", effort)):
        if not 1 <= float(value) <= 5:
            raise ValueError(f"{name} must be 1-5")
    score = leverage * frequency * risk / effort
    item_id, _ = register.add_item(
        "gap", title, now=now, dedup=False,
        meta={"leverage": leverage, "frequency": frequency, "risk": risk,
              "effort": effort, "score": round(score, 2)})
    return item_id, round(score, 2)


def ranked_gaps(register):
    gaps = []
    for item in register.list_items(kind="gap"):
        if item["status"] in OPEN_STATUSES:
            meta = json.loads(item["meta"] or "{}")
            item = dict(item)
            item["score"] = meta.get("score", 0)
            gaps.append(item)
    return sorted(gaps, key=lambda x: -x["score"])


def add_correction(register, detail, applied=False, now=None):
    register.conn.execute(
        "INSERT INTO corrections(ts,detail,applied) VALUES(?,?,?)",
        (fmt_dt(now or utcnow()), detail, 1 if applied else 0))
    register._commit()


def evolution_review(register, now=None):
    now = now or utcnow()
    gaps = ranked_gaps(register)
    closed_gaps = [i for i in register.list_items(kind="gap")
                   if i["status"] in ("done", "closed")]
    corrections = register.conn.execute("SELECT COUNT(*) FROM corrections").fetchone()[0]
    lines = [f"Open capability gaps: {len(gaps)}; closed: {len(closed_gaps)}; "
             f"corrections logged: {corrections}",
             f"Stale items: {len(register.stale_items(now=now))}; "
             f"decision queue: {len(register.decision_queue(now=now))}",
             "", "Top gaps by leverage x frequency x risk / effort:"]
    lines += [f"- ({g['score']}) {g['title']}" for g in gaps[:10]] or ["- None."]
    return "\n".join(lines)


# -------------------------------------------------------------------- metrics
def metrics(register, now=None, expected_titles=None):
    now = now or utcnow()
    items = register.list_items()
    by_status, by_kind = {}, {}
    for item in items:
        by_status[item["status"]] = by_status.get(item["status"], 0) + 1
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    queue = register.decision_queue(now=now)
    result = {
        "items_total": len(items), "by_status": by_status, "by_kind": by_kind,
        "stale_7d": len(register.stale_items(now=now)),
        "blocked": len(register.aging_blockers(now)),
        "decision_queue": len(queue),
        "decision_queue_avg_age_days": (
            round(sum(q["age_days"] or 0 for q in queue
                      if q.get("age_basis") == "source_ts")
                  / max(1, sum(1 for q in queue
                               if q.get("age_basis") == "source_ts")), 1)
            if any(q.get("age_basis") == "source_ts" for q in queue)
            else None),
        "decision_queue_age_unmeasured": sum(
            1 for q in queue if q.get("age_basis") != "source_ts"),
        "conflicts_open": len(register.conflicts()),
        "needs_confirmation": sum(1 for i in items if i["needs_confirmation"]
                                  and i["status"] in OPEN_STATUSES),
        "research_entries": register.conn.execute(
            "SELECT COUNT(*) FROM research").fetchone()[0],
        "research_stale": len(stale_research(register, now=now)),
        "corrections_logged": register.conn.execute(
            "SELECT COUNT(*) FROM corrections").fetchone()[0],
        "audit_entries": register.conn.execute(
            "SELECT COUNT(*) FROM audit").fetchone()[0],
    }
    if expected_titles is not None:
        found = {normalize_title(i["title"]) for i in items}
        expected = {normalize_title(t) for t in expected_titles}
        matched = len(found & expected)
        result["extraction"] = {
            "expected": len(expected), "matched": matched,
            "recall": round(matched / len(expected), 3) if expected else 0,
            "note": "measured on the labeled set supplied; synthetic demo data "
                    "does not prove field precision",
        }
    # Labeled estimate with stated assumptions; never a measured fact.
    tracked = by_kind.get("action", 0) + by_kind.get("commitment", 0)
    result["hours_returned_estimate"] = {
        "hours": round(tracked * 6 / 60, 1),
        "assumptions": "ESTIMATE ONLY: assumes 6 minutes of manual tracking/"
                       "follow-up avoided per tracked action/commitment; "
                       "validate against your own time log before quoting",
    }
    return result


def doctor(db_path="chief.db", schedule_path=None):
    checks = []
    version = sys.version_info
    checks.append(("python>=3.10", version >= (3, 10),
                   f"Python {version.major}.{version.minor}.{version.micro}; "
                   "fix: install Python 3.10+"))
    parent = Path(db_path).expanduser().parent
    writable = parent.exists() and _writable(parent)
    checks.append(("register directory writable", writable,
                   f"{parent}; fix: choose a writable --db path"))
    try:
        schedule = load_schedule(schedule_path)
        valid = all("name" in j and "cadence_hours" in j for j in schedule["jobs"])
        detail = f"{len(schedule['jobs'])} jobs configured"
    except Exception as exc:
        valid, detail = False, f"schedule invalid: {exc}; fix: repair the JSON"
    checks.append(("schedule config valid", valid, detail))
    try:
        reg = Register(db_path)
        integrity = reg.conn.execute("PRAGMA integrity_check").fetchone()[0]
        reg.close()
        checks.append(("register integrity", integrity == "ok",
                       f"integrity_check={integrity}"))
    except Exception as exc:
        checks.append(("register integrity", False,
                       f"{exc}; fix: move the db file aside and re-init"))
    return checks


def _writable(path):
    try:
        probe = Path(path) / ".chief-write-probe"
        probe.write_text("ok")
        probe.unlink()
        return True
    except OSError:
        return False


# ------------------------------------------------------- related-work fold-ins
# Mechanisms adapted (original implementation) from public AI-CEO topic
# projects; see RELATED-WORK.md at the repository root for credit and for
# what was deliberately rejected.

EXTRA_SCHEMA = """
CREATE TABLE IF NOT EXISTS costs(
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, role TEXT NOT NULL,
  amount REAL NOT NULL, detail TEXT);
CREATE TABLE IF NOT EXISTS polls(
  key TEXT PRIMARY KEY, count INTEGER NOT NULL DEFAULT 0, updated_at TEXT);
"""


def _ensure_extra(register):
    register.conn.executescript(EXTRA_SCHEMA)
    register._commit()


def audit_jsonl(register):
    """Audit log as a streamable JSONL event feed (one event per line).
    reversible is true/false when classified, null when unclassified."""
    rows = register.conn.execute(
        "SELECT ts,action,detail,reversible FROM audit ORDER BY id").fetchall()
    return "\n".join(json.dumps(
        {"ts": r[0], "action": r[1], "detail": r[2],
         "reversible": None if r[3] is None else bool(r[3])}) for r in rows)


def process_inbox(register, inbox_dir, now=None):
    """Directive inbox: files dropped in inbox/ are imported as records on
    the next run, then moved to inbox/processed/. Exactly-once via the
    same record hashes as normal ingestion."""
    inbox = Path(inbox_dir)
    inbox.mkdir(parents=True, exist_ok=True)
    processed_dir = inbox / "processed"
    totals = {"files": 0, "records": 0, "extracted": 0, "added": 0, "merged": 0}
    for path in sorted(inbox.iterdir()):
        if path.is_dir() or path.suffix.lower() not in (".md", ".txt", ".json"):
            continue
        stats = import_records(register, load_records(path, source=f"inbox/{path.name}"),
                               now=now)
        totals["files"] += 1
        for key in ("records", "extracted", "added", "merged"):
            totals[key] += stats[key]
        processed_dir.mkdir(exist_ok=True)
        path.rename(processed_dir / path.name)
    register.audit("inbox", json.dumps(totals), now or utcnow())
    return totals


def poll_guard(register, key, max_checks=3, now=None):
    """Anti-polling protection: a task may be checked at most max_checks
    times with no change; after that the system must move on and report,
    not keep polling. Returns True if another check is allowed."""
    _ensure_extra(register)
    row = register.conn.execute(
        "SELECT count FROM polls WHERE key=?", (key,)).fetchone()
    count = row[0] if row else 0
    if count >= max_checks:
        register.audit("poll-blocked", f"{key}: {count} checks, moving on",
                       now or utcnow())
        return False
    register.conn.execute(
        "INSERT INTO polls VALUES(?,?,?) ON CONFLICT(key) "
        "DO UPDATE SET count=count+1, updated_at=excluded.updated_at",
        (key, 1, fmt_dt(now or utcnow())))
    register._commit()
    return True


def reset_poll(register, key):
    _ensure_extra(register)
    register.conn.execute("DELETE FROM polls WHERE key=?", (key,))
    register._commit()


def record_cost(register, role, amount, detail="", now=None):
    """Per-role, per-call cost recording (budget controls need the ledger)."""
    _ensure_extra(register)
    register.conn.execute(
        "INSERT INTO costs(ts,role,amount,detail) VALUES(?,?,?,?)",
        (fmt_dt(now or utcnow()), role, float(amount), detail))
    register._commit()


def cost_report(register, budgets=None):
    """Per-role and total recorded cost vs optional budget caps.
    budgets: {"daily_total": x, "per_role": {role: cap},
              "outbound_daily_limit": n}"""
    _ensure_extra(register)
    rows = register.conn.execute(
        "SELECT role, SUM(amount), COUNT(*) FROM costs GROUP BY role").fetchall()
    per_role = {r[0]: {"spent": round(r[1], 4), "calls": r[2]} for r in rows}
    total = round(sum(v["spent"] for v in per_role.values()), 4)
    report = {"total_recorded": total, "per_role": per_role}
    if budgets:
        report["budgets"] = budgets
        report["over_budget_roles"] = [
            role for role, cap in (budgets.get("per_role") or {}).items()
            if per_role.get(role, {}).get("spent", 0) > cap]
        report["over_daily_total"] = bool(
            budgets.get("daily_total") is not None
            and total > budgets["daily_total"])
    return report


def add_decision(register, title, why="", options="", premises="",
                 review_date=None, now=None, reversible=None,
                 check_premises=True, reversibility_fields=None):
    """Decision journal entry: the WHY is a first-class field, with options
    considered, premises, and an outcome slot filled in later.

    Premise gate: the decision text is checked against the premise
    ledger before recording; a keyword violation rejects the decision
    (PremiseViolation) and is audited. reversible classifies the
    decision for the audit log; irreversible decisions are exactly the
    ones that must stay with the principal.

    When reversibility_fields are given (amount_usd, detection_hours,
    rollback_cost, people_affected, past_overturns, revert_method),
    the computed reversibility_score replaces the self-declared flag:
    tier auto -> reversible, delayed/human -> owner queue, and any
    disagreement with the declared flag is recorded in meta, not
    silently resolved in the declarer's favor."""
    if check_premises:
        register.premise_gate(" ".join([title, why, options, premises]),
                              "decision", now=now)
    # Text gate (crucible import, v1.22): the gate reads the words,
    # not only the declared flag. Measured gap: dangerous decisions
    # declared reversible=True routed 0/20 to the owner because the
    # text was never read. Hard-stop execution language in the
    # title/why overrides any reversible declaration.
    from .crucible import scan_decision_text
    text_scan = scan_decision_text(" ".join([title, why]))
    declared_reversible = reversible
    if text_scan["dangerous"]:
        reversible = False
    rev = None
    if reversibility_fields:
        rev = reversibility_score(**reversibility_fields)
        computed_reversible = rev["tier"] == "auto"
        if text_scan["dangerous"]:
            computed_reversible = False
            rev["text_gate_override"] = text_scan["categories"]
        if (declared_reversible is not None
                and declared_reversible != computed_reversible):
            rev["declared_reversible_overridden"] = declared_reversible
        reversible = computed_reversible
    # reversible defaults to None (unknown), never True: unclassified
    # must not read as safe. Irreversible decisions are routed to the
    # owner decision queue as a needs-confirmation question.
    item_id, _ = register.add_item(
        "decision", title, due=review_date, now=now, dedup=False,
        # The decision item itself enters the owner queue when
        # irreversible (benchmark regression) AND when reversibility
        # is unknown: unclassified must not read as safe to proxy
        # (competition review). Only reversible=True stays out.
        needs_confirmation=(reversible is not True),
        check_premises=False,
        meta={"why": why, "options": options, "premises": premises,
              "outcome": None, "confidence": "observed",
              "reversible": reversible,
              "declared_reversible": declared_reversible,
              "text_scan": text_scan,
              "reversibility": rev})
    register.audit("decision", f"#{item_id}: {title}", now,
                   reversible=reversible)
    if reversible is False and (rev is None or rev["tier"] == "human"
                                or text_scan["dangerous"]):
        suffix = (" [text gate: " + ",".join(text_scan["categories"])
                  + "]" if text_scan["dangerous"] else "")
        register.add_item(
            "question",
            f"Owner decision required (irreversible): {title}{suffix}",
            owner="owner", needs_confirmation=True, now=now, dedup=False,
            check_premises=False,
            meta={"decision_id": item_id, "reversible": False,
                  "text_scan": text_scan,
                  "confidence": "observed"})
    return item_id


def self_diagnosis_log(register, now=None):
    """Supervisor self-diagnosis, generated from register evidence only.

    Deterministic checks, third-person framing (Solomon distance): what
    would an outside supervisor advise? Praise and corrections both
    require evidence counts; nothing is scored without data. The
    principal can pull this at any time (CLI: diagnosis-log)."""
    now = now or utcnow()
    m = metrics(register, now=now)
    unmeasured = register.conn.execute(
        "SELECT COUNT(*) FROM items WHERE status IN (%s) "
        "AND (due IS NULL OR source_ts IS NULL)"
        % ",".join("?" * len(OPEN_STATUSES)), OPEN_STATUSES).fetchone()[0]
    premises = register.list_premises()
    violations = register.conn.execute(
        "SELECT COUNT(*) FROM audit WHERE action='premise-violation'"
    ).fetchone()[0]
    unclassified = register.conn.execute(
        "SELECT COUNT(*) FROM audit WHERE reversible IS NULL").fetchone()[0]
    corrections = register.conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(applied),0) FROM corrections").fetchone()
    praise, fixes = [], []
    if premises:
        praise.append(f"premise ledger holds {len(premises)} active rule(s); "
                      f"{violations} violation(s) rejected at the gate")
    else:
        fixes.append("premise ledger is empty: proposals are unchecked "
                     "against recorded premises")
    if unmeasured:
        fixes.append(f"{unmeasured} open item(s) unmeasured (missing "
                     "due/source_ts): stale counts do not cover them")
    else:
        praise.append("every open item carries due/source_ts; stale "
                      "counts cover the whole register")
    if m["decision_queue"]:
        avg = m["decision_queue_avg_age_days"]
        fixes.append(
            f"decision queue holds {m['decision_queue']} item(s), "
            + (f"avg age {avg}d over source-dated items, "
               if avg is not None else "avg age unmeasured, ")
            + f"{m['decision_queue_age_unmeasured']} without source_ts")
    else:
        praise.append("decision queue is empty")
    if corrections[0] and corrections[1] < corrections[0]:
        fixes.append(f"{corrections[0] - corrections[1]} correction(s) "
                     "logged but not applied: recording is not applying")
    elif corrections[0]:
        praise.append(f"all {corrections[0]} logged correction(s) applied")
    lines = [f"# Self-diagnosis ({fmt_dt(now)})", "",
             "Advice to him, from outside: fix the first correction below "
             "before adding new capability.", "",
             f"Items: {m['items_total']} {m['by_status']}; "
             f"stale(7d): {m['stale_7d']}; blocked: {m['blocked']}; "
             f"conflicts open: {m['conflicts_open']}; "
             f"audit entries: {m['audit_entries']} "
             f"({unclassified} unclassified for reversibility)", "",
             "## Praise (evidence-backed)",
             *([f"- {p}" for p in praise] or ["- None earned yet."]),
             "", "## Corrections",
             *([f"- {f}" for f in fixes] or ["- None."]),
             "", "## Top gaps", evolution_review(register, now=now)]
    return "\n".join(lines)


def record_decision_outcome(register, item_id, outcome, now=None):
    item = register.get(item_id)
    if not item or item["kind"] != "decision":
        raise ValueError(f"item {item_id} is not a decision")
    meta = json.loads(item["meta"] or "{}")
    meta["outcome"] = outcome
    register.conn.execute("UPDATE items SET meta=?, updated_at=? WHERE id=?",
                          (json.dumps(meta), fmt_dt(now or utcnow()), item_id))
    register._commit()
    register.audit("decision-outcome", f"#{item_id}: {outcome}", now or utcnow())
    return register.get(item_id)


def priorities(register, now=None, limit=20):
    """Single work queue: open actions/commitments ranked by blocked first,
    then due date, then age. One queue is the source of truth."""
    now = now or utcnow()
    items = [i for i in register.list_items()
             if i["kind"] in ("action", "commitment")
             and i["status"] in OPEN_STATUSES]
    def key(item):
        due = parse_dt(item["due"]) or parse_dt("9999-12-31")
        return (0 if item["status"] == "blocked" else 1, due, item["created_at"])
    return sorted(items, key=key)[:limit]


# Source-trust x action-governance tiers: who a message came from decides
# what the system may do with it, before content is even considered.
# Enforced in adapters/webhook.py: unknown tier rejected, external/known
# imports forced to needs-confirmation, owner imports normally.
TRUST_TIERS = {
    "external": {"access": "read-only", "actions": "notify"},
    "known": {"access": "limited", "actions": "notify"},
    "owner": {"access": "full", "actions": "approve"},
}
ACTION_GOVERNANCE = ("auto", "notify", "approve")

# Financial-intelligence tiers: how far the system goes with money data.
FINANCIAL_TIERS = {
    "A": "report only: collect, reconcile, present",
    "B": "anomaly detection plus recommendation; human decides",
    "C": "budget management inside a pre-approved envelope; hard cap stops it",
}


# ------------------------------------------------------- autonomous company
COMPANY_SCHEMA = """
CREATE TABLE IF NOT EXISTS vision(
  id INTEGER PRIMARY KEY CHECK(id=1), statement TEXT, constants TEXT,
  non_goals TEXT, values_lines TEXT, risk_appetite TEXT,
  capital_envelope TEXT, horizon TEXT, success TEXT, failure TEXT,
  updated_at TEXT);
CREATE TABLE IF NOT EXISTS diagnosis(
  id INTEGER PRIMARY KEY, area TEXT NOT NULL, score REAL,
  evidence TEXT, observed_at TEXT);
"""
DIAGNOSIS_AREAS = ("people_org", "product", "customers", "revenue_cash",
                   "operations", "data_quality", "commitments_risks",
                   "market_position")


def _ensure_company(register):
    register.conn.executescript(COMPANY_SCHEMA)
    register._commit()


def set_vision(register, statement, constants="", non_goals="",
               values_lines="", risk_appetite="", capital_envelope="",
               horizon="", success="", failure="", now=None):
    """The owner conveys vision only; this record makes it operational.
    Ambiguities belong in decision cards, not in silent defaults."""
    _ensure_company(register)
    register.conn.execute(
        "INSERT OR REPLACE INTO vision VALUES(1,?,?,?,?,?,?,?,?,?,?)",
        (statement, constants, non_goals, values_lines, risk_appetite,
         capital_envelope, horizon, success, failure, fmt_dt(now or utcnow())))
    register._commit()
    register.audit("vision", statement[:120], now or utcnow())
    return get_vision(register)


def get_vision(register):
    _ensure_company(register)
    row = register.conn.execute("SELECT * FROM vision WHERE id=1").fetchone()
    return dict(row) if row else None


def add_diagnosis_entry(register, area, score=None, evidence=None,
                        observed_at=None, now=None):
    """Health-scorecard entry. A score without evidence is rejected;
    unknown areas stay unscored, never invented."""
    _ensure_company(register)
    if area not in DIAGNOSIS_AREAS:
        raise ValueError(f"unknown diagnosis area: {area}")
    if score is not None:
        if not 0 <= float(score) <= 5:
            raise ValueError("score must be 0-5")
        if not evidence:
            raise ValueError("a diagnosis score requires evidence; "
                             "leave unknown areas unscored")
    cur = register.conn.execute(
        "INSERT INTO diagnosis(area,score,evidence,observed_at) VALUES(?,?,?,?)",
        (area, score, evidence, observed_at or fmt_dt(now or utcnow())))
    register._commit()
    return cur.lastrowid


def diagnosis_scorecard(register):
    _ensure_company(register)
    latest = {}
    for row in register.conn.execute(
            "SELECT * FROM diagnosis ORDER BY id"):
        latest[row["area"]] = dict(row)
    areas = []
    for area in DIAGNOSIS_AREAS:
        entry = latest.get(area)
        areas.append({"area": area,
                      "score": entry["score"] if entry else None,
                      "evidence": entry["evidence"] if entry else None,
                      "status": "scored" if entry and entry["score"] is not None
                                else "unknown"})
    scored = [a["score"] for a in areas if a["score"] is not None]
    return {"areas": areas, "scored_areas": len(scored),
            "unknown_areas": len(areas) - len(scored),
            "mean_score": round(sum(scored) / len(scored), 2) if scored else None}


def board_report(register, now=None):
    """One-page board report to the owner: progress vs vision, cash
    (unknown unless recorded — never invented), risks, decisions needed.
    Reserved matters only; everything else is handled and reported."""
    now = now or utcnow()
    vision = get_vision(register)
    scorecard = diagnosis_scorecard(register)
    m = metrics(register, now=now)
    risks = [i for i in register.list_items(kind="risk")
             if i["status"] in OPEN_STATUSES]
    queue = register.decision_queue(now=now)
    watch = [i for i in register.list_items(kind="watchlist")
             if i["status"] in OPEN_STATUSES]
    lines = [f"# Board report ({now.strftime('%Y-%m-%d')})", "",
             "## Vision",
             vision["statement"] if vision else "Not recorded. Vision intake required.",
             "", "## Diagnosis health",
             f"Scored areas: {scorecard['scored_areas']}/{len(DIAGNOSIS_AREAS)}"
             + (f", mean {scorecard['mean_score']}/5" if scorecard["mean_score"] is not None else "")
             + f"; unknown areas: {scorecard['unknown_areas']} (unscored, not guessed)"]
    lines += [f"- {a['area']}: {a['score'] if a['score'] is not None else 'unknown'}"
              + (f" — {a['evidence']}" if a["evidence"] else "")
              for a in scorecard["areas"]]
    lines += ["", "## Progress",
              f"Items tracked: {m['items_total']} ({m['by_status']}); "
              f"stale: {m['stale_7d']}; blocked: {m['blocked']}; "
              f"conflicts open: {m['conflicts_open']}",
              "", "## Cash",
              "Unknown in the register. Cash figures come from the finance "
              "system of record, never estimated here.",
              "", "## Risks",
              *([f"- {r['title']}" for r in risks] or ["- None recorded."]),
              "", "## Watchlist",
              *([f"- {w['title']}" for w in watch] or ["- None recorded."]),
              "", "## Decisions needed (reserved matters)",
              *([f"- [{q['kind']}] {q['title']} (age {q['age_days']}d)"
                 for q in queue] or ["- None. The company runs inside its mandate."])]
    return "\n".join(lines)
