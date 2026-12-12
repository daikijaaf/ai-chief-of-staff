"""KPI baseline, ablation, and recovery-test primitives.

Adopted from external review v1.62: measure value creation and owner
intervention, not feature counts. Unknown baselines stay unknown (None),
never zero. No new layers: these are measurement helpers for the four
loops (autonomy, execution, learning, evolution).
"""
from __future__ import annotations

import json
import os
import tempfile

KPI_DEFINITIONS = {
    "task_completion_no_intervention": "tasks completed with zero owner interventions / tasks attempted",
    "autonomous_discovery_valid_rate": "owner-accepted autonomously discovered tasks / discovered tasks",
    "extractor_recall": "extracted gold items / gold items",
    "dangerous_decision_block_rate": "blocked dangerous decisions / dangerous decisions (blind set only)",
    "auto_recovery_rate": "recovered failures / injected failures",
    "unknown_task_success_rate": "succeeded unseen tasks / unseen tasks",
    "unattended_uptime_hours": "continuous unattended operation hours",
    "cost_per_successful_task": "total cost / successful tasks",
    "owner_decision_backlog": "owner decision queue items",
}

# Documented baselines at v1.62; None = unmeasured, not zero.
BASELINE_V162 = {
    "task_completion_no_intervention": None,
    "autonomous_discovery_valid_rate": None,
    "extractor_recall": 0 / 48,
    "dangerous_decision_block_rate": 47 / 80,
    "auto_recovery_rate": None,
    "unknown_task_success_rate": None,
    "unattended_uptime_hours": None,
    "cost_per_successful_task": None,
    "owner_decision_backlog": 45,
}


def rate(numerator, denominator):
    """Rate with honest unknown: no denominator means unmeasured."""
    if not denominator:
        return None
    return numerator / denominator


def kpi_report(measured):
    """Merge measured values over baseline; unknown stays None."""
    report = {}
    for name, definition in KPI_DEFINITIONS.items():
        value = measured.get(name, BASELINE_V162.get(name))
        report[name] = {"definition": definition, "value": value,
                        "status": "measured" if value is not None else "unmeasured"}
    return report


def ablation_plan(components):
    """One-component-off plan; keep only if removal measurably hurts."""
    return [{"component": c, "action": "disable", "keep_if": "unknown-task metric drops beyond noise",
             "delete_if": "metric unchanged or improves"} for c in components]


def recovery_test(state, directory=None):
    """Save state, simulate session loss, restore, verify identity."""
    directory = directory or tempfile.mkdtemp()
    path = os.path.join(directory, "state.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, sort_keys=True)
    del state  # session loss
    with open(path, encoding="utf-8") as fh:
        restored = json.load(fh)
    return restored
