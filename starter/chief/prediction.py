"""Prediction-weight constants and pure update math.

Extracted from core.py (external review, 2026-12-12: core.py had
grown to ~1,960 lines). This module is deliberately dependency-free:
it holds the hand-set initial weights, the online-update
hyper-parameters, and the pure functions that turn outcome samples
into bounded weight steps. Register access (reading/writing the
prediction_weights table, feature extraction, event logging) stays
in core.py, which re-exports these names so existing callers and
tests keep working unchanged.

Honest label, unchanged by the move: heuristic baseline, NOT a
trained model. Weights start hand-set and move online from observed
outcomes, slowly and bounded, so small samples cannot swing them.
"""
from __future__ import annotations

# Initial (hand-set) maximum contribution per feature. Live weights
# start here, are stored in prediction_weights, and move online from
# outcomes; predict_item always reads the current stored weights.
INITIAL_WEIGHTS = {
    "missing_due": 0.10, "overdue": 0.40, "due_soon": 0.20,
    "stale": 0.25, "blocked": 0.20, "needs_confirmation": 0.10,
    "missing_owner": 0.10, "no_events": 0.05,
    "label:overdue-risk": 0.15, "label:stale-risk": 0.15,
    "label:decision-pending": 0.15, "label:premise-violation": 0.15,
    # Context feature (2026-12-12): cosine similarity of the item's
    # label vector to past overdue items' vectors. Case-based, not
    # causal; overdue items are defined by their due dates, so this
    # feature can echo label patterns that correlate with lateness
    # without predicting it. Weight moves online like the rest.
    "similar_overdue": 0.15,
}
# Online-update hyper-parameters, chosen for small N: a tiny learning
# rate, shrinkage n/(n+50) so a handful of outcomes barely moves
# anything, L2 pull back toward the initial weights, and hard bounds
# [0, 2x initial] so no feature can dominate or flip sign.
WEIGHT_LEARNING_RATE = 0.02
WEIGHT_REGULARIZATION = 0.05
WEIGHT_SHRINKAGE_N0 = 50.0


def raw_score(strengths, weights):
    """Score 0..1 from feature strengths and current weights."""
    return min(1.0, sum(weights[f]["weight"] * v
                        for f, v in strengths.items()))


def compute_weight_steps(samples, weights,
                         learning_rate=WEIGHT_LEARNING_RATE,
                         regularization=WEIGHT_REGULARIZATION):
    """Pure gradient step: outcome samples -> {feature: new_weight}.

    samples: iterable of (y, strengths) with y in {0, 1} and
    strengths {feature: x in 0..1}. weights: {feature: {weight,
    initial, ...}}. Returns only features whose weight actually
    moves (>1e-12), each clipped to [0, 2x initial]. Gradient is on
    squared error, averaged over outcomes, shrunk by n/(n+50), and
    regularized toward the initial weights.
    """
    samples = list(samples)
    n = len(samples)
    if not n:
        return {}
    shrink = n / (n + WEIGHT_SHRINKAGE_N0)
    grad = {f: 0.0 for f in INITIAL_WEIGHTS}
    for y, strengths in samples:
        error = y - raw_score(strengths, weights)
        for f, v in strengths.items():
            grad[f] += error * v / n
    steps = {}
    for f, w in weights.items():
        step = learning_rate * shrink * (
            grad[f] - regularization * (w["weight"] - w["initial"]))
        new = min(2.0 * w["initial"], max(0.0, w["weight"] + step))
        if abs(new - w["weight"]) > 1e-12:
            steps[f] = new
    return steps
