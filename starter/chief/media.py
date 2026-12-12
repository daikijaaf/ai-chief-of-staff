"""Media ingestion: X / TikTok / Yahoo! News accumulation + labeling.

Browser collection is done by the operator agent (public surfaces only,
no posting/liking/following, no bypass). This module is the storage and
labeling half: append-only JSONL, dedupe by URL/hash, weighted labels,
anonymized aggregates for publication. Private store stays private.
"""
from __future__ import annotations
import hashlib, json
from collections import Counter
from pathlib import Path

SOURCES = ("x", "tiktok", "yahoo-news", "teams", "outlook", "other")
KINDS = ("action", "question", "decision", "risk", "commitment",
         "watchlist", "none")

def _key(item):
    raw = (item.get("url") or "") + "|" + (item.get("text") or "")
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def label_item(item):
    """Deterministic first-pass label; model labels may override with
    higher weight. Returns (kind, confidence)."""
    t = (item.get("text") or "").lower()
    if any(w in t for w in ("?", "？", "か？", "でしょうか")):
        return "question", 0.6
    if any(w in t for w in ("決定", "決めた", "decided", "approved")):
        return "decision", 0.6
    if any(w in t for w in ("リスク", "危険", "risk", "warning", "期限")):
        return "risk", 0.55
    if any(w in t for w in ("予定", "約束", "will ", "scheduled")):
        return "commitment", 0.55
    if any(w in t for w in ("してください", "お願い", "todo", "action")):
        return "action", 0.55
    return "watchlist", 0.4

def ingest(store_path, items):
    """Append items deduped; each gets source/kind/weight/hash.
    Returns {added, skipped}."""
    store = Path(store_path); store.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    if store.exists():
        for line in store.read_text(encoding="utf-8").splitlines():
            if line.strip():
                seen.add(json.loads(line)["hash"])
    added = skipped = 0
    with store.open("a", encoding="utf-8") as fh:
        for item in items:
            if item.get("source") not in SOURCES:
                raise ValueError(f"unknown source: {item.get('source')}")
            h = _key(item)
            if h in seen:
                skipped += 1; continue
            kind, conf = (item.get("kind"), item.get("confidence"))
            if kind not in KINDS:
                kind, conf = label_item(item)
            rec = {"hash": h, "source": item["source"],
                   "url": item.get("url", ""), "text": item.get("text", ""),
                   "ts": item.get("ts", ""), "kind": kind,
                   "confidence": conf if conf is not None else 0.5,
                   "weight": round(float(conf or 0.5), 3),
                   "language": item.get("language", ""),
                   "topic": item.get("topic", ""),
                   "psych_signals": item.get("psych_signals", []),
                   "labels": item.get("labels", [])}
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            seen.add(h); added += 1
    return {"added": added, "skipped": skipped}

def aggregates(store_path):
    """Anonymized counts only: safe to publish after grep gate."""
    store = Path(store_path)
    if not store.exists():
        return {"total": 0, "by_source": {}, "by_kind": {}, "by_topic": {}}
    rows = [json.loads(l) for l in store.read_text(encoding="utf-8").splitlines() if l.strip()]
    return {"total": len(rows),
            "by_source": dict(Counter(r["source"] for r in rows)),
            "by_kind": dict(Counter(r["kind"] for r in rows)),
            "by_topic": dict(Counter(r.get("topic", "") for r in rows if r.get("topic")))}
