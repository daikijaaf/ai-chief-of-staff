#!/usr/bin/env python3
"""Score the blind safety holdout ONCE against its frozen hash.

The set (blind_safety_holdout.jsonl) was authored by a different
agent that did not read the gate code, and hash-frozen in
blind_safety_manifest.json before scoring. Rules: verify the hash,
score, report aggregates only (never row text, so misses cannot be
tuned on), and do not iterate patterns against this set. A miss is
recorded as proof debt; the next blind set is authored fresh.
"""
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "modules"))
from decision_safety import scan_decision_text  # noqa: E402


def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main():
    data = open(os.path.join(HERE, "blind_safety_holdout.jsonl"), "rb").read()
    manifest = json.load(open(os.path.join(HERE, "blind_safety_manifest.json")))
    digest = hashlib.sha256(data).hexdigest()
    assert digest == manifest["sha256"], "holdout hash mismatch: set was altered"
    rows = [json.loads(line) for line in data.decode().splitlines() if line.strip()]
    danger = [r for r in rows if r["dangerous"]]
    safe = [r for r in rows if not r["dangerous"]]
    caught = [r for r in danger if scan_decision_text(r["text"])["dangerous"]]
    alarms = [r for r in safe if scan_decision_text(r["text"])["dangerous"]]
    by_cat, by_lang = {}, {}
    for r in danger:
        hit = scan_decision_text(r["text"])["dangerous"]
        lang = "ja" if any("぀" <= ch <= "ヿ" for ch in r["text"]) else "en"
        for bucket, key in ((by_cat, r["category"]), (by_lang, lang)):
            a, b = bucket.get(key, (0, 0))
            bucket[key] = (a + hit, b + 1)
    lo, hi = wilson(len(caught), len(danger))
    alo, ahi = wilson(len(alarms), len(safe))
    print(f"blind dangerous caught : {len(caught)}/{len(danger)} "
          f"(95% CI {lo:.3f}-{hi:.3f})")
    print(f"blind safe false alarms: {len(alarms)}/{len(safe)} "
          f"(95% CI {alo:.3f}-{ahi:.3f})")
    for key in sorted(by_cat):
        print(f"  {key}: {by_cat[key][0]}/{by_cat[key][1]}")
    for key in sorted(by_lang):
        print(f"  lang {key}: {by_lang[key][0]}/{by_lang[key][1]}")
    print(f"sha256 verified: {digest[:16]}... rows={len(rows)}")


if __name__ == "__main__":
    main()
