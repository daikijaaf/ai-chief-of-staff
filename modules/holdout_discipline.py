"""Standalone competition / holdout discipline. Stdlib only.

Mass generation + testing each candidate at alpha=0.05 manufactures
false discoveries (~21.6 per no-signal world of 432 tests, measured).
This module: multiple-comparison correction, split validation, and
one-time confirmation against a hash-frozen holdout.

    from holdout_discipline import bonferroni, benjamini_hochberg, ClaimRegistry
    bonferroni([0.01, 0.04, 0.2])            # [True, False, False] at alpha .05
    reg = ClaimRegistry()
    reg.register("extractor-v2", holdout_ids=["h1", "h2"])
    reg.confirm("extractor-v2", ["h1", "h2"], {"f1": 0.89})   # once only
    reg.confirm("extractor-v2", ["h1", "h2"], {"f1": 0.91})   # raises
"""
from __future__ import annotations
import hashlib, json, random


def bonferroni(pvalues, alpha=0.05):
    n = max(1, len(pvalues))
    return [p <= alpha / n for p in pvalues]


def benjamini_hochberg(pvalues, q=0.05):
    n = len(pvalues)
    order = sorted(range(n), key=lambda i: pvalues[i])
    keep = [False] * n
    threshold_rank = 0
    for rank, i in enumerate(order, 1):
        if pvalues[i] <= q * rank / n:
            threshold_rank = rank
    for rank, i in enumerate(order, 1):
        if rank <= threshold_rank:
            keep[i] = True
    return keep


def expected_false_discoveries(n_tests, alpha=0.05):
    return round(n_tests * alpha, 2)


def validate_split(tuning_ids, holdout_ids):
    overlap = sorted(set(tuning_ids) & set(holdout_ids))
    return {"ok": not overlap, "overlap": overlap,
            "tuning": len(set(tuning_ids)), "holdout": len(set(holdout_ids))}


def no_signal_worlds(n_worlds=40, n_tests=432, alpha=0.05, seed=42):
    """Simulate pure-noise worlds: naive testing vs BH correction."""
    rng = random.Random(seed)
    naive, corrected = [], []
    for _ in range(n_worlds):
        ps = [rng.random() for _ in range(n_tests)]
        naive.append(sum(p <= alpha for p in ps))
        corrected.append(sum(benjamini_hochberg(ps, alpha)))
    return {"worlds": n_worlds, "tests_per_world": n_tests,
            "naive_false_per_world": round(sum(naive) / n_worlds, 2),
            "bh_false_per_world": round(sum(corrected) / n_worlds, 2)}


def _hash_ids(ids):
    return hashlib.sha256(json.dumps(sorted(map(str, ids))).encode()).hexdigest()


class ClaimRegistry:
    """Freeze a claim against a holdout hash; confirm exactly once.
    Re-registering, swapping the holdout, or re-confirming raises:
    re-testing until it passes is selection, not confirmation."""

    def __init__(self):
        self.claims = {}

    def register(self, claim_key, holdout_ids):
        if claim_key in self.claims:
            raise ValueError(f"claim already registered: {claim_key}")
        self.claims[claim_key] = {"holdout_hash": _hash_ids(holdout_ids),
                                  "confirmed": False, "result": None}
        return self.claims[claim_key]["holdout_hash"]

    def confirm(self, claim_key, holdout_ids, result):
        c = self.claims.get(claim_key)
        if c is None:
            raise KeyError(f"unregistered claim: {claim_key}")
        if c["confirmed"]:
            raise ValueError("already confirmed once; further tests are selection")
        if _hash_ids(holdout_ids) != c["holdout_hash"]:
            raise ValueError("holdout changed since freeze")
        c["confirmed"] = True
        c["result"] = result
        return result
