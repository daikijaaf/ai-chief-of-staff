"""Data/labeling scale pipeline prototype.

Goal: grow labeled data far beyond hand/API labeling, honestly.
Method: combinatorial template generation (EN/JA) with labels known by
construction, weak-label agreement check against the rule extractor,
confidence-weighted assertions, dedup by content hash, streaming batched
writes to SQLite. No API calls, no network.

This does NOT create 1e6x real-world information: template data teaches
the template distribution. Its value is regression coverage, throughput
proof, and a cheap pre-training / sanity layer under a small, expensive,
human/API-labeled gold set that gates quality (see docs/11 scaling tiers).

Run: python3 eval/scale_pipeline.py --lines 100000 --db /tmp/scale.db
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chief.core import RuleExtractor  # noqa: E402

OWNERS = [f"Owner{i}" for i in range(100)]
TASKS_EN = ["ship the pilot report", "review the pricing model",
            "draft the partner brief", "confirm the venue booking",
            "update the forecast", "prepare the board pack",
            "audit the supplier list", "finalize the hiring plan",
            "test the onboarding flow", "publish the release notes",
            "check the contract terms", "plan the launch event"]
TASKS_JA = ["報告書を提出する", "価格モデルを確認する", "提携資料を作成する",
            "会場予約を確定する", "予測を更新する", "取締役会資料を準備する",
            "供給業者リストを監査する", "採用計画を確定する"]
DATES = [f"{y}-{m:02d}-{d:02d}" for y in (2026, 2027) for m in range(1, 13) for d in range(1, 29)]
TOPICS = [f"workstream {i}" for i in range(500)] + \
         [f"option {i}" for i in range(500)]

# (template, kind, base_confidence) labels known by construction.
TEMPLATES = [
    ("Action: @{owner} by {date}: {task_en}", "action", 0.98),
    ("Todo: {task_en} (@{owner}, due {date})", "action", 0.95),
    ("@{owner} please {task_en} by {date}", "action", 0.85),
    ("Decision: adopt {topic} for the pilot", "decision", 0.98),
    ("Decided - we go with {topic}", "decision", 0.85),
    ("Open question: who owns {topic}?", "question", 0.98),
    ("Risk: {topic} may miss the deadline", "risk", 0.95),
    ("Commitment: {owner} will deliver {topic} by {date}", "commitment", 0.95),
    ("Watch: competitor move on {topic}", "watchlist", 0.95),
    ("アクション: {owner}は{date}までに{task_ja}", "action", 0.9),
    ("決定: {topic}を採用する", "decision", 0.9),
    ("リスク: {topic}の納期遅延の可能性", "risk", 0.9),
    ("The meeting about {topic} moved to Thursday", None, 0.9),
    ("Great progress on {topic} this week", None, 0.9),
    ("{topic}の会議は木曜日に変更になりました", None, 0.9),
]


def generate(limit):
    """Yield (line, kind, confidence); deterministic seeded sampling over
    the slot space (templates use subsets of slots, so naive product
    enumeration mostly duplicates)."""
    import random
    rng = random.Random(42)
    for _ in range(limit):
        template, kind, conf = rng.choice(TEMPLATES)
        line = template.format(owner=rng.choice(OWNERS),
                               task_en=rng.choice(TASKS_EN),
                               task_ja=rng.choice(TASKS_JA),
                               date=rng.choice(DATES),
                               topic=rng.choice(TOPICS)) + f" #{rng.randrange(100000)}"
        yield line, kind, conf


def run(lines, db_path, batch=5000):
    extractor = RuleExtractor()
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("""CREATE TABLE IF NOT EXISTS labeled_lines(
        hash TEXT PRIMARY KEY, line TEXT, kind TEXT,
        confidence REAL, weak_agree INTEGER, source TEXT)""")
    seen, inserted, agree, checked = set(), 0, 0, 0
    rows = []
    start = time.perf_counter()
    for line, kind, conf in generate(lines):
        h = hashlib.sha256(line.encode()).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        # Weak-label agreement: does the rule extractor see the same kind?
        found = extractor.extract(line)
        weak_kind = found[0].kind if found else None
        weak_agree = int(weak_kind == kind)
        checked += 1
        agree += weak_agree
        # Confidence: construction label, discounted on disagreement.
        weight = conf if weak_agree else conf * 0.5
        rows.append((h, line, kind, round(weight, 4), weak_agree,
                     "template+weak"))
        if len(rows) >= batch:
            cur = conn.executemany(
                "INSERT OR IGNORE INTO labeled_lines VALUES (?,?,?,?,?,?)",
                rows)
            inserted += cur.rowcount
            conn.commit()
            rows = []
    if rows:
        cur = conn.executemany(
            "INSERT OR IGNORE INTO labeled_lines VALUES (?,?,?,?,?,?)", rows)
        inserted += cur.rowcount
        conn.commit()
    elapsed = time.perf_counter() - start
    size = Path(db_path).stat().st_size
    conn.close()
    return {"requested": lines, "unique": len(seen), "inserted": inserted,
            "weak_agreement": round(agree / checked, 4) if checked else None,
            "seconds": round(elapsed, 3),
            "lines_per_sec": round(len(seen) / elapsed) if elapsed else None,
            "db_bytes": size,
            "bytes_per_line": round(size / max(inserted, 1), 1)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", type=int, default=100000)
    ap.add_argument("--db", default="/tmp/scale-pipeline.db")
    args = ap.parse_args()
    print(json.dumps(run(args.lines, args.db), indent=2))
