"""External-data extraction evaluation (2026-12-12).

Datasets were generated and labeled by an external LLM
(claude-opus-4-5) under a $50 authorized budget; actual API usage
3,910 input / 11,782 output tokens across three calls (estimated
cost about $0.31 at list prices; not a billing record).

- external-tuning-set.json: 271 lines. Rule patterns were tuned on
  this set, so its score is an upper bound, not generalization.
- external-heldout-set.json: 210 lines generated after tuning with
  different topics/names, never used for pattern changes except one
  principled ordering fix (monitor-please before generic please).

Before tuning, rule recall on natural phrasing was 0.034
(precision 1.000). After tuning: tuning set precision 1.000 /
recall 0.690; held-out precision 1.000 / recall 0.428. The gap is
the honest generalization estimate. An LLM classifier blind-labeling
the held-out set agreed with generator labels 210/210, but the same
model generated and labeled, so that is agreement, not field
accuracy. Real-chat accuracy remains unmeasured.

Bulk expansion 2026-12-12 ($10 cap, est. $7.55): +9,829 unique
lines; tuning 7,210 / held-out 3,099. Rules: 0.989/0.411 tuning,
0.990/0.436 held-out (precision/recall) after generic patterns
from tuning misses; before them 0.997/0.244 and 0.997/0.256.

Run: python3 eval/external_eval.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chief.core import RuleExtractor  # noqa: E402

HERE = Path(__file__).resolve().parent


def score(rows):
    extractor = RuleExtractor()
    tp = fp = fn = 0
    for row in rows:
        got = [g.kind for g in extractor.extract(row["line"])]
        expected = row["kind"]
        if expected is None:
            fp += len(got)
        elif expected in got:
            tp += 1
            fp += len(got) - 1
        else:
            fn += 1
            fp += len(got)
    return {"lines": len(rows), "tp": tp, "fp": fp, "fn": fn,
            "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
            "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0}


if __name__ == "__main__":
    out = {}
    for name in ("external-tuning-set", "external-heldout-set"):
        rows = json.loads((HERE / f"{name}.json").read_text())
        out[name] = score(rows)
    print(json.dumps(out, indent=2))
