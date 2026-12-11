"""Client report generator (Markdown).

One report per engagement, assembled entirely from the frozen
records: the engagement and contract, the baseline bundle, the
evidence trail, the re-measurement bundle, the comparison and the
fee calculation. Nothing is re-measured or re-worded at report
time, so the report can always be traced back to the same numbers
the fee was computed from.
"""

from __future__ import annotations

from . import evidence as evidence_mod

_STATUS_LABEL = {"pass": "達成", "fail": "未達", "unknown": "判定不能"}


def _pct(value) -> str:
    return "—" if value is None else f"{value:.1f}%"


def render_client_report(store, engagement, baseline, remeasure,
                         comparison, fee) -> str:
    c = engagement.contract
    lines = []
    lines.append(f"# 報告書: {engagement.client}（{engagement.site_url}）")
    lines.append("")
    lines.append(f"- 案件 ID: {engagement.id} / 業種テンプレート: {engagement.industry}")
    lines.append(f"- 契約: 固定費 ¥{c.fixed_fee_jpy:,}、成果単価 "
                 + "、".join(f"{k} ¥{v:,}/pt" for k, v in c.unit_prices_jpy.items())
                 + (f"、上限 ¥{c.cap_jpy:,}" if c.cap_jpy is not None else "、上限なし")
                 + f"、測定期間 {c.period_start} 〜 {c.period_end}")
    lines.append("")
    lines.append("## 1. ベースライン（最適化前の凍結測定）")
    lines.append("")
    lines.append(f"- 測定日時: {baseline['measured_at']}")
    lines.append(f"- 測定条件: チェック定義 {baseline['conditions']['checks_version']}、"
                 f"質問パネル v{baseline['conditions'].get('panel_version')}、"
                 f"クロール上限 {baseline['conditions']['max_pages']} ページ")
    lines.append(f"- 診断スコア（参考値、請求対象ではありません）: {baseline['diagnosis']['score']} / 100")
    lines.append(f"- エージェント・タスク完了率: {_pct(_rate_pct(baseline))}")
    for r in baseline["tasks"]["results"]:
        lines.append(f"  - [{_STATUS_LABEL[r['status']]}] {r['name']}")
    cit = baseline.get("citations") or {}
    lines.append(f"- AI 引用・推奨率: 推奨 {_pct(_cit_pct(cit, 'recommend_rate'))}"
                 f" / 言及 {_pct(_cit_pct(cit, 'mention_rate'))}"
                 f"（モデル: {cit.get('model', '未実施')}、パネル v{cit.get('panel_version', baseline['conditions'].get('panel_version'))}）")
    lines.append("")
    lines.append("## 2. 実施した最適化（証跡ログより）")
    lines.append("")
    entries = evidence_mod.read_evidence(store, engagement.id)
    opt_entries = [e for e in entries if e["kind"].startswith("optimization")]
    if not opt_entries:
        lines.append("- 証跡ログに最適化の記録がありません。")
    for e in entries:
        lines.append(f"- {e['ts']} [{e['kind']}] {e['summary']}")
        if e["kind"] == "optimization_applied":
            for ch in e["detail"].get("changes", []):
                metric = f"（効く想定の成果指標: {ch['expected_metric']}）" \
                    if ch.get("expected_metric") else ""
                draft = "（下書き・推定）" if ch.get("draft") else ""
                lines.append(f"  - [{ch['item']}] {ch['kind']}: {ch['detail']}{draft}{metric}")
    lines.append("")
    lines.append("## 3. 再測定と比較")
    lines.append("")
    if remeasure is None or comparison is None:
        lines.append("- 再測定はまだ実施されていません。")
    else:
        lines.append(f"- 再測定日時: {remeasure['measured_at']}")
        if remeasure["conditions"].get("top_page_override"):
            lines.append("- 再測定には、トップページへ最適化コピーを適用したシミュレーションが"
                         "含まれます（実際のサイトは変更されていません）。引用パネルは実サイト・"
                         "実モデルで測っています。")
        if not comparison["comparable"]:
            lines.append("- **比較不能**: 測定条件がベースラインと異なるため、差分は請求の"
                         "根拠にしません。")
            for w in comparison["hard_warnings"]:
                lines.append(f"  - {w}")
        for w in comparison.get("warnings", []):
            if remeasure["conditions"].get("top_page_override") \
                    and "シミュレーションを含みます" in w:
                continue  # already stated directly above
            lines.append(f"- 注意: {w}")
        v = comparison["values"]
        lines.append(f"- 診断スコア: {v['diagnosis_score']['before']} → "
                     f"{v['diagnosis_score']['after']}（参考値）")
        lines.append(f"- タスク完了率: {_pct(v['task_completion']['before'])} → "
                     f"{_pct(v['task_completion']['after'])}"
                     f"（差分 {comparison['deltas']['task_completion_points']} pt）")
        lines.append(f"- AI 引用・推奨率: {_pct(v['citation_recommendation']['before'])} → "
                     f"{_pct(v['citation_recommendation']['after'])}"
                     f"（差分 {comparison['deltas']['citation_recommendation_points']} pt）")
        lines.append(f"- AI 引用・言及率: {_pct(v['citation_mention']['before'])} → "
                     f"{_pct(v['citation_mention']['after'])}")
        lines.append("")
        lines.append("再測定のタスク内訳:")
        for r in remeasure["tasks"]["results"]:
            lines.append(f"- [{_STATUS_LABEL[r['status']]}] {r['name']}")
            for ev in r["evidence"]:
                prefix = "" if ev.startswith("根拠") else "根拠: "
                lines.append(f"  - {prefix}{ev}")
    lines.append("")
    lines.append("## 4. 成果報酬の計算明細")
    lines.append("")
    if fee is None:
        lines.append("- 再測定が無いため、計算はまだ行われていません。")
    else:
        for t in fee["trace"]:
            lines.append(f"- {t}")
        lines.append(f"- **請求額: ¥{fee['total_jpy']:,}**（状態: {fee['status']}）")
    lines.append("")
    lines.append("## 5. 測れなかったものと限界")
    lines.append("")
    lines.append("- タスク完了率は、静的 HTML の到達可能性と機械識別可能性による代理測定です。"
                 "実際のエージェントのタスク成功率そのものではありません。ログインの先や"
                 " JavaScript 実行後にしか現れない画面は測れていません。")
    lines.append("- 引用・推奨率は、固定した質問パネルへのモデルの回答をサンプルした値です。"
                 "サイトが変わらなくても、モデルの版や時期で変動します。再測定で引用率が"
                 "動いた場合、その変動が最適化の効果かモデルの変動かは、この測定だけでは"
                 "分離できません。")
    lines.append("- 売上・申込件数そのものは成果に含めていません。売上は価格・広告・競合など"
                 "サイト外の要因で大きく動き、当社の作業との因果を証跡で示せないためです。")
    lines.append("- 証跡の参照: 測定バンドルは "
                 f"`{engagement.id}/measurements/` に凍結保存され、変更証跡は "
                 f"`{engagement.id}/evidence.jsonl` に時系列で記録されています。"
                 "請求額はこの2つと契約条件だけから再計算できます。")
    return "\n".join(lines).rstrip() + "\n"


def _rate_pct(bundle: dict):
    rate = (bundle.get("tasks") or {}).get("rate")
    return None if rate is None else round(rate * 100, 2)


def _cit_pct(cit: dict, key: str):
    value = cit.get(key)
    return None if value is None else round(value * 100, 2)
