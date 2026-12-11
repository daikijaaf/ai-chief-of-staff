"""Baselines, re-measurement, and the comparability rule.

A measurement bundle freezes everything a later comparison depends
on: the diagnosis (17 checks), the task-completion run, the citation
run, and the *conditions* — the check catalogue's version (a hash of
the published ids and weights), the question panel's version, the
crawl budget, the model. Bundles are written once and never edited;
a re-measurement is a new bundle.

Comparability rule (enforced in code, not by convention): if the
check version, the panel version or the crawl budget differs between
the baseline and the re-measurement, the comparison is labelled
比較不能 and the fee calculator refuses to bill on it. Numbers from
different instruments are not subtracted from each other.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from .. import __version__, checks
from ..fetch import FetchResult
from ..parse import parse_html
from ..score import diagnose
from . import citations as citations_mod
from . import evidence as evidence_mod
from . import tasks as tasks_mod
from .engagements import Store

_CATALOGUE_CACHE: str | None = None


def checks_version() -> str:
    """Version of the check catalogue: a hash of (id, weight) pairs,
    so any change to the published instrument changes the version."""
    global _CATALOGUE_CACHE
    if _CATALOGUE_CACHE is None:
        empty = FetchResult(url="https://example.invalid/", error="n/a")
        ctx = checks.Ctx(page=parse_html(""), main=empty, robots=empty,
                         llms=empty, sitemap="unknown")
        catalogue = [(fn(ctx).id, fn(ctx).weight) for fn in checks.ALL_CHECKS]
        digest = hashlib.sha256(
            json.dumps(catalogue).encode("utf-8")).hexdigest()[:10]
        _CATALOGUE_CACHE = f"checks-{digest}"
    return _CATALOGUE_CACHE


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _stamp() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y%m%d%H%M%S")


def measure_engagement(store: Store, engagement, kind: str, *,
                       citations_mode: str = "skip",
                       recorded_answers: list | None = None,
                       optimize_top: bool = False,
                       max_pages: int = 30,
                       budget_usd: float = 1.0) -> dict:
    """Run one full measurement and freeze it as a bundle.

    ``optimize_top`` (re-measurement only, in practice): the top page
    is replaced by its mechanically optimized copy for both the
    diagnosis and the crawl. That is a *simulation* of applying the
    pack's page-level fixes — the bundle records that it was used,
    and the optimization itself is written to the evidence trail.
    The citation panel always measures the live web and is never
    simulated.
    """
    if kind not in ("baseline", "remeasure"):
        raise ValueError("kind は baseline / remeasure のいずれかです")
    panel = citations_mod.load_panel(engagement.industry)
    overrides = None
    override_note = False
    if optimize_top:
        from ..optimize import measure_effect
        effect = measure_effect(engagement.site_url)
        diagnosis = effect.after_html.to_dict()
        overrides = {effect.final_url: effect.optimization.html}
        override_note = True
        evidence_mod.record_optimization(store, engagement.id, effect)
    else:
        diagnosis = diagnose(engagement.site_url).to_dict()
    task_run = tasks_mod.run_tasks(engagement.site_url, engagement.industry,
                                   max_pages=max_pages, overrides=overrides)
    citation_run = None
    if citations_mode == "live":
        citation_run = citations_mod.run_panel_live(
            panel, engagement.brand_terms, budget_usd=budget_usd)
    elif citations_mode == "dryrun":
        citation_run = citations_mod.run_panel_dryrun(
            panel, engagement.brand_terms, recorded_answers or [])
    bundle = {
        "engagement_id": engagement.id,
        "kind": kind,
        "measured_at": _now(),
        "conditions": {
            "checks_version": checks_version(),
            "panel_version": panel.version,
            "app_version": __version__,
            "max_pages": max_pages,
            "citation_mode": citations_mode,
            "model": citation_run.get("model") if citation_run else "",
            "top_page_override": override_note,
        },
        "diagnosis": diagnosis,
        "tasks": task_run.to_dict(),
        "citations": citation_run,
    }
    mdir = store.measurements_dir(engagement.id)
    mdir.mkdir(parents=True, exist_ok=True)
    fname = f"{kind}-{_stamp()}.json"
    bundle["file"] = fname
    (mdir / fname).write_text(
        json.dumps(bundle, ensure_ascii=False, indent=1), encoding="utf-8")
    evidence_mod.record_measurement(store, engagement.id, bundle)
    return bundle


def list_bundles(store: Store, engagement_id: str) -> list:
    mdir = store.measurements_dir(engagement_id)
    if not mdir.exists():
        return []
    out = []
    for path in sorted(mdir.glob("*.json")):
        out.append(json.loads(path.read_text(encoding="utf-8")))
    return out


def latest_bundle(store: Store, engagement_id: str, kind: str) -> dict | None:
    bundles = [b for b in list_bundles(store, engagement_id)
               if b.get("kind") == kind]
    return bundles[-1] if bundles else None


def _rate_points(run: dict | None) -> float | None:
    if not run:
        return None
    rate = run.get("rate")
    return None if rate is None else round(rate * 100, 2)


def compare(baseline: dict, remeasure: dict) -> dict:
    """Compare two frozen bundles. Deltas are in points (score) or
    percentage points (rates). Comparability is decided here and
    enforced by the fee calculator."""
    bc, rc = baseline["conditions"], remeasure["conditions"]
    hard_warnings, soft_warnings = [], []
    if bc["checks_version"] != rc["checks_version"]:
        hard_warnings.append(
            f"チェック定義の版が違います（baseline {bc['checks_version']} / "
            f"remeasure {rc['checks_version']}）")
    if bc.get("panel_version") != rc.get("panel_version"):
        hard_warnings.append(
            f"質問パネルの版が違います（baseline {bc.get('panel_version')} / "
            f"remeasure {rc.get('panel_version')}）")
    if bc.get("max_pages") != rc.get("max_pages"):
        hard_warnings.append(
            f"クロール上限ページ数が違います（baseline {bc.get('max_pages')} / "
            f"remeasure {rc.get('max_pages')}）")
    if (baseline.get("citations") and remeasure.get("citations")
            and baseline["citations"].get("model") != remeasure["citations"].get("model")):
        soft_warnings.append(
            "引用パネルのモデルが違います。引用率はモデル差の影響を受けるため、"
            "差分の解釈には注意が必要です")
    if (baseline.get("citations") is None) != (remeasure.get("citations") is None):
        soft_warnings.append("引用パネルが片方の測定でしか実行されていません")
    if rc.get("top_page_override"):
        pass
    if remeasure["conditions"].get("top_page_override"):
        soft_warnings.append(
            "再測定はトップページに最適化コピーを適用したシミュレーションを含みます"
            "（実際のサイトは変更されていません）")

    def delta(before, after):
        if before is None or after is None:
            return None
        return round(after - before, 2)

    b_tasks = _rate_points(baseline.get("tasks"))
    r_tasks = _rate_points(remeasure.get("tasks"))
    b_cit = baseline.get("citations") or {}
    r_cit = remeasure.get("citations") or {}
    b_rec = None if b_cit.get("recommend_rate") is None else round(b_cit["recommend_rate"] * 100, 2)
    r_rec = None if r_cit.get("recommend_rate") is None else round(r_cit["recommend_rate"] * 100, 2)
    b_men = None if b_cit.get("mention_rate") is None else round(b_cit["mention_rate"] * 100, 2)
    r_men = None if r_cit.get("mention_rate") is None else round(r_cit["mention_rate"] * 100, 2)
    return {
        "comparable": not hard_warnings,
        "hard_warnings": hard_warnings,
        "warnings": soft_warnings,
        "baseline_at": baseline["measured_at"],
        "remeasure_at": remeasure["measured_at"],
        "deltas": {
            "diagnosis_score": delta(baseline["diagnosis"]["score"],
                                     remeasure["diagnosis"]["score"]),
            "task_completion_points": delta(b_tasks, r_tasks),
            "citation_recommendation_points": delta(b_rec, r_rec),
            "citation_mention_points": delta(b_men, r_men),
        },
        "values": {
            "task_completion": {"before": b_tasks, "after": r_tasks},
            "citation_recommendation": {"before": b_rec, "after": r_rec},
            "citation_mention": {"before": b_men, "after": r_men},
            "diagnosis_score": {"before": baseline["diagnosis"]["score"],
                                "after": remeasure["diagnosis"]["score"]},
        },
    }
