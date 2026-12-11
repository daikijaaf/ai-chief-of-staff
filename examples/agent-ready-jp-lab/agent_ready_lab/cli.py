"""Command line interface.

    python -m agent_ready_lab diagnose <url> [--json-out FILE] [--md-out FILE]
    python -m agent_ready_lab generate <url> [--out FILE]
    python -m agent_ready_lab batch [--sites FILE] [--results-dir DIR]
    python -m agent_ready_lab optimize <url> [--out FILE] [--json-out FILE]
    python -m agent_ready_lab pack <url> --out-dir DIR
    python -m agent_ready_lab effect <url> [--json-out FILE] [--md-out FILE]
    python -m agent_ready_lab docs

``batch`` runs the diagnosis over the bundled site list and writes
results/measurement.json and results/measurement.md. Fetch failures
are recorded as failures in the same files, never silently dropped.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .fetch import fetch
from .generate import generate_for_url
from .optimize import (measure_effect, optimize_html, render_changes_markdown,
                       render_effect_markdown, write_pack)
from .report import render_markdown, render_text
from .score import FetchFailed, diagnose

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SITES = Path(__file__).resolve().parent / "sites.json"


def _cmd_diagnose(args) -> int:
    try:
        report = diagnose(args.url)
    except FetchFailed as exc:
        print(f"取得に失敗しました: {exc.url} status={exc.status} {exc.error}", file=sys.stderr)
        return 2
    print(render_text(report))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_markdown(report), encoding="utf-8")
    return 0


def _cmd_generate(args) -> int:
    try:
        draft = generate_for_url(args.url)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(draft, encoding="utf-8")
        print(f"下書きを書き出しました: {args.out}")
    else:
        print(draft)
    return 0


def _cmd_batch(args) -> int:
    sites = json.loads(Path(args.sites).read_text(encoding="utf-8"))
    results_dir = Path(args.results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    md_parts = ["# 実測結果: 実際のサイトの診断", "",
                "トップページのみを取得し、静的 HTML の範囲で採点した結果です。"
                "取得できなかったサイトは失敗として記録しています。", ""]
    for entry in sites:
        url, label = entry["url"], entry.get("label", entry["url"])
        print(f"診断中: {label} {url}", file=sys.stderr)
        try:
            report = diagnose(url)
        except FetchFailed as exc:
            failure = {"label": label, "url": url, "ok": False,
                       "status": exc.status, "error": exc.error}
            entries.append(failure)
            md_parts.append(f"### {url}")
            md_parts.append("")
            md_parts.append(f"- 取得失敗: status={exc.status} {exc.error}")
            md_parts.append("")
            continue
        data = report.to_dict()
        data["label"] = label
        data["ok"] = True
        entries.append(data)
        md_parts.append(render_markdown(report))
    (results_dir / "measurement.json").write_text(
        json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")
    (results_dir / "measurement.md").write_text("\n".join(md_parts), encoding="utf-8")
    ok_count = sum(1 for e in entries if e.get("ok"))
    print(f"完了: {ok_count}/{len(entries)} サイトの診断が完了しました")
    return 0


def _cmd_optimize(args) -> int:
    main = fetch(args.url)
    if main.error or main.status is None or main.status >= 400:
        print(f"取得に失敗しました: {args.url} status={main.status} {main.error}",
              file=sys.stderr)
        return 2
    opt = optimize_html(main.text, url=main.final_url or args.url,
                        declared_charset=main.declared_charset)
    if args.out:
        Path(args.out).write_text(opt.html, encoding="utf-8")
        print(f"修正済み HTML を書き出しました: {args.out}")
    print(render_changes_markdown(opt))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(opt.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def _cmd_pack(args) -> int:
    try:
        summary = write_pack(args.url, args.out_dir)
    except FetchFailed as exc:
        print(f"取得に失敗しました: {exc.url} status={exc.status} {exc.error}",
              file=sys.stderr)
        return 2
    print(f"設置パックを作成しました: {summary['out_dir']}")
    print(f"スコア: {summary['before']} → 修正後 {summary['after_html']} "
          f"→ パック適用後（想定） {summary['after_pack']}"
          f"（自動修正 {summary['changes']} 種、手作業 {summary['manual']} 項目）")
    return 0


def _cmd_effect(args) -> int:
    try:
        effect = measure_effect(args.url)
    except FetchFailed as exc:
        print(f"取得に失敗しました: {exc.url} status={exc.status} {exc.error}",
              file=sys.stderr)
        return 2
    print(render_effect_markdown(effect))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(effect.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_effect_markdown(effect), encoding="utf-8")
    return 0


def _biz_store(args):
    from .business.engagements import Store
    return Store(args.store)


def _cmd_biz_engagement_add(args) -> int:
    from .business.engagements import Contract, Engagement
    contract = Contract(
        fixed_fee_jpy=args.fixed_fee,
        unit_prices_jpy={"task_completion": args.unit_task,
                         "citation_recommendation": args.unit_citation},
        cap_jpy=args.cap,
        period_start=args.period_start,
        period_end=args.period_end)
    eng = Engagement(id=args.id, client=args.client, site_url=args.site,
                     industry=args.industry,
                     brand_terms=[t.strip() for t in args.brand_terms.split(",")
                                  if t.strip()],
                     contract=contract, notes=args.notes or "")
    _biz_store(args).create(eng)
    print(f"案件を登録しました: {eng.id}（{eng.client} / {eng.site_url}）")
    return 0


def _cmd_biz_engagement_list(args) -> int:
    store = _biz_store(args)
    entries = store.list()
    if not entries:
        print("登録された案件はありません")
        return 0
    for e in entries:
        print(f"{e.id}: {e.client} / {e.site_url} / {e.industry} / 登録 {e.created_at}")
    return 0


def _cmd_biz_measure(args) -> int:
    from .business.measure import measure_engagement
    store = _biz_store(args)
    try:
        eng = store.get(args.engagement_id)
    except KeyError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    recorded = None
    if args.answers:
        recorded = json.loads(Path(args.answers).read_text(encoding="utf-8"))
    try:
        bundle = measure_engagement(
            store, eng, args.kind, citations_mode=args.citations,
            recorded_answers=recorded, optimize_top=args.optimize_top,
            max_pages=args.max_pages, budget_usd=args.budget_usd)
    except Exception as exc:
        print(f"測定に失敗しました: {exc}", file=sys.stderr)
        return 2
    cit = bundle.get("citations") or {}
    print(f"{args.kind} を凍結保存しました: {bundle['file']}")
    print(f"診断 {bundle['diagnosis']['score']} / タスク完了率 "
          f"{bundle['tasks']['rate']} / 引用・推奨率 {cit.get('recommend_rate')}")
    if cit.get("cost"):
        print(f"引用パネルの費用: 見積り上限 ${cit['cost'].get('estimated_usd_upper')} "
              f"/ 実績 ${cit['cost'].get('actual_usd')}")
    return 0


def _cmd_biz_fee(args) -> int:
    from .business.fees import calculate_fee
    from .business.measure import compare, latest_bundle
    store = _biz_store(args)
    try:
        eng = store.get(args.engagement_id)
    except KeyError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    baseline = latest_bundle(store, eng.id, "baseline")
    remeasure = latest_bundle(store, eng.id, "remeasure")
    if baseline is None or remeasure is None:
        print("baseline と remeasure の両方が必要です", file=sys.stderr)
        return 2
    comparison = compare(baseline, remeasure)
    fee = calculate_fee(eng.contract, comparison,
                        remeasure["measured_at"][:10])
    for line in fee["trace"]:
        print(line)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps({"engagement_id": eng.id, "comparison": comparison,
                        "fee": fee}, ensure_ascii=False, indent=1),
            encoding="utf-8")
        print(f"計算明細を書き出しました: {args.json_out}")
    return 0


def _cmd_biz_report(args) -> int:
    from .business.fees import calculate_fee
    from .business.measure import compare, latest_bundle
    from .business.report import render_client_report
    store = _biz_store(args)
    try:
        eng = store.get(args.engagement_id)
    except KeyError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    baseline = latest_bundle(store, eng.id, "baseline")
    remeasure = latest_bundle(store, eng.id, "remeasure")
    if baseline is None:
        print("baseline が必要です", file=sys.stderr)
        return 2
    comparison = fee = None
    if remeasure is not None:
        comparison = compare(baseline, remeasure)
        fee = calculate_fee(eng.contract, comparison,
                            remeasure["measured_at"][:10])
    text = render_client_report(store, eng, baseline, remeasure,
                                comparison, fee)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"報告書を書き出しました: {args.out}")
    else:
        print(text)
    return 0


def _cmd_docs(args) -> int:
    sys.path.insert(0, str(ROOT))
    import generate_docs

    generate_docs.main()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="agent_ready_lab",
                                     description="Agent-Ready JP: 日本語サイトのエージェント利用可能性を診断する")
    parser.add_argument("--version", action="version", version=f"agent-ready-jp-lab {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("diagnose", help="1 サイトを診断する")
    p.add_argument("url")
    p.add_argument("--json-out")
    p.add_argument("--md-out")
    p.set_defaults(func=_cmd_diagnose)

    p = sub.add_parser("generate", help="llms.txt の下書きを生成する")
    p.add_argument("url")
    p.add_argument("--out")
    p.set_defaults(func=_cmd_generate)

    p = sub.add_parser("batch", help="sites.json の全サイトを診断して results/ に書く")
    p.add_argument("--sites", default=str(DEFAULT_SITES))
    p.add_argument("--results-dir", default=str(ROOT / "results"))
    p.set_defaults(func=_cmd_batch)

    p = sub.add_parser("optimize", help="ページを機械的に修正し、変更点の一覧を出す")
    p.add_argument("url")
    p.add_argument("--out", help="修正済み HTML の出力先")
    p.add_argument("--json-out", help="変更点一覧の JSON 出力先")
    p.set_defaults(func=_cmd_optimize)

    p = sub.add_parser("pack", help="設置パック（llms.txt / robots 提案 / 修正済み HTML / 変更点 / 効果測定）を生成する")
    p.add_argument("url")
    p.add_argument("--out-dir", required=True)
    p.set_defaults(func=_cmd_pack)

    p = sub.add_parser("effect", help="修正前後のスコアを同じ17項目で測り直す")
    p.add_argument("url")
    p.add_argument("--json-out")
    p.add_argument("--md-out")
    p.set_defaults(func=_cmd_effect)

    p = sub.add_parser("docs", help="docs/generated/ を再生成する")
    p.set_defaults(func=_cmd_docs)

    biz = sub.add_parser("biz", help="成果報酬型の事業運営（案件・測定・証跡・計算・報告書）")
    biz_sub = biz.add_subparsers(dest="biz_command", required=True)

    p = biz_sub.add_parser("engagement-add", help="案件と契約条件を登録する")
    p.add_argument("--store", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--client", required=True)
    p.add_argument("--site", required=True)
    p.add_argument("--industry", required=True, choices=["ec", "saas", "travel"])
    p.add_argument("--brand-terms", required=True,
                   help="引用判定に使うブランド名・ドメイン（カンマ区切り）")
    p.add_argument("--fixed-fee", type=int, default=0)
    p.add_argument("--unit-task", type=int, default=0,
                   help="タスク完了率の単価（円 / +1pt）")
    p.add_argument("--unit-citation", type=int, default=0,
                   help="引用・推奨率の単価（円 / +1pt）")
    p.add_argument("--cap", type=int, default=None)
    p.add_argument("--period-start", default="")
    p.add_argument("--period-end", default="")
    p.add_argument("--notes", default="")
    p.set_defaults(func=_cmd_biz_engagement_add)

    p = biz_sub.add_parser("engagement-list", help="案件の一覧")
    p.add_argument("--store", required=True)
    p.set_defaults(func=_cmd_biz_engagement_list)

    p = biz_sub.add_parser("measure", help="ベースライン / 再測定を凍結保存する")
    p.add_argument("--store", required=True)
    p.add_argument("engagement_id")
    p.add_argument("--kind", required=True, choices=["baseline", "remeasure"])
    p.add_argument("--citations", default="skip",
                   choices=["skip", "live", "dryrun"])
    p.add_argument("--answers", help="dryrun 用の記録済み回答 JSON")
    p.add_argument("--optimize-top", action="store_true",
                   help="トップページに最適化コピーを適用したシミュレーションとして測る")
    p.add_argument("--max-pages", type=int, default=30)
    p.add_argument("--budget-usd", type=float, default=1.0)
    p.set_defaults(func=_cmd_biz_measure)

    p = biz_sub.add_parser("fee", help="成果報酬を計算する（入力と途中経過を全て出す）")
    p.add_argument("--store", required=True)
    p.add_argument("engagement_id")
    p.add_argument("--json-out")
    p.set_defaults(func=_cmd_biz_fee)

    p = biz_sub.add_parser("report", help="クライアント向け報告書を生成する")
    p.add_argument("--store", required=True)
    p.add_argument("engagement_id")
    p.add_argument("--out")
    p.set_defaults(func=_cmd_biz_report)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
