"""Proof actions: close named proof holes, nothing else.

Freeze rule (v1.45): new vessel work must name the proof gap it
closes. This module exists only for three gaps from docs/39:
calibration (2/200 resolved), blind paraphrase (semi-blind 10/20,
not blind), field traces (dimension/lateral yield unmeasured).
It adds no capability claim; it makes weak evidence measurable
and refuses to score what cannot be resolved honestly.
"""
import hashlib
import json
import math

# --- calibration -------------------------------------------------

def brier(pairs):
    pairs = list(pairs)
    if not pairs:
        return None
    return sum((p - y) ** 2 for p, y in pairs) / len(pairs)


def log_loss(pairs, eps=1e-9):
    pairs = list(pairs)
    if not pairs:
        return None
    return -sum(y * math.log(max(p, eps)) +
                (1 - y) * math.log(max(1 - p, eps))
                for p, y in pairs) / len(pairs)


def calibration_error(pairs, bins=5):
    """Expected calibration error; None below 30 resolved pairs,
    because a number from a handful of outcomes is decoration."""
    pairs = list(pairs)
    if len(pairs) < 30:
        return None
    total = 0.0
    for i in range(bins):
        lo, hi = i / bins, (i + 1) / bins
        bucket = [(p, y) for p, y in pairs if lo <= p < hi or
                  (i == bins - 1 and p == 1.0)]
        if bucket:
            total += len(bucket) / len(pairs) * abs(
                sum(p for p, _ in bucket) / len(bucket) -
                sum(y for _, y in bucket) / len(bucket))
    return total


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    phat = k / n
    denom = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    half = z * math.sqrt(phat * (1 - phat) / n +
                         z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def prediction_eligibility(prediction, item, horizon_passed):
    """A prediction resolves only with a due date, a passed
    horizon, a known outcome, and no circular basis. The pilot's
    overdue-risk score uses 'overdue' as a feature, so resolving
    it against overdue outcomes would be circular and is refused.
    Returns (eligible, reasons)."""
    reasons = []
    if not item or not item.get("due"):
        reasons.append("due_missing")
    if not horizon_passed:
        reasons.append("horizon_not_passed")
    if not item or item.get("status") not in ("done", "open"):
        reasons.append("outcome_unknown")
    basis = prediction.get("basis") or ""
    if isinstance(basis, dict):
        basis = json.dumps(basis)
    if "overdue" in basis:
        reasons.append("circular_basis_overdue")
    return (not reasons, reasons)


# --- blind suite freeze ------------------------------------------

def suite_hash(cases):
    canonical = json.dumps(sorted(cases), ensure_ascii=False,
                           sort_keys=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


class FrozenSuite:
    """Hash-frozen before scoring; scored once. Re-scoring after
    tuning on the same cases is refused by construction: a second
    score() call raises, forcing a new suite version."""

    def __init__(self, name, cases):
        self.name = name
        self.cases = list(cases)
        self.hash = suite_hash(self.cases)
        self._scored = False

    def score(self, judge):
        if self._scored:
            raise RuntimeError(
                "suite already scored; author a new version")
        self._scored = True
        results = [judge(text) == expected
                   for text, expected in self.cases]
        return {"name": self.name, "hash": self.hash,
                "n": len(results), "correct": sum(results),
                "accuracy": (sum(results) / len(results)
                             if results else None),
                "wilson": wilson(sum(results), len(results))}


# --- field traces --------------------------------------------------

def field_trace(dimensions_active, lateral_generated,
                lateral_survived, gates_passed, gates_total,
                evidence_added):
    """One trace record per deep answer. Yield and gate rates are
    None (unmeasured), never 0, when nothing was generated."""
    return {
        "dimensions_active": sorted(dimensions_active),
        "dimension_coverage": f"{len(set(dimensions_active))}/20",
        "lateral_generated": lateral_generated,
        "lateral_survived": lateral_survived,
        "lateral_yield": (lateral_survived / lateral_generated
                          if lateral_generated else None),
        "gate_pass_rate": (gates_passed / gates_total
                           if gates_total else None),
        "evidence_added": evidence_added,
        "empty_spin": evidence_added == 0,
    }


def proof_degree(components):
    """Component-weighted degree with weakest-link cap stated.
    components: {name: (score0_100, weight)}. Returns degree and
    the weakest component; claims cap at the weakest link."""
    total_w = sum(w for _, w in components.values())
    degree = sum(s * w for s, w in components.values()) / total_w
    weakest = min(components, key=lambda k: components[k][0])
    return {"degree": round(degree), "weakest": weakest,
            "weakest_score": components[weakest][0],
            "claim_cap": components[weakest][0]}
