"""15-minute proof sprint: parallel proof, no inflated degree.

Owner instruction: accelerate proof, doable in 15 minutes, budget
up to $50. This module makes the sprint executable and honest:
all proof components run in parallel waves (inflight up to 50),
spend is ledgered against a hard cap, proxy/third-party labels
never count as human gold, and the degree only moves when a
component score is backed by frozen, leakage-audited evidence.
"""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

TIME_BUDGET_S = 900          # 15 minutes, hard
BUDGET_CAP_USD = 50.0        # owner-authorized cap for the sprint
MAX_INFLIGHT = 50

# Proof components and weights (docs/39). Score 0-100 each.
COMPONENTS = {
    "synthetic": 0.12, "holdout_discipline": 0.13,
    "real_chat": 0.20, "human_gold": 0.15,
    "calibration": 0.15, "paraphrase": 0.10,
    "japanese": 0.10, "trained_synthetic": 0.05,
}
BASELINE = {"synthetic": 70, "holdout_discipline": 75,
            "real_chat": 0, "human_gold": 4, "calibration": 1,
            "paraphrase": 50, "japanese": 49,
            "trained_synthetic": 40}   # degree 31 (docs/39-42)


class BudgetExceeded(Exception):
    pass


class SprintLedger:
    def __init__(self, cap_usd=BUDGET_CAP_USD):
        self.cap = cap_usd
        self.spent = 0.0
        self.entries = []

    def spend(self, usd, what):
        if self.spent + usd > self.cap:
            raise BudgetExceeded(
                f"{what}: ${usd} would exceed cap ${self.cap}")
        self.spent += usd
        self.entries.append({"usd": usd, "what": what})
        return self.spent


def sprint_plan():
    """Minute-by-minute plan fitting the 15-minute budget."""
    return [
        {"min": "0-2", "wave": "inventory+freeze",
         "work": "hash-freeze suites/packs, leakage audit, "
                 "all-data inventory aggregates"},
        {"min": "2-8", "wave": "parallel-measure",
         "work": "inflight<=50: real-chat yield proxy, Japanese, "
                 "paraphrase semi-blind, prediction non-circular, "
                 "link hit-rate proxy, trained-model eval, "
                 "third-party proxy judges (synthetic only)"},
        {"min": "8-11", "wave": "adjudicate",
         "work": "premise fates, proxy-vs-human separation, "
                 "degree recompute, weakest-link cap"},
        {"min": "11-15", "wave": "reflect",
         "work": "tests, anonymization grep, commit+push, "
                 "soul/memory/skill update, elapsed+estimate"},
    ]


def run_parallel(jobs, max_inflight=MAX_INFLIGHT,
                 time_budget_s=TIME_BUDGET_S):
    """jobs: {name: callable()->result}. Returns results+timing.
    Failures are recorded, never hidden; overruns are flagged."""
    start = time.time()
    results, errors = {}, {}
    with ThreadPoolExecutor(max_workers=max_inflight) as ex:
        futs = {ex.submit(fn): name for name, fn in jobs.items()}
        for fut in as_completed(futs):
            name = futs[fut]
            try:
                results[name] = fut.result()
            except Exception as e:  # recorded, not swallowed
                errors[name] = f"{type(e).__name__}: {e}"
    elapsed = time.time() - start
    return {"results": results, "errors": errors,
            "elapsed_s": round(elapsed, 3),
            "within_15min": elapsed <= time_budget_s,
            "jobs": len(jobs), "max_inflight": max_inflight}


def recompute_degree(scores):
    """scores: component->0..100, evidence-backed only.
    Unknown components keep baseline; proxy labels cannot raise
    human_gold or real_chat (enforced by caller contract here:
    those two only move with human-labeled evidence flag)."""
    merged = dict(BASELINE)
    for k, v in scores.items():
        if k not in COMPONENTS:
            raise KeyError(f"unknown component {k}")
        if not 0 <= v <= 100:
            raise ValueError(f"{k} score out of range")
        merged[k] = v
    degree = sum(merged[k] * w for k, w in COMPONENTS.items())
    weakest = min(merged, key=lambda k: merged[k])
    return {"degree": round(degree), "raw": round(degree, 2),
            "components": merged, "weakest": weakest,
            "claim_cap": merged[weakest] / 100.0}


def proxy_guard(component, evidence_kind):
    """Proxy/third-party/synthetic evidence never raises the
    human-evidence components. Returns allowed bool + reason."""
    if component in ("human_gold", "real_chat") and \
            evidence_kind != "human_labeled":
        return (False, f"{evidence_kind} cannot raise {component}; "
                       "human labels required")
    if component == "calibration" and \
            evidence_kind != "resolved_outcomes":
        return (False, "calibration needs resolved outcomes")
    return (True, "evidence kind matches component")
