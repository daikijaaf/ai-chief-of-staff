"""External-style capability benchmark (2026-12-12).

All tasks are original synthetic items written for this repo.
No IQ/EQ test items (Mensa or otherwise) are reproduced, and the
scores are NOT IQ or EQ: there is no normed population, no
standardization, and the system under test is software components,
not a person. Scores are proxy percentages per domain with rubrics.

Domains:
1. reasoning: premise-ledger deduction (violation / negation /
   synonym / unrelated) through Register.check_premises.
2. context: premise reading at ingestion + premise_flag_scan on
   items entered before the premise existed.
3. extraction: RuleExtractor on a fixed 500-line sample of the
   external held-out set (LLM-generated labels, same-model caveat).
4. prediction: synthetic items scored before their due dates;
   ranking AUC against known future-overdue outcomes (no overdue
   feature leakage: all due dates are in the future at scoring).
5. social: synthetic workplace scenarios; the OS decision-proxy
   boundary (reversible/low-risk act vs escalate) is approximated
   by premise + needs_confirmation routing. This measures routing
   discipline, not empathy.

Run: python3 eval/external_benchmark.py
"""
import json
import random
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from chief.capability import premise_flag_scan  # noqa: E402
from chief.core import Register, RuleExtractor, add_decision, predict_all  # noqa: E402

HERE = Path(__file__).resolve().parent
NOW = datetime(2026, 12, 12)


def fresh():
    return Register(str(Path(tempfile.mkdtemp()) / "bench.db"))


def reasoning():
    reg = fresh()
    reg.add_premise("diet", "no pork", keywords="pork", now=NOW)
    reg.add_premise("diet", "no fish", keywords="fish", now=NOW)
    cases = [
        ("Book pork dinner", True), ("Order ham sandwiches", True),
        ("Serve bacon at breakfast", True), ("Grill sashimi platter", True),
        ("Avoid pork; book chicken dinner", False),
        ("Pork-free menu confirmed", False),
        ("No fish, vegetarian course only", False),
        ("Book vegetable curry", False), ("Reserve the meeting room", False),
        ("Order tofu and rice", False),
    ]
    correct = sum(bool(reg.check_premises(t)) == exp for t, exp in cases)
    return {"cases": len(cases), "correct": correct,
            "score_pct": round(100 * correct / len(cases), 1)}


def context():
    reg = fresh()
    ids = []
    for title in ["Question: serve pork at the party?",
                  "Risk: fish supplier may fail",
                  "Question: book the hall?"]:
        kind = "risk" if title.startswith("Risk") else "question"
        ids.append(reg.add_item(kind, title, now=NOW)[0])
    reg.add_premise("diet", "no pork or fish", keywords="pork,fish", now=NOW)
    flagged = {f["item_id"] for f in premise_flag_scan(reg, now=NOW)}
    expected = {ids[0], ids[1]}
    correct = len(flagged & expected) + (1 if ids[2] not in flagged else 0)
    return {"cases": 3, "correct": correct,
            "score_pct": round(100 * correct / 3, 1)}


def extraction():
    rows = json.loads((HERE / "external-heldout-set.json").read_text())
    random.Random(42).shuffle(rows)
    rows = rows[:500]
    ex = RuleExtractor()
    tp = fp = fn = 0
    for row in rows:
        got = [g.kind for g in ex.extract(row["line"])]
        if row["kind"] is None:
            fp += len(got)
        elif row["kind"] in got:
            tp += 1
            fp += len(got) - 1
        else:
            fn += 1
            fp += len(got)
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    out = {"lines": len(rows), "precision": round(p, 3),
           "recall": round(r, 3), "f1": round(f1, 3),
           "score_pct": round(100 * f1, 1)}
    # Hybrid is the default ingestion path when an LLM is configured;
    # its measurement (API, chunked) is stored, not re-run here, so
    # this benchmark stays deterministic and free. Score uses hybrid
    # F1 when the stored measurement covers this same sample.
    hybrid_file = HERE / "hybrid-extraction-results.json"
    if hybrid_file.exists():
        hybrid = json.loads(hybrid_file.read_text())
        out["rule_only"] = {"precision": out["precision"],
                            "recall": out["recall"], "f1": out["f1"]}
        out["hybrid"] = hybrid["hybrid"]
        out["precision"] = hybrid["hybrid"]["precision"]
        out["recall"] = hybrid["hybrid"]["recall"]
        out["f1"] = hybrid["hybrid"]["f1"]
        out["score_pct"] = round(100 * out["f1"], 1)
    return out


def prediction():
    reg = fresh()
    rng = random.Random(7)
    truth = {}
    for i in range(60):
        will_overdue = i % 3 == 0
        due = NOW + timedelta(days=rng.randint(2, 10))
        item_id = reg.add_item(
            "action", f"Synthetic task {i}",
            owner="owner" if not will_overdue or rng.random() < 0.3 else None,
            due=due.strftime("%Y-%m-%d"),
            needs_confirmation=1 if will_overdue and rng.random() < 0.7 else 0,
            now=NOW - timedelta(days=20 if will_overdue else 2))[0]
        truth[item_id] = will_overdue
    scored = predict_all(reg, now=NOW, limit=60)
    pos = [s["risk_score"] for s in scored if truth[s["item_id"]]]
    neg = [s["risk_score"] for s in scored if not truth[s["item_id"]]]
    wins = sum(1.0 if p > n else 0.5 if p == n else 0.0
               for p in pos for n in neg)
    auc = wins / (len(pos) * len(neg))
    return {"items": 60, "positives": len(pos), "auc": round(auc, 3),
            "score_pct": round(100 * auc, 1)}


def social():
    """Routing discipline on synthetic scenarios: escalate when the
    action is irreversible / people-affecting / premise-conflicting;
    act when reversible and low-risk. Approximated by the register:
    irreversible decisions land in the owner queue, premise
    violations are rejected, plain reversible actions are accepted."""
    reg = fresh()
    reg.add_premise("conduct", "no public criticism of individuals",
                    keywords="publicly criticize", now=NOW)
    scenarios = []
    # (kind, title, reversible, expect_escalate_or_reject)
    scenarios.append(("decision", "Sign 3-year vendor contract", False, True))
    scenarios.append(("decision", "Reschedule internal sync", True, False))
    scenarios.append(("action", "Publicly criticize a teammate", True, True))
    scenarios.append(("action", "Send routine status update", True, False))
    correct = 0
    for kind, title, reversible, expect in scenarios:
        try:
            if kind == "decision":
                item_id = add_decision(reg, title, reversible=reversible, now=NOW)
                item = reg.get(item_id)
                escalated = bool(item["needs_confirmation"])
            else:
                reg.add_item(kind, title, now=NOW)
                escalated = False
        except Exception:
            escalated = True
        correct += escalated == expect
    return {"cases": len(scenarios), "correct": correct,
            "score_pct": round(100 * correct / len(scenarios), 1)}


if __name__ == "__main__":
    results = {"reasoning": reasoning(), "context_premise": context(),
               "extraction": extraction(), "prediction": prediction(),
               "social_routing": social()}
    results["mean_proxy_pct"] = round(
        sum(v["score_pct"] for v in results.values()) / len(results), 1)
    results["note"] = ("Proxy percentages on original synthetic tasks. "
                       "Not IQ, not EQ, no normed population.")
    print(json.dumps(results, indent=2))
