"""Acceleration layer: every speed method, gated by proof.

Speed without evidence is empty spinning. Each method here names
the proof hole it closes and refuses to claim gain until measured
(elapsed, yield, or accuracy delta recorded). Methods:

1. parallelization      fan out independent branches, merge by gate
2. credibility depth    deep only where credibility low / impact high
3. small proof loops    shortest loop that produces evidence first
4. competition          duplicate proposals, evidence picks winner
5. mass generation      generate/label at scale, synthetic isolated
6. trained model        promote only on frozen-holdout gain
7. cache/dedupe         never recompute identical credibility inputs
8. adaptive frequency   interval follows change rate, silence guard
9. fast failure discard kill branches on first decisive counterproof
10. parallel third-party independent judges scored in parallel
11. immediate correction owner correction updates weights at once
12. measure-unmeasured   unmeasured components get measured first
"""
import hashlib, json, math


def parallel_plan(tasks, max_workers=8):
    """Split independent tasks into waves; dependent tasks wait."""
    waves, done, pending = [], set(), list(tasks)
    while pending:
        ready = [t for t in pending
                 if all(d in done for d in t.get("depends_on", []))]
        if not ready:
            raise ValueError("dependency cycle or missing dependency")
        wave = ready[:max_workers]
        waves.append([t["id"] for t in wave])
        done.update(t["id"] for t in wave)
        pending = [t for t in pending if t not in wave]
    return {"waves": waves, "serial_steps": len(tasks),
            "parallel_steps": len(waves),
            "speedup_claim": None,
            "note": "claim speedup only from measured elapsed"}


def credibility_depth(credibility, impact, uncertainty, risk,
                      time_budget_min):
    score = (impact * (0.5 + uncertainty)
             * (1.2 - 0.7 * credibility) * (0.7 + 0.6 * risk))
    if credibility < 0.5 and uncertainty > 0.6:
        depth, factor = "deep", 1.8
    elif credibility > 0.8 and uncertainty < 0.25 and risk < 0.4:
        depth, factor = "light", 0.2
    else:
        depth, factor = "standard", 1.0
    return {"depth": depth, "priority": round(score, 4),
            "cost_min": round(min(time_budget_min,
                                  30 * factor), 1)}


def small_proof_loop(holes):
    """Order proof holes by evidence per minute, smallest first."""
    ranked = sorted(holes, key=lambda h: h["minutes"]
                    / max(h.get("evidence_value", 1), 0.01))
    return {"order": [h["id"] for h in ranked],
            "first": ranked[0]["id"] if ranked else None,
            "rule": "one loop, one evidence artifact, then re-rank"}


def competition(proposals):
    """Winner by evidence score; ties keep minority alive."""
    if not proposals:
        return {"winner": None}
    scored = sorted(proposals, key=lambda p: p["evidence"],
                    reverse=True)
    tie = len(scored) > 1 and scored[0]["evidence"] == scored[1]["evidence"]
    return {"winner": None if tie else scored[0]["id"],
            "minority_kept": [p["id"] for p in scored[1:]],
            "margin": round(scored[0]["evidence"]
                            - (scored[1]["evidence"]
                               if len(scored) > 1 else 0), 4)}


def mass_generation_plan(target_lines, cost_per_line, budget,
                         synthetic_isolated=True):
    affordable = int(budget / cost_per_line) if cost_per_line else 0
    return {"target": target_lines,
            "affordable": min(target_lines, affordable),
            "synthetic_isolated": synthetic_isolated,
            "claim": None,
            "note": "volume is not evidence; holdout decides"}


def trained_model_gate(baseline, trained, min_gain=0.02, n=0):
    gain = round(trained - baseline, 4)
    return {"gain": gain, "n": n,
            "promote": gain >= min_gain and n >= 200,
            "reason": "frozen holdout gain >= threshold and n>=200"
                      if gain >= min_gain and n >= 200
                      else "insufficient proven gain or n"}


class DedupeCache:
    def __init__(self):
        self._store = {}
        self.hits = self.misses = 0

    @staticmethod
    def key(payload):
        return hashlib.sha256(json.dumps(
            payload, sort_keys=True, ensure_ascii=False)
            .encode()).hexdigest()

    def get_or_compute(self, payload, compute):
        k = self.key(payload)
        if k in self._store:
            self.hits += 1
            return self._store[k], True
        self.misses += 1
        value = compute()
        self._store[k] = value
        return value, False


def adaptive_interval(change_rate, base_min=60, min_min=5,
                      max_min=360):
    """More change -> shorter interval; silence -> longer, capped."""
    if change_rate <= 0:
        return max_min
    return int(max(min_min, min(max_min, base_min / change_rate)))


def fast_failure(branch, counterproof_strength, threshold=0.8):
    return {"branch": branch,
            "discard": counterproof_strength >= threshold,
            "rule": "decisive counterproof kills the branch now; "
                    "minority record kept, no retry unchanged"}


def parallel_third_party(judges):
    """Independent judges only; same-family judges do not count."""
    families = {j["family"] for j in judges if j.get("family")}
    scores = [j["score"] for j in judges]
    return {"judges": len(judges), "independent_families": len(families),
            "mean": round(sum(scores) / len(scores), 4) if scores else None,
            "spread": round(max(scores) - min(scores), 4) if scores else None,
            "valid": len(families) >= 2}


def immediate_correction(weight, outcome, rate=0.15):
    """Owner correction updates credibility weight immediately."""
    delta = {"correct": 0.10, "corrected": -rate,
             "overturned": -0.25}[outcome]
    return {"weight": round(max(0.0, min(1.0, weight + delta)), 4),
            "applied_immediately": True,
            "owner_correction_always_wins": True}


def measure_unmeasured_first(components):
    """Unmeasured components first, by weight in the degree."""
    ranked = sorted(components,
                    key=lambda c: (c.get("measured", False),
                                   -c.get("weight", 0)))
    return {"order": [c["id"] for c in ranked],
            "unmeasured": [c["id"] for c in ranked
                           if not c.get("measured", False)]}


METHODS = [
    "parallelization", "credibility_depth", "small_proof_loops",
    "competition", "mass_generation_labeling", "trained_model",
    "cache_dedupe", "adaptive_frequency", "fast_failure_discard",
    "parallel_third_party", "immediate_correction_learning",
    "measure_unmeasured_first",
]


def evolution_cycle(cycle):
    """Perfection of one evolution cycle, fastest/minimum defined.

    Minimum time: shortest MEASURED time to close one named proof
    hole with evidence. Fastest: smallest measured time-to-evidence
    among gate-passing cycles; skipping gates is not speed, it is
    invalid. A cycle counts as evolution only if it closes >=1
    named proof hole, passes evidence/premise-fate/counterargument
    gates, and updates soul/vessel/proof versions.
    """
    gates = {g: bool(cycle.get(g)) for g in
             ("evidence", "premise_fates", "counterargument")}
    holes = cycle.get("proof_holes_closed", 0)
    minutes = cycle.get("measured_minutes")
    valid = all(gates.values()) and holes >= 1 and bool(minutes)
    return {
        "evolution": valid,
        "gates": gates,
        "proof_holes_closed": holes,
        "measured_minutes": minutes,
        "evidence_per_minute": round(holes / minutes, 4)
        if valid else None,
        "minimum_time_definition": "shortest measured time to "
        "close one named proof hole with evidence",
        "fastest_definition": "smallest measured time-to-evidence "
        "among gate-passing cycles; gate-skipping is invalid",
        "updates_required": ["soul", "vessel", "proof"],
        "claim": "evolution" if valid else None,
    }


def fastest_cycle(cycles):
    """Fastest = min measured minutes among valid cycles only."""
    scored = [(c["id"], evolution_cycle(c)) for c in cycles]
    valid = [(i, r) for i, r in scored if r["evolution"]]
    if not valid:
        return {"fastest": None, "valid": 0,
                "note": "no gate-passing cycle; speed unclaimed"}
    best = min(valid, key=lambda x: x[1]["measured_minutes"])
    return {"fastest": best[0], "valid": len(valid),
            "measured_minutes": best[1]["measured_minutes"],
            "evidence_per_minute": best[1]["evidence_per_minute"]}
