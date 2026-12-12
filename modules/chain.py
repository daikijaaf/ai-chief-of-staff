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
import math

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

    def __post_init__(self):
        for f in ("impact", "uncertainty", "risk", "credibility"):
            v = getattr(self, f)
            if not 0.0 <= v <= 1.0:
                raise ValueError(f"{f} must be in [0,1], got {v}")
        if not math.isfinite(self.cost_minutes) or self.cost_minutes < 0:
            raise ValueError("cost_minutes must be finite and >= 0")
        self.kind = str(self.kind).strip().lower()

    def priority(self):
        # Low credibility raises evidence value; risk raises urgency of
        # checking, not of acting.
        return (self.impact * (0.5 + self.uncertainty)
                * (1.2 - 0.7 * self.credibility)
                * (0.7 + 0.6 * self.risk)
                / max(1.0, self.cost_minutes) ** 0.5)

def schedule(steps, time_budget_minutes=180.0):
    if not math.isfinite(time_budget_minutes) or time_budget_minutes < 0:
        raise ValueError("time_budget_minutes must be finite and >= 0")
    names = [s.name for s in steps]
    if len(names) != len(set(names)):
        raise ValueError("duplicate step names")
    by_name = {s.name: s for s in steps}
    done, order, skipped, deepened = set(), [], [], []
    blocked = set()  # dependents of owner decisions never auto-run
    remaining = dict(by_name)
    budget = float(time_budget_minutes)
    while remaining:
        ready = [s for s in remaining.values()
                 if all(d in done or d in skipped for d in s.depends_on)]
        if not ready:
            for name in sorted(remaining):
                skipped.append(name)
                order.append({"step": name, "action": "blocked_dependency",
                              "priority": round(remaining[name].priority(), 4),
                              "cost_minutes": 0.0,
                              "reason": "missing or cyclic dependency"})
            break
        ready.sort(key=lambda s: -s.priority())
        step = ready[0]
        if any(d in blocked for d in step.depends_on):
            skipped.append(step.name); del remaining[step.name]
            order.append({"step": step.name, "action": "blocked_owner",
                          "priority": round(step.priority(), 4),
                          "cost_minutes": 0.0,
                          "reason": "depends on owner decision not yet made"})
            blocked.add(step.name); done.add(step.name); continue
        if step.kind in OWNER_ONLY:
            skipped.append(step.name); del remaining[step.name]
            order.append({"step": step.name, "action": "owner_decision",
                          "priority": round(step.priority(), 4),
                          "cost_minutes": 0.0,
                          "reason": "owner boundary: never auto-run"})
            done.add(step.name); blocked.add(step.name); continue
        cost = step.cost_minutes
        action = "run"
        if step.credibility < 0.5 and step.uncertainty > 0.6:
            action = "deepen"; cost *= 1.8; deepened.append(step.name)
        elif step.credibility > 0.8 and step.uncertainty < 0.25 and step.risk < 0.4:
            action = "skip_light"; cost *= 0.2
        if action == "deepen" and cost > budget >= step.cost_minutes:
            action, cost = "run", step.cost_minutes
            deepened.remove(step.name)
        if cost > budget:
            skipped.append(step.name); del remaining[step.name]
            order.append({"step": step.name, "action": "defer_budget",
                          "priority": round(step.priority(), 4),
                          "cost_minutes": round(cost, 1),
                          "reason": "time budget exhausted"})
            done.add(step.name); blocked.add(step.name); continue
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
    deps = {"retrospective": (), "learning": (), "inventory": (),
            "consideration": ("inventory", "retrospective"),
            "deep_dive": ("consideration",),
            "re_evaluation": ("dialectic", "learning"),
            "dialectic": ("deep_dive",),
            "conclusion": ("re_evaluation",),
            "third_party_evaluation": ("conclusion",),
            "minimization": ("conclusion",),
            "decision": ("third_party_evaluation", "minimization"),
            "reflection": ("decision",), "evolution": ("reflection",)}
    return [Step(name=n, credibility=credibility, uncertainty=uncertainty,
                 risk=risk, cost_minutes=10.0, depends_on=deps[n])
            for n in names]

if __name__ == "__main__":
    import json
    print(json.dumps(schedule(default_chain()), indent=2))
