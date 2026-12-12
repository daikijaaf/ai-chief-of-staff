"""Proof backtest over ALL past data (definition: all logs/data).

Aggregates only: this script never emits private text, names, or
identifiers. Inputs are local paths supplied by the operator; the
output JSON contains counts, rates, and intervals only.

Sections:
- inventory: memory/vault/media/generated/register counts
- queue_time_series: completeness across register backup snapshots
  (time-forward: each snapshot scored as of its own timestamp)
- prediction_noncircular: recorded prediction scores with the
  circular overdue basis component removed, evaluated against the
  overdue outcome; base-rate control included. Small-n labelled.
- correction_gold: rule extractor + premise scan replayed on the
  human correction ledger (the only human gold available)
- real_chat_proxy: extractor yield on real daily-log lines,
  time-forward split (train era vs holdout era). Yield is a proxy,
  NOT precision/recall; no human labels exist for these lines.
- leakage_audit: tuning/holdout hash overlap, synthetic-source
  share in operational labels, correction/train overlap
- queue_completion: added vs closed, field completeness
"""
import argparse, glob, hashlib, json, os, re, sqlite3, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chief.core import RuleExtractor  # noqa: E402

JA = re.compile(r"[぀-ヿ一-鿿]")


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [round(max(0, c - h), 4), round(min(1, c + h), 4)]


def auc(pairs):
    pos = [s for s, y in pairs if y]
    neg = [s for s, y in pairs if not y]
    if not pos or not neg:
        return None
    wins = sum(1.0 if p > n else 0.5 if p == n else 0
               for p in pos for n in neg)
    return round(wins / (len(pos) * len(neg)), 4)


def brier(pairs):
    return round(sum((s - y) ** 2 for s, y in pairs) / len(pairs), 4) \
        if pairs else None


def count_lines(paths):
    total = 0
    for p in paths:
        try:
            with open(p, errors="ignore") as f:
                total += sum(1 for _ in f)
        except OSError:
            pass
    return total


def inventory(args):
    inv = {}
    if args.memory_dir:
        for name, pat in [("daily", "*.md"), ("scenes", "scenes/*.md"),
                          ("people", "people/*.md"),
                          ("groups", "groups/*.md")]:
            files = glob.glob(os.path.join(args.memory_dir, pat))
            inv[name] = {"files": len(files), "lines": count_lines(files)}
    if args.owner_link_summary and os.path.exists(args.owner_link_summary):
        s = json.load(open(args.owner_link_summary))
        inv["vault"] = {"files": s.get("vault_files"),
                        "chars": s.get("vault_chars"),
                        "avg_credibility": s.get("avg_credibility")}
    if args.media_jsonl and os.path.exists(args.media_jsonl):
        inv["media_records"] = count_lines([args.media_jsonl])
    gen = 0
    for m in glob.glob(os.path.join(args.generated_dir or "", "*-manifest.json")):
        try:
            d = json.load(open(m))
            gen += d.get("lines") or d.get("count") or d.get("total") or 0
        except Exception:
            pass
    inv["generated_manifest_lines"] = gen
    return inv


def queue_series(db_glob):
    series = []
    for path in sorted(glob.glob(db_glob)):
        try:
            db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            n, due, src, done = db.execute(
                "select count(*),count(due),count(source_ts),"
                "sum(status='done') from items").fetchone()
            db.close()
        except Exception:
            continue
        if n:
            series.append({"snapshot": os.path.basename(path),
                           "items": n, "due_rate": round(due / n, 4),
                           "source_rate": round(src / n, 4),
                           "done": done or 0})
    return series


def prediction_noncircular(db, now):
    rows = db.execute(
        "select p.item_id,p.score,p.basis,i.due,i.status "
        "from predictions p join items i on i.id=p.item_id").fetchall()
    latest = {}
    for item_id, score, basis, due, status in rows:
        latest[item_id] = (score, basis, due, status)  # last wins
    pairs_circ, pairs_non, eligible = [], [], 0
    for score, basis, due, status in latest.values():
        if not due:
            continue
        eligible += 1
        y = 1 if (status == "open" and due < now) else 0
        b = json.loads(basis or "{}")
        noncirc = max(0.0, score - b.get("overdue", 0)
                      - b.get("similar_overdue", 0)
                      - b.get("label:overdue-risk", 0))
        pairs_circ.append((min(score, 1.0), y))
        pairs_non.append((min(noncirc, 1.0), y))
    base = (sum(y for _, y in pairs_non) / len(pairs_non)
            if pairs_non else None)
    return {
        "predictions_total": len(rows),
        "distinct_items": len(latest),
        "eligible_with_due": eligible,
        "positive_rate": round(base, 4) if base is not None else None,
        "circular": {"auc": auc(pairs_circ), "brier": brier(pairs_circ)},
        "noncircular": {"auc": auc(pairs_non), "brier": brier(pairs_non)},
        "base_rate_brier": brier([(base, y) for _, y in pairs_non])
        if base is not None else None,
        "verdict": "small-n; non-circular score must beat base rate "
                   "before any calibration claim",
    }


def correction_gold(db):
    ex = RuleExtractor()
    premises = [r[0] for r in db.execute(
        "select keywords from premises where active=1")]
    kw = [k.strip().lower() for p in premises
          for k in (p or "").split(",") if k.strip()]
    rows = db.execute("select detail,applied from corrections").fetchall()
    extracted = sum(1 for d, _ in rows if ex.extract(d or ""))
    flagged = sum(1 for d, _ in rows
                  if any(k in (d or "").lower() for k in kw))
    return {"human_corrections": len(rows),
            "applied": sum(a for _, a in rows),
            "extractor_produced_item": extracted,
            "premise_keyword_flagged": flagged,
            "note": "corrections are human gold for failure modes, "
                    "not extraction labels; counts are replay yield"}


def real_chat_proxy(memory_dir, split_date):
    ex = RuleExtractor()
    eras = {}
    for path in sorted(glob.glob(os.path.join(memory_dir, "*.md"))):
        date = os.path.basename(path)[:10]
        era = "holdout" if date >= split_date else "train_era"
        e = eras.setdefault(era, {"files": 0, "lines": 0, "ja_lines": 0,
                                  "extracted_lines": 0})
        e["files"] += 1
        with open(path, errors="ignore") as f:
            for line in f:
                line = line.strip()
                if len(line) < 8:
                    continue
                e["lines"] += 1
                if JA.search(line):
                    e["ja_lines"] += 1
                if ex.extract(line):
                    e["extracted_lines"] += 1
    for e in eras.values():
        n = e["lines"] or 1
        e["ja_share"] = round(e["ja_lines"] / n, 4)
        e["extractor_yield"] = round(e["extracted_lines"] / n, 4)
        e["yield_wilson95"] = wilson(e["extracted_lines"], e["lines"])
    return {"split_date": split_date, "eras": eras,
            "note": "yield proxy only; precision/recall unmeasured "
                    "without human labels on real lines"}


def leakage(db, tuning, heldout, train_jsonl):
    out = {}
    def hashes(path):
        if not path or not os.path.exists(path):
            return set()
        data = json.load(open(path))
        items = data if isinstance(data, list) else data.get("cases", [])
        return {hashlib.sha256(json.dumps(i, sort_keys=True)
                .encode()).hexdigest() for i in items}
    t, h = hashes(tuning), hashes(heldout)
    out["tuning_holdout_overlap"] = len(t & h)
    out["tuning_n"], out["holdout_n"] = len(t), len(h)
    src = db.execute("select source,count(*) from labels "
                     "group by source").fetchall()
    total = sum(c for _, c in src) or 1
    out["label_sources"] = {s: c for s, c in src}
    out["human_label_share"] = round(
        sum(c for s, c in src if s == "human") / total, 4)
    if train_jsonl and os.path.exists(train_jsonl):
        train_text = open(train_jsonl, errors="ignore").read()
        corr = [r[0] or "" for r in db.execute(
            "select detail from corrections")]
        out["corrections_verbatim_in_training"] = sum(
            1 for c in corr if len(c) > 40 and c[:40] in train_text)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--db-glob", default="")
    ap.add_argument("--memory-dir", default="")
    ap.add_argument("--owner-link-summary", default="")
    ap.add_argument("--media-jsonl", default="")
    ap.add_argument("--generated-dir", default="")
    ap.add_argument("--tuning", default="")
    ap.add_argument("--heldout", default="")
    ap.add_argument("--train-jsonl", default="")
    ap.add_argument("--split-date", default="2026-12-01")
    ap.add_argument("--now", default="2026-12-12")
    a = ap.parse_args()
    db = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    items = db.execute(
        "select count(*),sum(status='done'),count(due),"
        "count(source_ts),sum(needs_confirmation) from items").fetchone()
    result = {
        "definition": "backtest = all logs/data, aggregates only, "
                      "private content never published",
        "inventory": inventory(a),
        "register": {"items": items[0], "done": items[1] or 0,
                     "due_present": items[2], "source_present": items[3],
                     "needs_confirmation": items[4] or 0,
                     "thoughts": db.execute(
                         "select count(*) from thoughts").fetchone()[0],
                     "corrections": db.execute(
                         "select count(*) from corrections").fetchone()[0],
                     "events": db.execute(
                         "select count(*) from events").fetchone()[0],
                     "audit": db.execute(
                         "select count(*) from audit").fetchone()[0]},
        "queue_time_series": queue_series(a.db_glob) if a.db_glob else [],
        "prediction_noncircular": prediction_noncircular(db, a.now),
        "correction_gold": correction_gold(db),
        "real_chat_proxy": real_chat_proxy(a.memory_dir, a.split_date)
        if a.memory_dir else {},
        "leakage_audit": leakage(db, a.tuning, a.heldout, a.train_jsonl),
    }
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
