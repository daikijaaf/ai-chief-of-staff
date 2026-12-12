"""Calibration tracker (v1.20, competition entry 2026-12-12).

The predictor must not grade its own homework. This module is the
separate scorer: it reads the append-only prediction log, waits for
outcomes to mature, and reports Brier score and calibration error
per confidence bucket. It never writes predictions and never
adjusts weights; weight updates stay in core.update_weights behind
their own outcome-count gate.

Scoring rules match prediction_backtest: only predictions recorded
strictly before the outcome moment count (later ones are hindsight,
excluded and counted), and per item the earliest qualifying
prediction is used so repeated logging cannot inflate the sample.

Honesty gates from the competition entry: below 100 resolved
predictions the predictor's trust is capped at 0.5; "proven"
requires >=200 resolved and calibration error < 0.1. Until then the
status says unproven, however good the point estimate looks.
"""
from __future__ import annotations

from .core import OPEN_STATUSES, _item_outcome, parse_dt, due_deadline, utcnow

BUCKETS = [(i / 10, (i + 1) / 10) for i in range(10)]
TRUST_CAP_RESOLVED = 100
PROVEN_RESOLVED = 200
PROVEN_MAX_CALIBRATION_ERROR = 0.1


def scored_predictions(register, now=None):
    """[(score, outcome)] for earliest pre-outcome prediction per
    item, plus exclusion count. Read-only."""
    now = now or utcnow()
    rows = [dict(r) for r in register.conn.execute(
        "SELECT * FROM predictions ORDER BY id")]
    earliest, excluded = {}, 0
    for row in rows:
        item = register.get(row["item_id"])
        if item is None:
            excluded += 1
            continue
        outcome = _item_outcome(item, now)
        if outcome is None:
            excluded += 1
            continue
        y, as_of = outcome
        due = due_deadline(item["due"])
        outcome_moment = due if (item["status"] in OPEN_STATUSES
                                 and due) else as_of
        predicted_at = parse_dt(row["predicted_at"])
        if predicted_at is None or predicted_at >= outcome_moment:
            excluded += 1
            continue
        if row["item_id"] not in earliest:
            earliest[row["item_id"]] = (float(row["score"]), int(y))
    return list(earliest.values()), excluded, len(rows)


def calibration_report(register, now=None):
    """Brier score + per-bucket calibration, anonymized (counts and
    rates only, no item text)."""
    samples, excluded, logged = scored_predictions(register, now=now)
    n = len(samples)
    brier = (round(sum((s - y) ** 2 for s, y in samples) / n, 4)
             if n else None)
    # Baseline: always predicting the base rate. A predictor that
    # cannot beat this has no skill, whatever its Brier looks like.
    base_rate = round(sum(y for _, y in samples) / n, 4) if n else None
    baseline_brier = (round(sum((base_rate - y) ** 2
                                 for _, y in samples) / n, 4)
                      if n else None)
    buckets, ece = [], 0.0
    for lo, hi in BUCKETS:
        in_bucket = [(s, y) for s, y in samples
                     if lo <= s < hi or (hi == 1.0 and s == 1.0)]
        if not in_bucket:
            buckets.append({"range": f"{lo:.1f}-{hi:.1f}", "n": 0,
                            "mean_predicted": None,
                            "observed_rate": None, "gap": None})
            continue
        mean_pred = sum(s for s, _ in in_bucket) / len(in_bucket)
        observed = sum(y for _, y in in_bucket) / len(in_bucket)
        gap = abs(mean_pred - observed)
        ece += gap * len(in_bucket) / n
        buckets.append({"range": f"{lo:.1f}-{hi:.1f}",
                        "n": len(in_bucket),
                        "mean_predicted": round(mean_pred, 4),
                        "observed_rate": round(observed, 4),
                        "gap": round(gap, 4)})
    ece = round(ece, 4) if n else None
    proven = bool(n >= PROVEN_RESOLVED and ece is not None
                  and ece < PROVEN_MAX_CALIBRATION_ERROR)
    return {
        "predictions_logged": logged,
        "resolved": n,
        "excluded_hindsight_or_unknown": excluded,
        "brier": brier,
        "base_rate": base_rate,
        "baseline_brier": baseline_brier,
        "beats_base_rate": (bool(brier < baseline_brier)
                            if n else None),
        "calibration_error_ece": ece,
        "buckets": buckets,
        "predictor_trust_cap": 0.5 if n < TRUST_CAP_RESOLVED else 1.0,
        "status": "proven" if proven else "unproven",
        "proven_requires": f">={PROVEN_RESOLVED} resolved and "
                           f"calibration error < "
                           f"{PROVEN_MAX_CALIBRATION_ERROR}",
        "note": "separate scorer: predictor never grades itself; "
                "small resolved counts are not calibration proof",
    }
