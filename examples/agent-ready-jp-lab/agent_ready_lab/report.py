"""Render a Report as Japanese text (CLI) or Markdown (results files)."""

from __future__ import annotations

from .score import Report

_STATUS_LABEL = {"pass": "合格", "partial": "一部", "fail": "不合格", "unknown": "判定不能"}
_CATEGORY_LABEL = {"general": "一般", "japanese": "日本語特化"}


def render_text(report: Report) -> str:
    lines = []
    lines.append(f"診断対象: {report.url}")
    if report.final_url and report.final_url != report.url:
        lines.append(f"最終 URL: {report.final_url}")
    lines.append(f"取得日時: {report.fetched_at} / HTTP {report.http_status} / "
                 f"HTML {report.html_bytes} バイト / 本文 {report.text_chars} 文字")
    lines.append("")
    lines.append(f"スコア: {report.score} / 100"
                 f"（獲得 {report.earned} 点 ÷ 判定可能な重み {report.applicable_weight}）")
    unknown = [i for i in report.items if i.fraction is None]
    if unknown:
        lines.append(f"判定不能の項目: {', '.join(i.id for i in unknown)}"
                     "（推測で点数を付けず、分母から除いています）")
    lines.append("")
    for item in report.items:
        pts = f"{item.points:g}/{item.weight}" if item.fraction is not None else "—"
        lines.append(f"[{item.id}] {_CATEGORY_LABEL[item.category]} {item.name}"
                     f" … {_STATUS_LABEL[item.status]}（{pts}）")
        lines.append(f"    根拠: {item.detail}")
        lines.append(f"    改善: {item.feedback}")
    return "\n".join(lines)


def render_markdown(report: Report) -> str:
    lines = []
    lines.append(f"### {report.url}")
    lines.append("")
    lines.append(f"- スコア: **{report.score} / 100**（獲得 {report.earned} 点 ÷ 判定可能な重み "
                 f"{report.applicable_weight}）")
    lines.append(f"- 取得: {report.fetched_at} / HTTP {report.http_status} / "
                 f"HTML {report.html_bytes} バイト / 本文 {report.text_chars} 文字")
    lines.append("")
    lines.append("| 項目 | 区分 | 結果 | 点 | 根拠 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for item in report.items:
        pts = f"{item.points:g}/{item.weight}" if item.fraction is not None else "—"
        detail = item.detail.replace("|", "｜")
        lines.append(f"| {item.id} {item.name} | {_CATEGORY_LABEL[item.category]} | "
                     f"{_STATUS_LABEL[item.status]} | {pts} | {detail} |")
    lines.append("")
    return "\n".join(lines)
