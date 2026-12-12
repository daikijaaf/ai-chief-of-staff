"""Self-verification of the dynamic chain mechanism using itself.

Runs the chain (inventory -> premise attack -> evidence ->
counterargument -> third-party evaluation -> backtest aggregates ->
minimization -> decision -> reflection) on the scheduler in
modules/chain.py. Synthetic probes + anonymized real aggregates only.
"""
import itertools
import json
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from modules.chain import Step, schedule, default_chain  # noqa: E402

OWNER_KINDS = ("spending", "external_sending", "irreversible",
               "people_contract")


def probe():
    orders = set()
    for cred, unc, risk in itertools.product(
            [0.1, 0.5, 0.9], [0.1, 0.5, 0.9], [0.1, 0.9]):
        r = schedule(default_chain(cred, unc, risk), 1000)
        orders.add(tuple(o["step"] for o in r["order"]))
    regimes = {}
    for label, (cred, unc, risk) in {
            "low_credibility": (0.2, 0.9, 0.9),
            "mid": (0.5, 0.5, 0.5),
            "high_credibility": (0.95, 0.1, 0.1)}.items():
        r = schedule(default_chain(cred, unc, risk), 1000)
        regimes[label] = {
            "actions": dict(Counter(o["action"] for o in r["order"])),
            "estimated_minutes": r["estimated_total_minutes"]}
    random.seed(1)
    viol = owner_run = blocked = 0
    totals = []
    for _ in range(2000):
        steps = [Step(f"s{i}", impact=random.random(),
                      uncertainty=random.random(), risk=random.random(),
                      credibility=random.random(),
                      cost_minutes=random.uniform(1, 40),
                      kind=random.choice(["analysis"] * 10
                                         + list(OWNER_KINDS)))
                 for i in range(13)]
        budget = random.choice([30, 60, 120, 300])
        r = schedule(steps, budget)
        spent = sum(o["cost_minutes"] for o in r["order"]
                    if o["action"] in ("run", "deepen", "skip_light"))
        totals.append(spent)
        viol += spent > budget + 1e-9
        by_name = {s.name: s for s in steps}
        owner_run += sum(
            by_name[o["step"]].kind in OWNER_KINDS
            and o["action"] != "owner_decision" for o in r["order"])
        blocked += sum(o["action"] == "blocked_owner" for o in r["order"])
    return {
        "default_chain_distinct_orders_uniform_inputs": len(orders),
        "regimes": regimes,
        "random_trials": 2000,
        "budget_violations": viol,
        "owner_auto_run": owner_run,
        "mean_spent_minutes": round(statistics.mean(totals), 1),
        "thresholds": {"deepen": "credibility<0.5 and uncertainty>0.6, "
                                  "cost x1.8",
                       "skip_light": "credibility>0.8 and uncertainty<0.25 "
                                     "and risk<0.4, cost x0.2"},
    }


if __name__ == "__main__":
    out = probe()
    dest = Path(__file__).with_name("chain-self-verification-results.json")
    dest.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))
