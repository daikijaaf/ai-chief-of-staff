"""Per-language extraction evaluation from existing labeled sets.

Honesty notes baked into output: multilingual natural probe was tuned
on (not held out); template sets are upper bounds; real-chat accuracy
per language remains unmeasured without human gold.
"""
import json, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chief.core import RuleExtractor  # noqa: E402

ROOT = Path(__file__).resolve().parent
SETS = {
    "multilingual-heldout": ("multilingual-heldout-set.json", "template heldout, en/ar/zh/fr/es"),
    "multilingual-natural-probe": ("multilingual-natural-probe-set.json", "TUNED ON: not held out"),
    "japanese-supplement": ("japanese-supplement-set.json", "template ja"),
    "external-heldout": ("external-heldout-set.json", "external generated, mostly en + some ja"),
}


def score(rows):
    ex = RuleExtractor()
    per = defaultdict(lambda: [0, 0, 0, 0])  # n, exact, tp, positives
    for r in rows:
        lang = r.get("lang") or ("ja" if any("\u3040" <= c <= "\u30ff" for c in r["line"]) else "en")
        got = ex.extract(r["line"])
        pred = got[0].kind if got else "none"
        gold = r["kind"] or "none"
        s = per[lang]; s[0] += 1; s[1] += pred == gold
        if gold != "none":
            s[3] += 1; s[2] += pred == gold
    return {k: {"lines": v[0], "accuracy": round(v[1] / v[0], 4),
                "recall_positive": round(v[2] / v[3], 4) if v[3] else None}
            for k, v in sorted(per.items())}


def main():
    out = {}
    for name, (fn, note) in SETS.items():
        rows = json.loads((ROOT / fn).read_text())
        out[name] = {"note": note, "by_lang": score(rows)}
    # Frozen 1M rescore aggregates (private data, published aggregates only)
    mass = json.loads((ROOT / "mass-produce-results.json").read_text())
    out["original-1m-frozen-holdout-rescore"] = {
        "note": "template 20k sample, forms not tuned on; ja weakest",
        "accuracy_by_lang": mass["original_1m_frozen_holdout_rescore"]["by_lang"]}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    (ROOT / "language-results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
