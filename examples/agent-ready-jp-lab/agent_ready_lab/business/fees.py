"""Outcome-fee calculator.

    fee = fixed fee
        + Σ over billed metrics (improvement in percentage points
          × unit price for that metric)
    total = min(fee, cap) when a cap is set

Billing rules (fixed here, restated in every output and in the
README, so there is nothing to argue about after the fact):

- Only the two outcome metrics bill: task-completion rate and
  citation recommendation rate. The diagnosis score never bills —
  it is our own instrument's reading, and billing on it would pay
  us for moving our own needle.
- Only *improvements* bill. A decline bills nothing and does not
  offset an improvement in the other metric.
- If the comparison is 比較不能 (measurement conditions changed),
  no fee is computed at all: the calculator returns a refusal with
  the reasons, not a number.
- If the re-measurement falls outside the contract period, the
  measurement is out of scope and the fee is zero, with the trace
  saying so.
- Every input and every intermediate value is emitted in the
  result (``trace`` and the structured fields), so a third party
  can recompute the invoice from the frozen bundles alone.
"""

from __future__ import annotations

from .engagements import METRIC_CITATION, METRIC_TASK, Contract

_METRIC_LABEL = {
    METRIC_TASK: "エージェント・タスク完了率",
    METRIC_CITATION: "AI 引用・推奨率",
}
_DELTA_KEY = {
    METRIC_TASK: "task_completion_points",
    METRIC_CITATION: "citation_recommendation_points",
}


def calculate_fee(contract: Contract, comparison: dict,
                  remeasure_date: str) -> dict:
    """Compute the fee. ``remeasure_date`` is YYYY-MM-DD (the date of
    the re-measurement bundle). Returns a fully traced result."""
    trace: list[str] = []
    result = {"status": "ok", "fixed_fee_jpy": contract.fixed_fee_jpy,
              "lines": [], "variable_total_jpy": 0, "subtotal_jpy": 0,
              "cap_jpy": contract.cap_jpy, "cap_applied": False,
              "total_jpy": 0, "trace": trace,
              "inputs": {
                  "fixed_fee_jpy": contract.fixed_fee_jpy,
                  "unit_prices_jpy": dict(contract.unit_prices_jpy),
                  "cap_jpy": contract.cap_jpy,
                  "period_start": contract.period_start,
                  "period_end": contract.period_end,
                  "remeasure_date": remeasure_date,
                  "comparison": comparison,
              }}
    trace.append(f"固定費: ¥{contract.fixed_fee_jpy:,}")
    trace.append(f"契約期間: {contract.period_start} 〜 {contract.period_end}"
                 f"（再測定日: {remeasure_date}）")
    if contract.period_start and contract.period_end:
        if not (contract.period_start <= remeasure_date <= contract.period_end):
            result["status"] = "out_of_period"
            trace.append("再測定日が契約期間の外にあるため、この測定は成果報酬の"
                         "対象外です。請求額は ¥0 とします。")
            return result
    if not comparison.get("comparable", False):
        result["status"] = "not_computable"
        trace.append("測定条件が変わっているため比較不能です。成果報酬は計算しません。")
        for w in comparison.get("hard_warnings", []):
            trace.append(f"比較不能の理由: {w}")
        result["total_jpy"] = 0
        return result
    variable_total = 0
    for metric in (METRIC_TASK, METRIC_CITATION):
        unit = contract.unit_price(metric)
        delta = comparison["deltas"].get(_DELTA_KEY[metric])
        label = _METRIC_LABEL[metric]
        if delta is None:
            trace.append(f"{label}: 測定値がないため対象外（単価 ¥{unit:,}/pt）")
            result["lines"].append({"metric": metric, "label": label,
                                    "delta_points": None, "unit_price_jpy": unit,
                                    "billed_points": 0.0, "amount_jpy": 0})
            continue
        billed = max(0.0, delta)
        amount = int(round(billed * unit))
        variable_total += amount
        trace.append(
            f"{label}: 改善 {delta:+.2f} pt × 単価 ¥{unit:,}/pt → "
            f"請求対象 {billed:.2f} pt = ¥{amount:,}"
            + ("（悪化分は請求しません）" if delta < 0 else ""))
        result["lines"].append({"metric": metric, "label": label,
                                "delta_points": delta, "unit_price_jpy": unit,
                                "billed_points": billed, "amount_jpy": amount})
    subtotal = contract.fixed_fee_jpy + variable_total
    trace.append(f"小計: 固定費 ¥{contract.fixed_fee_jpy:,} + 成果分 ¥{variable_total:,} "
                 f"= ¥{subtotal:,}")
    total = subtotal
    if contract.cap_jpy is not None and subtotal > contract.cap_jpy:
        total = contract.cap_jpy
        result["cap_applied"] = True
        trace.append(f"上限額 ¥{contract.cap_jpy:,} を適用します")
    trace.append(f"請求額: ¥{total:,}")
    result["variable_total_jpy"] = variable_total
    result["subtotal_jpy"] = subtotal
    result["total_jpy"] = total
    return result
