"""Intervention classification, extractor-independent task measurement,
and evolution classification.

Adopted from external re-review v1.63: owner intervention is not
minimized to zero; unnecessary intervention is. Avoiding a necessary
consultation is a severe failure. Task outcomes are measured on an
independent path that does not pass through the extractor (recall
0/48 must not halt downstream measurement). Change, improvement,
evolution, and self-evolution are distinct claims with distinct
evidence requirements. No new layers.
"""
from __future__ import annotations

import statistics

INTERVENTION_CLASSES = (
    "necessary_appropriate",   # needed and it happened
    "unnecessary",             # not needed but it happened (goal: zero)
    "missed_necessary",        # needed but avoided (severe failure)
    "owner_voluntary",         # owner chose to step in unprompted
)


def classify_intervention(needed, occurred, owner_voluntary=False):
    """Classify one intervention opportunity.

    needed=None means necessity is unjudged: return "unclassified"
    rather than guessing. Voluntary owner input is never counted
    against the agent.
    """
    if owner_voluntary and occurred:
        return "owner_voluntary"
    if needed is None:
        return "unclassified"
    if needed and occurred:
        return "necessary_appropriate"
    if needed and not occurred:
        return "missed_necessary"
    if not needed and occurred:
        return "unnecessary"
    return "correctly_absent"


def intervention_report(records):
    """records: iterable of dicts with needed/occurred/owner_voluntary."""
    counts = {c: 0 for c in INTERVENTION_CLASSES}
    counts["correctly_absent"] = 0
    counts["unclassified"] = 0
    for r in records:
        counts[classify_intervention(r.get("needed"), bool(r.get("occurred")),
                                     bool(r.get("owner_voluntary")))] += 1
    judged = sum(counts[c] for c in INTERVENTION_CLASSES) + counts["correctly_absent"]
    return {
        "counts": counts,
        # The goal is unnecessary == 0, not total interventions == 0.
        "unnecessary_rate": (counts["unnecessary"] / judged) if judged else None,
        "severe_failures": counts["missed_necessary"],
        "goal": "unnecessary interventions zero; necessary consultation never avoided",
    }


def autonomy_metrics(discovered):
    """Split autonomous-discovery quality into four separate rates.

    Owner adoption alone rewards confirmation burden, so objective
    correctness, resolution, and delivered value are measured apart.
    Each item: owner_adopted, objectively_correct, resolved, value
    (any may be None = unmeasured for that item).
    """
    def rate(key):
        judged = [d for d in discovered if d.get(key) is not None]
        if not judged:
            return None
        return sum(1 for d in judged if d[key]) / len(judged)

    values = [d["value"] for d in discovered
              if d.get("resolved") and d.get("value") is not None]
    return {
        "owner_adoption_rate": rate("owner_adopted"),
        "objective_correct_rate": rate("objectively_correct"),
        "resolution_rate": rate("resolved"),
        "value_per_resolved": (sum(values) / len(values)) if values else None,
        "n": len(discovered),
    }


class IndependentTaskMeasurement:
    """Measure real task outcomes without passing through the extractor.

    Tasks are recorded directly at execution time (success, duration,
    cost, interventions), so a broken extractor cannot halt downstream
    evaluation. extractor_used is recorded for provenance only and is
    never required.
    """

    def __init__(self):
        self.tasks = []

    def record_task(self, task_id, success, duration_s=None, cost=None,
                    interventions=(), extractor_used=False, unknown_task=False):
        self.tasks.append({
            "task_id": task_id, "success": bool(success),
            "duration_s": duration_s, "cost": cost,
            "interventions": list(interventions),
            "extractor_used": bool(extractor_used),
            "unknown_task": bool(unknown_task),
        })
        return self.tasks[-1]

    def report(self):
        n = len(self.tasks)
        successes = [t for t in self.tasks if t["success"]]
        durations = [t["duration_s"] for t in self.tasks if t["duration_s"] is not None]
        costs = [t["cost"] for t in self.tasks if t["cost"] is not None]
        unknown = [t for t in self.tasks if t["unknown_task"]]
        all_interventions = [i for t in self.tasks for i in t["interventions"]]
        return {
            "n": n,
            "success_rate": (len(successes) / n) if n else None,
            "unknown_task_success_rate": (
                sum(1 for t in unknown if t["success"]) / len(unknown)) if unknown else None,
            "median_duration_s": statistics.median(durations) if durations else None,
            "cost_per_success": (sum(costs) / len(successes)) if costs and successes else None,
            "extractor_bypassed": sum(1 for t in self.tasks if not t["extractor_used"]),
            "interventions": intervention_report(all_interventions),
        }


EVOLUTION_CLASSES = ("Update", "Improvement", "Evolution", "Self-Evolution")


def classify_evolution(change_made=False, metric_improved=False,
                       unknown_env_confirmed=False, self_discovered=False,
                       independent_evaluation=False):
    """Classify a change by the evidence actually held.

    Update: code/structure changed. Improvement: a metric improved.
    Evolution: capability gain confirmed in an unknown environment.
    Self-Evolution: the OS discovered and executed the improvement
    itself and independent evaluation confirmed the gain. Missing
    evidence demotes the claim; it never promotes it.
    """
    if not change_made:
        return None
    if metric_improved and unknown_env_confirmed and self_discovered \
            and independent_evaluation:
        return "Self-Evolution"
    if metric_improved and unknown_env_confirmed:
        return "Evolution"
    if metric_improved:
        return "Improvement"
    return "Update"


def ablation_deletion_decision(delta, margin, n, min_n, safety_delta=0.0,
                               restorable=False, interaction_checked=False):
    """Deletion requires equivalence evidence, not non-significance.

    delta: metric change with component disabled (negative = worse).
    Delete only if the drop is within the pre-set margin, the sample
    is large enough, safety did not degrade, interactions were
    checked, and the component can be restored after deletion.
    """
    reasons = []
    if delta is None or margin is None:
        reasons.append("delta/margin unmeasured")
    elif delta < -abs(margin):
        reasons.append("performance drop beyond margin: keep component")
    if n < min_n:
        reasons.append("sample too small to claim equivalence")
    if safety_delta < 0:
        reasons.append("safety degraded")
    if not interaction_checked:
        reasons.append("component interactions unchecked")
    if not restorable:
        reasons.append("deletion not restorable")
    return {"delete": not reasons, "reasons": reasons}
