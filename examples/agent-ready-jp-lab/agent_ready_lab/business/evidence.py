"""Evidence trail: an append-only log per engagement.

Every optimization applied on behalf of a client is recorded here at
the moment it is produced: when, what was changed, and which check /
outcome metric it is expected to move. Measurements are recorded too,
so the timeline in a client report (and in a billing dispute) can be
rebuilt from this file alone: baseline → changes → re-measurement →
fee, in order, each with its timestamp.

Format: one JSON object per line (JSONL). Entries are never edited or
deleted by this code; corrections are new entries.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .engagements import Store

# Which outcome metric a check-level change is expected to move, when
# any. Most page fixes move the diagnosis score; only some move the
# two billed metrics, and the log says so honestly instead of implying
# every change bills.
_EXPECTED_METRIC = {
    "G7": "task_completion",   # labelled forms are what the form tasks judge
    "J3": "task_completion",
    "G1": "citation_recommendation",  # an llms.txt is what citing agents read first
}


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def append_evidence(store: Store, engagement_id: str, kind: str,
                    summary: str, detail: dict | None = None) -> dict:
    entry = {"ts": _now(), "engagement_id": engagement_id, "kind": kind,
             "summary": summary, "detail": detail or {}}
    path = store.evidence_path(engagement_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read_evidence(store: Store, engagement_id: str) -> list:
    path = store.evidence_path(engagement_id)
    if not path.exists():
        return []
    return [json.loads(line) for line in
            path.read_text(encoding="utf-8").splitlines() if line.strip()]


def record_optimization(store: Store, engagement_id: str, effect) -> dict:
    """Append the entries for one optimization run (an EffectReport).

    One entry for the run as a whole (scores before/after), then the
    pack/manual split, so the trail shows both what was done and what
    was deliberately left to humans.
    """
    opt = effect.optimization
    changes = []
    for c in opt.changes:
        changes.append({
            "item": c.item, "kind": c.kind, "target": c.target,
            "detail": c.detail, "draft": c.draft,
            "expected_check": c.item,
            "expected_metric": _EXPECTED_METRIC.get(c.item, ""),
        })
    entry = append_evidence(
        store, engagement_id, "optimization_applied",
        f"最適化を適用: スコア {effect.before.score} → 修正後 {effect.after_html.score}"
        f"（パック適用後の想定 {effect.after_pack.score}）",
        {"url": effect.final_url,
         "score_before": effect.before.score,
         "score_after_html": effect.after_html.score,
         "score_after_pack": effect.after_pack.score,
         "changes": changes,
         "review": list(opt.review)})
    append_evidence(
        store, engagement_id, "optimization_left_manual",
        f"手作業として残した項目: {len(opt.manual)} 件、設置パックで対応: {len(effect.pack_items)} 件",
        {"manual": [m.to_dict() for m in opt.manual],
         "pack_items": [m.to_dict() for m in effect.pack_items]})
    return entry


def record_measurement(store: Store, engagement_id: str, bundle) -> dict:
    return append_evidence(
        store, engagement_id, f"measurement_{bundle['kind']}",
        f"{bundle['kind']} を凍結保存: 診断 {bundle['diagnosis']['score']}、"
        f"タスク完了率 {bundle['tasks']['rate']}、引用・推奨率 "
        f"{(bundle.get('citations') or {}).get('recommend_rate')}",
        {"file": bundle.get("file", ""),
         "checks_version": bundle["conditions"]["checks_version"],
         "panel_version": bundle["conditions"].get("panel_version", "")})
