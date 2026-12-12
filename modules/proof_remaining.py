"""Remaining-proof gates: measure what is measurable, refuse proxy inflation.

Strict evolution: a claim moves only on independent, falsifiable evidence.
Human labels, real-chat precision, link hit rate and happiness cannot be
raised by proxy/synthetic/third-party judging.
"""
from __future__ import annotations

PROXY_FORBIDDEN = {"human_labels", "real_chat_precision", "link_hit_rate",
                   "happiness", "calibration"}


def claim_allowed(metric: str, evidence_kind: str, n: int) -> dict:
    if metric in PROXY_FORBIDDEN and evidence_kind != "human_gold":
        return {"allowed": False, "reason": "proxy cannot raise this metric"}
    if n <= 0:
        return {"allowed": False, "reason": "no evidence"}
    return {"allowed": True, "reason": "independent evidence present"}


def short_prediction_ok(horizon_days: float, resolvable: bool) -> bool:
    """Only 1-7 day, binary-resolvable predictions enter calibration."""
    return resolvable and 1 <= horizon_days <= 7


def calibration_bins(pairs):
    """pairs: (predicted_prob, outcome 0/1). Returns bins + Brier or None."""
    pairs = list(pairs)
    if not pairs:
        return {"n": 0, "brier": None, "bins": []}
    brier = sum((p - y) ** 2 for p, y in pairs) / len(pairs)
    bins = []
    for lo in (0.0, 0.25, 0.5, 0.75):
        sel = [(p, y) for p, y in pairs if lo <= p < lo + 0.25 or (lo == 0.75 and p == 1.0)]
        bins.append({"lo": lo, "n": len(sel),
                     "mean_pred": round(sum(p for p, _ in sel) / len(sel), 4) if sel else None,
                     "rate": round(sum(y for _, y in sel) / len(sel), 4) if sel else None})
    return {"n": len(pairs), "brier": round(brier, 4), "bins": bins}


def credibility_calibration(records):
    """records: (credibility, correct 0/1). Unmeasured stays None, never 0."""
    return calibration_bins(records)


def link_hit_rate(correct: int, incorrect: int):
    total = correct + incorrect
    if total == 0 or correct == 0:
        return None  # unidentifiable without recorded correct outcomes
    return round(correct / total, 4)


def queue_completeness(total: int, missing_due: int, missing_source: int) -> dict:
    if total <= 0:
        return {"due_complete": None, "source_complete": None}
    return {"due_complete": round(1 - missing_due / total, 4),
            "source_complete": round(1 - missing_source / total, 4)}


def happiness_proxy(validated: int):
    return None if validated == 0 else validated
