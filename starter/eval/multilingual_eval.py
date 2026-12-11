"""Multilingual extraction evaluation (2026-12-12).

Template datasets from multilingual_generate.py: local generation,
no API. Languages en/ar/zh/fr/es, 84 tuning + 84 held-out lines per
language (12 topics x 7 kinds), disjoint topics and phrasings across
splits; both score precision/recall 1.000, which proves coverage of
those forms only. Template phrasing is easier than natural chat.

Natural probe set (multilingual-natural-probe-set.json): 140 lines,
28 per language, generated and labeled by an external LLM
(claude-opus-4-5; 211 input / 4,461 output tokens, est. about $0.11)
with explicit markers banned. Before natural-form patterns: recall
en 0.458, ar 0.292, zh 0.167, fr 0.000, es 0.125 (precision ~1.000).
Patterns were then tuned on this probe, so its post-tuning score
(recall 0.983, precision 1.000) is tuning data, not held-out
evidence. The honest generalization numbers remain the external
held-out set (0.682) and future untouched natural sets. Japanese is
covered separately (japanese-supplement-set.json, external sets).

Run: python3 eval/multilingual_eval.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chief.core import RuleExtractor  # noqa: E402
from external_eval import score  # noqa: E402

HERE = Path(__file__).resolve().parent


def per_language(rows):
    out = {}
    for lang in sorted({r["lang"] for r in rows}):
        out[lang] = score([r for r in rows if r["lang"] == lang])
    out["all"] = score(rows)
    return out


if __name__ == "__main__":
    result = {}
    for name in ("multilingual-tuning-set", "multilingual-heldout-set",
                 "multilingual-natural-probe-set"):
        rows = json.loads((HERE / f"{name}.json").read_text())
        result[name] = per_language(rows)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    (HERE / "multilingual-results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n")
