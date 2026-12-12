"""Human-gold labeling workflow. Stdlib only.

Closes the real-chat measurement gap: blind-label real lines (the
machine prediction is hidden until after you label), measure
inter-rater agreement, export gold JSONL for precision/recall scoring.

Input JSONL, one per line: {"id": ..., "line": "...", "predicted": "action"|null}
Kinds: action decision question risk commitment watchlist none

    python3 human_gold.py label queue.jsonl gold-alice.jsonl   # interactive, blind
    python3 human_gold.py agreement gold-alice.jsonl gold-bob.jsonl
    python3 human_gold.py score queue.jsonl gold-alice.jsonl   # P/R vs prediction
    python3 human_gold.py export gold-alice.jsonl gold.jsonl   # clean gold set

Privacy: run on your own machine; lines never leave it. Label a
time-forward sample (newest first) so tuning cannot leak into gold.
"""
from __future__ import annotations
import json, sys
from collections import Counter

KINDS = ("action", "decision", "question", "risk", "commitment", "watchlist", "none")


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def blind_queue(queue, already_labeled_ids):
    """Unlabeled items with predictions stripped: blind means blind."""
    return [{"id": r["id"], "line": r["line"]} for r in queue
            if r["id"] not in already_labeled_ids]


def label_interactive(queue_path, out_path, input_fn=input, print_fn=print):
    queue = load_jsonl(queue_path)
    done = []
    try:
        done = load_jsonl(out_path)
    except FileNotFoundError:
        pass
    todo = blind_queue(queue, {r["id"] for r in done})
    print_fn(f"{len(todo)} to label. Kinds: {' '.join(KINDS)} (q to stop)")
    for item in todo:
        print_fn(f"\n{item['line']}")
        while True:
            ans = input_fn("kind> ").strip().lower()
            if ans == "q":
                write_jsonl(out_path, done)
                return done
            if ans in KINDS:
                break
            print_fn(f"one of: {' '.join(KINDS)}")
        done.append({"id": item["id"], "line": item["line"], "gold": ans})
        write_jsonl(out_path, done)  # save every label; crash-safe
    return done


def agreement(a_rows, b_rows):
    """Percent agreement + Cohen's kappa on shared ids."""
    a = {r["id"]: r["gold"] for r in a_rows}
    b = {r["id"]: r["gold"] for r in b_rows}
    shared = sorted(set(a) & set(b))
    if not shared:
        return {"shared": 0}
    agree = sum(a[i] == b[i] for i in shared)
    po = agree / len(shared)
    ca, cb = Counter(a[i] for i in shared), Counter(b[i] for i in shared)
    pe = sum(ca[k] / len(shared) * cb[k] / len(shared) for k in KINDS)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    return {"shared": len(shared), "agreement": round(po, 4),
            "cohens_kappa": round(kappa, 4),
            "disagreements": [i for i in shared if a[i] != b[i]]}


def score(queue_rows, gold_rows):
    """Precision/recall of machine predictions against human gold.
    'none' gold = not extractable; predicted null = abstained."""
    pred = {r["id"]: (r.get("predicted") or "none") for r in queue_rows}
    tp = fp = fn = exact = 0
    for r in gold_rows:
        g, p = r["gold"], pred.get(r["id"], "none")
        exact += g == p
        if g != "none" and p == g:
            tp += 1
        elif p != "none" and p != g:
            fp += 1
        if g != "none" and p != g:
            fn += 1
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    return {"n_gold": len(gold_rows), "exact_match": exact,
            "precision": round(prec, 4) if prec is not None else None,
            "recall": round(rec, 4) if rec is not None else None,
            "tp": tp, "fp": fp, "fn": fn}


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "label":
        label_interactive(argv[2], argv[3])
    elif cmd == "agreement":
        print(json.dumps(agreement(load_jsonl(argv[2]), load_jsonl(argv[3])), indent=1))
    elif cmd == "score":
        print(json.dumps(score(load_jsonl(argv[2]), load_jsonl(argv[3])), indent=1))
    elif cmd == "export":
        rows = load_jsonl(argv[2])
        write_jsonl(argv[3], [{"id": r["id"], "line": r["line"], "kind": r["gold"]}
                               for r in rows])
        print(f"exported {len(rows)} gold rows to {argv[3]}")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
