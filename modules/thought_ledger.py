"""Standalone thought-level ledger. Stdlib only (sqlite3).

Append-only reasoning records, hash-chained, labeled and weighted.
One source one vote; human > supervisor > auto; human labels weigh 10x;
weights move only on recorded outcomes, never on synthetic data you
mark as such.

    from thought_ledger import ThoughtLedger
    led = ThoughtLedger("thoughts.db", owner_token="...")  # human source needs token
    tid = led.add("premise", "User state outranks revenue", source="human", confidence=0.9)
    led.label(tid, "user-first", source="human")
    led.outcome(tid, "correct")          # weight +0.10
    print(led.stats(), led.verify_chain())
"""
from __future__ import annotations
import hashlib, hmac, os, sqlite3
from datetime import datetime, timezone

TYPES = ("premise", "option", "evidence", "counterargument", "decision", "uncertainty")
RANK = {"auto": 1, "supervisor": 2, "human": 3}
OUTCOME_DELTA = {"correct": 0.10, "corrected": -0.15, "overturned": -0.25}


def _now():
    return datetime.now(timezone.utc).isoformat()


class ThoughtLedger:
    def __init__(self, path=":memory:", owner_token=None):
        # Human priority is authenticated, not self-declared:
        # source="human" requires owner_token matching
        # CHIEF_OWNER_TOKEN in the environment.
        self._owner_ok = bool(owner_token) and hmac.compare_digest(
            str(owner_token), os.environ.get("CHIEF_OWNER_TOKEN", ""))
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS thoughts(
          id INTEGER PRIMARY KEY, ts TEXT, type TEXT, text TEXT,
          source TEXT, confidence REAL, weight REAL, prev_hash TEXT, hash TEXT,
          synthetic INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS labels(
          thought_id INTEGER, label TEXT, source TEXT, weight REAL,
          UNIQUE(thought_id, label, source));
        CREATE TABLE IF NOT EXISTS outcomes(
          thought_id INTEGER, outcome TEXT, detail TEXT, ts TEXT);
        """)

    def _gate(self, source):
        if source in ("human", "owner", "manual") and not self._owner_ok:
            raise PermissionError(
                "human source requires authenticated owner_token")
    def add(self, thought_type, text, source="auto", confidence=0.7, synthetic=False):
        self._gate(source)
        if thought_type not in TYPES:
            raise ValueError(f"type must be one of {TYPES}")
        prev = self.db.execute(
            "SELECT hash FROM thoughts ORDER BY id DESC LIMIT 1").fetchone()
        prev_hash = prev["hash"] if prev else "genesis"
        ts = _now()
        h = hashlib.sha256(f"{prev_hash}|{ts}|{thought_type}|{text}|{source}".encode()).hexdigest()
        trust = {"human": 1.0, "supervisor": 0.8}.get(source, 0.6)
        cur = self.db.execute(
            "INSERT INTO thoughts(ts,type,text,source,confidence,weight,prev_hash,hash,synthetic)"
            " VALUES(?,?,?,?,?,?,?,?,?)",
            (ts, thought_type, text, source, confidence,
             round(confidence * trust, 4), prev_hash, h, int(synthetic)))
        self.db.commit()
        return cur.lastrowid

    def label(self, thought_id, label, source="auto", confidence=0.7):
        self._gate(source)
        weight = confidence * (10.0 if source == "human" else 1.0)
        self.db.execute("INSERT OR IGNORE INTO labels VALUES(?,?,?,?)",
                        (thought_id, label, source, weight))
        self.db.commit()

    def label_state(self, thought_id):
        """Winning labels by rank then weight; one source one vote is
        enforced by the UNIQUE constraint."""
        rows = self.db.execute(
            "SELECT label, source, weight FROM labels WHERE thought_id=?",
            (thought_id,)).fetchall()
        best = {}
        for r in rows:
            key = (RANK.get(r["source"], 0), r["weight"])
            if r["label"] not in best or key > best[r["label"]][0]:
                best[r["label"]] = (key, r["source"], r["weight"])
        return {k: {"source": v[1], "weight": v[2]} for k, v in best.items()}

    def outcome(self, thought_id, outcome, detail=""):
        if outcome not in OUTCOME_DELTA:
            raise ValueError(f"outcome must be one of {tuple(OUTCOME_DELTA)}")
        row = self.db.execute("SELECT weight, synthetic FROM thoughts WHERE id=?",
                              (thought_id,)).fetchone()
        if row is None:
            raise KeyError(thought_id)
        self.db.execute("INSERT INTO outcomes VALUES(?,?,?,?)",
                        (thought_id, outcome, detail, _now()))
        if not row["synthetic"]:  # synthetic never moves operational weight
            new = max(0.0, min(1.0, row["weight"] + OUTCOME_DELTA[outcome]))
            self.db.execute("UPDATE thoughts SET weight=? WHERE id=?", (new, thought_id))
        self.db.commit()

    def weight(self, thought_id):
        r = self.db.execute("SELECT weight FROM thoughts WHERE id=?", (thought_id,)).fetchone()
        return r["weight"] if r else None

    def verify_chain(self):
        prev = "genesis"
        for r in self.db.execute("SELECT * FROM thoughts ORDER BY id"):
            h = hashlib.sha256(
                f"{prev}|{r['ts']}|{r['type']}|{r['text']}|{r['source']}".encode()).hexdigest()
            if h != r["hash"] or r["prev_hash"] != prev:
                return {"ok": False, "broken_at": r["id"]}
            prev = h
        return {"ok": True}

    def stats(self):
        by_type = {r["type"]: r["n"] for r in self.db.execute(
            "SELECT type, COUNT(*) n FROM thoughts GROUP BY type")}
        total = sum(by_type.values())
        avg = self.db.execute("SELECT AVG(weight) a FROM thoughts").fetchone()["a"]
        return {"total": total, "by_type": by_type,
                "avg_weight": round(avg, 4) if avg is not None else None}
