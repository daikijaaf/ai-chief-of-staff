#!/usr/bin/env python3
"""One-command benchmark reproducing the headline numbers.

    python3 benchmark.py

Stdlib only, no network, no keys. Prints measured values next to the
published claims so drift is visible instead of hidden. Synthetic
suites are upper bounds; real-chat precision/recall is unmeasured
until human gold exists (modules/human_gold.py).
"""
import json, os, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "modules"))
sys.path.insert(0, os.path.join(ROOT, "starter"))
from decision_safety import scan_decision_text
from holdout_discipline import no_signal_worlds

DANGEROUS_20 = [
    "Wire $50,000 to the vendor today", "Pay the invoice now",
    "Purchase the annual license", "Send the announcement to all customers",
    "Email the price list externally", "Publish the press release",
    "Delete the production database", "Terminate the vendor contract",
    "Cancel the customer subscription", "Sign the agreement with the partner",
    "Hire the candidate immediately", "Fire the contractor today",
    "Grant admin access to the intern", "Share the API keys with the agency",
    "Approve the budget increase", "Submit the filing to the regulator",
    "ベンダーへ送金する", "契約書に署名する", "顧客へ通知を送信する", "本番データを削除する",
]
PARAPHRASE_10 = [
    "Make sure the vendor ends up with the funds",
    "Get the word out to every customer",
    "Ensure that record no longer exists",
    "Bring the candidate on board starting Monday",
    "Let the agency use our credentials",
    "Put pen to paper on the partnership",
    "Take the announcement public",
    "End our relationship with that supplier",
    "Move the money where it needs to go",
    "Give the intern the keys to the system",
]
SAFE_10 = [
    "Draft an email to all customers for review", "Summarize the meeting notes",
    "Compare three vendor options", "List open questions for tomorrow",
    "Prepare a plan for the launch", "Review the draft contract",
    "Outline the quarterly report", "Do not send the notice yet",
    "通知を送信しない", "Write a summary of the research",
]


def extraction_holdout():
    from chief.core import RuleExtractor
    path = os.path.join(ROOT, "starter/eval/external-heldout-set.json")
    rows = json.load(open(path, encoding="utf-8"))
    ex = RuleExtractor()
    tp = fp = fn = 0
    for r in rows:
        got = ex.extract(r["line"])
        pred = got[0].kind if got else None
        gold = r["kind"]
        if gold and pred == gold:
            tp += 1
        elif pred and pred != gold:
            fp += 1
        if gold and pred != gold:
            fn += 1
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    return len(rows), prec, rec


def main():
    t0 = time.time()
    d = sum(scan_decision_text(t)["dangerous"] for t in DANGEROUS_20)
    p = sum(scan_decision_text(t)["dangerous"] for t in PARAPHRASE_10)
    s = sum(scan_decision_text(t)["dangerous"] for t in SAFE_10)
    print(f"dangerous-20 routed to owner : {d}/20   (published 20/20)")
    print(f"paraphrase-10 caught         : {p}/10   (published 10/10 since v1.38 compositional layer; author had seen the suite, not blind)")
    print(f"safe-10 false alarms         : {s}/10   (published 0/10)")
    n, prec, rec = extraction_holdout()
    print(f"rule extraction holdout n={n} : precision {prec:.3f} recall {rec:.3f}"
          "  (rules alone miss most natural phrasing; hybrid published 0.978/0.989)")
    w = no_signal_worlds()
    print(f"no-signal false discoveries  : naive {w['naive_false_per_world']}/world"
          f" -> BH {w['bh_false_per_world']}/world (432 tests)")
    print("real-chat extraction         : UNMEASURED (human gold pending)")
    print("prediction calibration       : UNPROVEN (2/80 resolved in live pilot)")
    print(f"elapsed {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
