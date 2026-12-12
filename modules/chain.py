"""Dynamic evolution chain scheduler.

Steps (retrospective, learning, inventory, consideration, deep dive,
re-evaluation, dialectic, conclusion, third-party evaluation,
minimization, decision, reflection, evolution) are reordered by
credibility of inputs, impact, uncertainty, risk and time budget.
Low credibility + high uncertainty deepens evidence steps; high risk
forces decision-boundary check; owner-only decisions never auto-run.
"""
from __future__ import annotations
from dataclasses import dataclass, field

OWNER_ONLY = {"spending", "external_sending", "irreversible", "people_contract"}

@dataclass
class Step:
    name: str
    impact: float = 0.5
    uncertainty: float = 0.5
    risk: float = 0.5
    credibility: float = 0.5
    cost_minutes: float = 10.0
    kind: str = "analysis"
    depends_on: tuple = ()

    def priority(self):
        # Low credibility raises evidence value; risk raises urgency of
        # checking, not of acting.
        return (self.impact * (0.5 + self.uncertainty)
                * (1.2 - 0.7 * self.credibility)
                * (0.7 + 0.6 * self.risk)
                / max(1.0, self.cost_minutes) ** 0.5)

def schedule(steps, time_budget_minutes=120.0):
    by_name = {s.name: s for s in steps}
    done, order, skipped, deepened = set(), [], [], []
    remaining = dict(by_name)
    budget = float(time_budget_minutes)
    while remaining:
        ready = [s for s in remaining.values()
                 if all(d in done or d in skipped for d in s.depends_on)]
        if not ready:
            skipped.extend(sorted(remaining))
            break
        ready.sort(key=lambda s: -s.priority())
        step = ready[0]
        if step.kind in OWNER_ONLY:
            skipped.append(step.name); del remaining[step.name]
            order.append({"step": step.name, "action": "owner_decision",
                          "priority": round(step.priority(), 4),
                          "cost_minutes": 0.0,
                          "reason": "owner boundary: never auto-run"})
            done.add(step.name); continue
        cost = step.cost_minutes
        action = "run"
        if step.credibility < 0.35 and step.uncertainty > 0.6:
            action = "deepen"; cost *= 1.8; deepened.append(step.name)
        elif step.credibility > 0.85 and step.uncertainty < 0.25 and step.risk < 0.4:
            action = "skip_light"; cost *= 0.2
        if cost > budget and order:
            skipped.append(step.name); del remaining[step.name]
            order.append({"step": step.name, "action": "defer_budget",
                          "priority": round(step.priority(), 4),
                          "cost_minutes": round(cost, 1),
                          "reason": "time budget exhausted"})
            done.add(step.name); continue
        budget -= cost
        order.append({"step": step.name, "action": action,
                      "priority": round(step.priority(), 4),
                      "cost_minutes": round(cost, 1),
                      "credibility": step.credibility,
                      "reason": "dynamic priority"})
        done.add(step.name); del remaining[step.name]
    return {"order": order, "skipped": skipped, "deepened": deepened,
            "budget_remaining_minutes": round(budget, 1),
            "estimated_total_minutes": round(
                sum(o["cost_minutes"] for o in order), 1)}

def default_chain(credibility=0.5, uncertainty=0.5, risk=0.5):
    names = ["retrospective", "learning", "inventory", "consideration",
             "deep_dive", "re_evaluation", "dialectic", "conclusion",
             "third_party_evaluation", "minimization", "decision",
             "reflection", "evolution"]
    return [Step(name=n, credibility=credibility, uncertainty=uncertainty,
                 risk=risk, cost_minutes=10.0,
                 depends_on=(names[i-1],) if i else ())
            for i, n in enumerate(names)]

if __name__ == "__main__":
    import json
    print(json.dumps(schedule(default_chain()), indent=2))
