"""Command line interface. Run: python3 -m chief <command> (from starter/)."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

from . import core
from .core import Register, parse_dt

DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"


def _owner_principal():
    """Mint owner principal from token possession only: presented
    token in CHIEF_OWNER_TOKEN_PRESENTED vs expected
    CHIEF_OWNER_TOKEN. A --source owner string alone mints nothing."""
    from .identity import authenticate_owner
    return authenticate_owner(
        os.environ.get("CHIEF_OWNER_TOKEN_PRESENTED", ""))


def _print_items(items):
    for i in items:
        flag = " [needs-confirmation]" if i["needs_confirmation"] else ""
        print(f"#{i['id']} [{i['kind']}/{i['status']}] {i['title']} "
              f"(owner {i['owner'] or '?'}, due {i['due'] or '?'}){flag} "
              f"<- {i['source_ref'] or 'manual'}")
    if not items:
        print("(none)")


def run_demo(db_path=None, now=None):
    """End-to-end demo on synthetic data. Returns measured counts."""
    now = now or parse_dt("2026-02-01")
    own_tmp = db_path is None
    if own_tmp:
        db_path = str(Path(tempfile.mkdtemp()) / "demo.db")
    reg = Register(db_path)
    totals = {"records": 0, "skipped": 0, "extracted": 0, "added": 0,
              "merged": 0, "status_updates": 0, "needs_confirmation": 0}
    for name in ("meeting.md", "chat.json"):
        stats = core.import_records(
            reg, core.load_records(DEMO_DIR / name), now=parse_dt("2026-01-20"))
        for key in totals:
            totals[key] += stats[key]
    # Re-import proves exactly-once: everything is skipped.
    again = core.import_records(
        reg, core.load_records(DEMO_DIR / "meeting.md"), now=parse_dt("2026-01-21"))
    research = core.import_research_notes(reg, DEMO_DIR / "research.md",
                                          now=parse_dt("2026-01-20"))
    core.add_gap(reg, "No live chat adapter; imports are file-based",
                 leverage=5, frequency=5, risk=3, effort=4, now=now)
    core.add_gap(reg, "No calendar adapter for pre-meeting briefs",
                 leverage=4, frequency=4, risk=2, effort=3, now=now)
    core.add_correction(reg, "Demo correction: owner names must match the "
                             "register exactly", applied=True, now=now)
    core.set_vision(reg, "Become the trusted pilot partner in two regions",
                    constants="user, revenue, transaction",
                    non_goals="no direct sales force in year one",
                    capital_envelope="pilot budget as approved",
                    horizon="12 months", now=now)
    core.add_diagnosis_entry(reg, "product", score=3,
                             evidence="synthetic demo: pilot scope decided",
                             now=now)
    core.add_diagnosis_entry(reg, "revenue_cash", score=None,
                             evidence=None, now=now)
    expected = json.loads((DEMO_DIR / "expected.json").read_text())["titles"]
    result = {
        "synthetic": True,
        "import": totals,
        "reimport_skipped": again["skipped"],
        "research_imported": research,
        "conflicts": len(reg.conflicts()),
        "stale_7d_at_2026-02-01": len(reg.stale_items(now=now)),
        "decision_queue": len(reg.decision_queue(now=now)),
        "metrics": core.metrics(reg, now=now, expected_titles=expected),
        "market_brief": core.market_brief(reg, now=now),
        "evolution_review": core.evolution_review(reg, now=now),
        "diagnosis": core.diagnosis_scorecard(reg),
        "board_report": core.board_report(reg, now=now),
    }
    reg.close()
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(prog="chief")
    parser.add_argument("--db", default="chief.db")
    parser.add_argument("--now", help="ISO date/datetime override (testing)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p = sub.add_parser("add"); p.add_argument("kind"); p.add_argument("title")
    p.add_argument("--owner"); p.add_argument("--due"); p.add_argument("--blocker")
    p = sub.add_parser("list"); p.add_argument("--kind"); p.add_argument("--status")
    p.add_argument("--owner")
    p = sub.add_parser("update"); p.add_argument("id", type=int)
    p.add_argument("--status"); p.add_argument("--owner"); p.add_argument("--due")
    p.add_argument("--blocker")
    p = sub.add_parser("close"); p.add_argument("id", type=int)
    p = sub.add_parser("import"); p.add_argument("path"); p.add_argument("--source")
    p = sub.add_parser("stale"); p.add_argument("--days", type=int, default=7)
    sub.add_parser("decisions")
    sub.add_parser("conflicts")
    p = sub.add_parser("run-due"); p.add_argument("--schedule"); p.add_argument("--out")
    p = sub.add_parser("status"); p.add_argument("--schedule")
    p = sub.add_parser("import-research"); p.add_argument("path")
    sub.add_parser("brief")
    p = sub.add_parser("gap-add"); p.add_argument("title")
    for name in ("leverage", "frequency", "risk", "effort"):
        p.add_argument(f"--{name}", type=float, required=True)
    sub.add_parser("gaps")
    p = sub.add_parser("correction-add"); p.add_argument("detail")
    sub.add_parser("review")
    sub.add_parser("metrics")
    p = sub.add_parser("doctor"); p.add_argument("--schedule")
    p.add_argument("--full", action="store_true",
                   help="also run read-only dashboard/observability checks")
    p.add_argument("--host", default="127.0.0.1",
                   help="dashboard bind host checked by --full")
    p.add_argument("--port", type=int, default=8792,
                   help="dashboard port checked by --full")
    p = sub.add_parser("screen"); p.add_argument("scores", help="JSON object 0-5")
    sub.add_parser("demo")
    p = sub.add_parser("inbox"); p.add_argument("--dir", default="inbox")
    sub.add_parser("audit")
    sub.add_parser("priorities")
    p = sub.add_parser("decision-add"); p.add_argument("title")
    p.add_argument("--why", default=""); p.add_argument("--options", default="")
    p.add_argument("--premises", default=""); p.add_argument("--review-date")
    p.add_argument("--reversible", dest="reversible", action="store_const",
                   const=True, default=None,
                   help="classify as reversible (default: unknown)")
    p.add_argument("--irreversible", dest="reversible", action="store_const",
                   const=False,
                   help="irreversible: routes to the owner decision queue")
    p.add_argument("--amount-usd", type=float)
    p.add_argument("--detection-hours", type=float)
    p.add_argument("--rollback-cost",
                   help="0..1 fraction, or 'impossible'")
    p.add_argument("--people-affected", type=float)
    p.add_argument("--past-overturns", type=float)
    p.add_argument("--revert-method", default="")
    p.add_argument("--premise-trigger", action="store_true",
                   help="computed tier forced to human")
    p = sub.add_parser("premise-add"); p.add_argument("subject")
    p.add_argument("rule"); p.add_argument("--keywords", default="",
                                           help="comma-separated trigger terms")
    sub.add_parser("premise-list")
    p = sub.add_parser("premise-assess"); p.add_argument("premise_id", type=int)
    p.add_argument("--dependency", type=float, required=True)
    p.add_argument("--uncertainty", type=float, required=True)
    p.add_argument("--impact", type=float, required=True)
    p.add_argument("--cheapest-falsification", required=True,
                   help="smallest experiment that could break the premise")
    p.add_argument("--source", default="auto")
    p = sub.add_parser("premise-attack-queue")
    p.add_argument("--aggregate", action="store_true",
                   help="counts and fragility distribution only")
    p = sub.add_parser("authority-envelope-add"); p.add_argument("name")
    p.add_argument("--max-exposure", type=float, required=True)
    p.add_argument("--allowed", default="", help="comma-separated actions")
    p.add_argument("--forbidden", default="", help="comma-separated actions")
    p.add_argument("--hard-gates", default="", help="comma-separated gates")
    p = sub.add_parser("authority-check"); p.add_argument("envelope")
    p.add_argument("action"); p.add_argument("--exposure", type=float, required=True)
    p.add_argument("--confidence", type=float,
                   help="logged only; confidence cannot expand authority")
    p.add_argument("--gates", default="",
                   help="comma-separated gate=pass|fail results")
    p = sub.add_parser("thought-quality"); p.add_argument("id", type=int)
    p = sub.add_parser("label-add"); p.add_argument("item_id", type=int)
    p.add_argument("label"); p.add_argument("--weight", type=float, default=1.0)
    p.add_argument("--source", default="auto")
    p.add_argument("--source-trust", type=float, default=1.0)
    p.add_argument("--invalidate", action="store_true",
                   help="append an invalidation assertion (deletion)")
    p = sub.add_parser("label-state"); p.add_argument("item_id", type=int)
    p.add_argument("--half-life-days", type=float, default=30.0)
    p = sub.add_parser("label-vector"); p.add_argument("item_id", type=int)
    p.add_argument("--half-life-days", type=float, default=30.0)
    p = sub.add_parser("diagnosis-log"); p.add_argument("--out")
    p = sub.add_parser("event-list"); p.add_argument("--item", type=int)
    p.add_argument("--type"); p.add_argument("--limit", type=int, default=50)
    sub.add_parser("auto-label")
    p = sub.add_parser("invariants"); p.add_argument("--schedule")
    p = sub.add_parser("predict"); p.add_argument("item_id", type=int, nargs="?")
    p.add_argument("--limit", type=int, default=20)
    sub.add_parser("weights-show")
    sub.add_parser("weights-update")
    sub.add_parser("prediction-backtest")
    sub.add_parser("calibration")
    sub.add_parser("thought-verify")
    p = sub.add_parser("propose-fields"); p.add_argument("item_id", type=int)
    p.add_argument("--context", default=""); p.add_argument("--author")
    p.add_argument("--apply", action="store_true",
                   help="apply proposals >= --min-confidence to empty fields")
    p.add_argument("--min-confidence", type=float, default=0.6)
    sub.add_parser("premise-scan")
    p = sub.add_parser("premise-check"); p.add_argument("text")
    p.add_argument("--judge", choices=("none", "free-router"),
                   default="none",
                   help="free-router: different-family semantic judge "
                        "via free providers (synthetic text only)")
    p.add_argument("--executor-family", default="claude")
    p.add_argument("--declare-synthetic", action="store_true",
                   help="assert the text is synthetic; required for "
                        "free-router judging (default-on refusal)")
    sub.add_parser("derive-labels")
    p = sub.add_parser("queue-rank"); p.add_argument("--top", type=int, default=10)
    p.add_argument("--out", help="private ranked list file (titles included)")
    p.add_argument("--aggregate", action="store_true",
                   help="anonymized counts only, no titles")
    p = sub.add_parser("correction-gold")
    p.add_argument("--out", help="private labeling pack file (detail text)")
    p = sub.add_parser("labeling-pack")
    p.add_argument("--input", required=True,
                   help="text file, one candidate line per line (local, private)")
    p.add_argument("--out", required=True, help="pack directory (private)")
    p.add_argument("--n", type=int, default=300)
    p = sub.add_parser("labeling-score")
    p.add_argument("--pack", required=True, help="pack directory")
    p.add_argument("--gold", required=True, help="human gold JSONL")
    p = sub.add_parser("thought-add"); p.add_argument("thought_type")
    p.add_argument("text")
    p.add_argument("--source", default="auto")
    p.add_argument("--source-trust", type=float, default=1.0)
    p.add_argument("--confidence", type=float, default=0.5)
    p.add_argument("--item", type=int); p.add_argument("--decision", type=int)
    p.add_argument("--correction", type=int)
    p.add_argument("--domain", default="", help="comma-separated labels")
    p.add_argument("--risk", default="", help="comma-separated labels")
    p = sub.add_parser("thought-list"); p.add_argument("--type")
    p.add_argument("--item", type=int); p.add_argument("--correction", type=int)
    p.add_argument("--limit", type=int, default=50)
    sub.add_parser("thought-stats")
    p = sub.add_parser("thought-outcome"); p.add_argument("id", type=int)
    p.add_argument("outcome"); p.add_argument("--detail", default="")
    p.add_argument("--source", default="auto")
    p.add_argument("--source-trust", type=float, default=1.0)
    p = sub.add_parser("thought-backfill")
    p.add_argument("--supervisor-log", help="markdown file to decompose")
    p.add_argument("--premise-ledger", help="markdown file to decompose")
    p = sub.add_parser("converse")
    p.add_argument("--topic", required=True)
    p.add_argument("--rounds", type=int, default=6)
    p.add_argument("--max-thoughts", type=int, default=120)
    p.add_argument("--item", type=int)
    p.add_argument("--executor-family", default="local-rules")
    p.add_argument("--judge-family",
                   help="premise-judge model family; must differ from "
                        "executor family (anti-echo)")
    p.add_argument("--aggregate", action="store_true",
                   help="anonymized counts only, no topic/turn text")
    p.add_argument("--value-if-change", type=float, default=1.0)
    p.add_argument("--round-cost", type=float, default=0.01,
                   help="EVI stopping: continue only if EVI > cost")
    sub.add_parser("roles")
    sub.add_parser("hierarchy-show")
    p = sub.add_parser("delegate-check"); p.add_argument("from_layer")
    p.add_argument("to_layer"); p.add_argument("--depth", type=int, default=0)
    p.add_argument("--budget", type=float); p.add_argument("--spent", type=float, default=0.0)
    p.add_argument("--role"); p.add_argument("--write")
    p = sub.add_parser("escalate"); p.add_argument("from_layer")
    p.add_argument("trigger")
    p = sub.add_parser("runtime-run",
                       help="spawn agents from a JSON plan under "
                            "hierarchy contracts (docs/19)")
    p.add_argument("--plan", required=True,
                   help="JSON plan file: {budget, timeout_s, "
                        "max_parallel, agents:[...]}")
    p.add_argument("--bus", default="chief-bus.db",
                   help="persistent message-bus SQLite path")
    p.add_argument("--trace", help="append trace spans as JSONL")
    p = sub.add_parser("runtime-demo",
                       help="synthetic vessel run: coordinator, two "
                            "worker subprocesses, judge, synthesis")
    p.add_argument("--bus", default=":memory:",
                   help="persistent message-bus SQLite path")
    p.add_argument("--trace", help="append trace spans as JSONL")
    p = sub.add_parser("belief-edge-add")
    p.add_argument("from_thought", type=int)
    p.add_argument("to_thought", type=int)
    p.add_argument("relation", help="supports|contradicts|derives_from")
    p.add_argument("--weight", type=float, default=0.5)
    p.add_argument("--source", default="auto")
    p = sub.add_parser("belief-edge-eval"); p.add_argument("edge_id", type=int)
    p.add_argument("oos_delta", type=float)
    p.add_argument("--detail", default=""); p.add_argument("--source", default="auto")
    sub.add_parser("belief-stats")
    p = sub.add_parser("belief-strength"); p.add_argument("thought_id", type=int)
    p = sub.add_parser("proxy-check"); p.add_argument("domain")
    p.add_argument("--reversible", action="store_true")
    p.add_argument("--spending", action="store_true")
    p.add_argument("--external-sending", action="store_true")
    p.add_argument("--people-or-contract", action="store_true")
    p.add_argument("--text", default=None,
                   help="decision text: the gate reads it, not only flags")
    p = sub.add_parser("decision-text-scan"); p.add_argument("text")
    p = sub.add_parser("mass-correct")
    p.add_argument("pvalues", help="comma-separated p-values")
    p.add_argument("--method", default="bonferroni",
                   choices=["bonferroni", "bh"])
    p.add_argument("--alpha", type=float, default=0.05)
    p = sub.add_parser("claim-register"); p.add_argument("claim_key")
    p.add_argument("holdout_ids", help="comma-separated holdout ids")
    p = sub.add_parser("claim-confirm"); p.add_argument("claim_key")
    p.add_argument("holdout_ids", help="comma-separated holdout ids")
    p.add_argument("result")
    p = sub.add_parser("proxy-shadow"); p.add_argument("domain")
    p.add_argument("proposed"); p.add_argument("--owner-decision")
    p.add_argument("--executed", action="store_true")
    p = sub.add_parser("proxy-overturn"); p.add_argument("domain")
    p.add_argument("--log-id", type=int)
    sub.add_parser("proxy-stats")
    p = sub.add_parser("psych-observe"); p.add_argument("domain"); p.add_argument("variable")
    p.add_argument("value", type=float); p.add_argument("--source", default="observed")
    p.add_argument("--signal", required=True); p.add_argument("--confidence", type=float, default=0.5)
    p.add_argument("--thought-id", type=int)
    p = sub.add_parser("psych-correct"); p.add_argument("domain"); p.add_argument("variable")
    p.add_argument("value", type=float); p.add_argument("--signal", default="owner correction")
    sub.add_parser("psych-state")
    p = sub.add_parser("psych-check"); p.add_argument("text"); p.add_argument("--urgent", action="store_true")
    p = sub.add_parser("psych-report-plan"); p.add_argument("--urgent", action="store_true")
    p = sub.add_parser("psych-premise-check"); p.add_argument("text")
    p = sub.add_parser("decision-outcome"); p.add_argument("id", type=int)
    p.add_argument("outcome")
    p = sub.add_parser("cost-add"); p.add_argument("role"); p.add_argument("amount", type=float)
    p.add_argument("--detail", default="")
    sub.add_parser("costs")
    p = sub.add_parser("vision-set"); p.add_argument("statement")
    p.add_argument("--constants", default=""); p.add_argument("--non-goals", default="")
    p.add_argument("--values", default=""); p.add_argument("--risk", default="")
    p.add_argument("--capital", default=""); p.add_argument("--horizon", default="")
    p.add_argument("--success", default=""); p.add_argument("--failure", default="")
    sub.add_parser("vision")
    p = sub.add_parser("diagnose-add"); p.add_argument("area")
    p.add_argument("--score", type=float); p.add_argument("--evidence")
    sub.add_parser("diagnose")
    sub.add_parser("board-report")
    p = sub.add_parser("serve"); p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8791)
    p = sub.add_parser("dashboard",
                       help="read-only local dashboard (register/metrics/"
                            "queue/traces/health)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8792)
    p.add_argument("--allow-remote", action="store_true",
                   help="allow a non-loopback bind (no auth in the "
                        "dashboard: only behind TLS + auth you operate)")
    p = sub.add_parser("metrics-export",
                       help="export register metrics without opening the "
                            "register read-write")
    p.add_argument("--format", choices=("prometheus", "json"),
                   default="prometheus")
    p = sub.add_parser("watch"); p.add_argument("--dir", default="inbox")
    p.add_argument("--interval", type=int, default=30)
    p.add_argument("--passes", type=int)
    p = sub.add_parser("media-ingest"); p.add_argument("path")
    p.add_argument("--store", default="media-ingest.jsonl")
    p = sub.add_parser("media-stats")
    p.add_argument("--store", default="media-ingest.jsonl")
    p = sub.add_parser("graph-import")
    p.add_argument("--team"); p.add_argument("--channel"); p.add_argument("--chat")
    p.add_argument("--top", type=int, default=50)
    p = sub.add_parser("import-feed"); p.add_argument("url")
    p.add_argument("--source")
    p.add_argument("--tier", default="external",
                   choices=("owner", "known", "external"))
    p = sub.add_parser("import-mbox"); p.add_argument("path")
    p.add_argument("--source")
    p.add_argument("--tier", default="external",
                   choices=("owner", "known", "external"))
    p = sub.add_parser("import-ics"); p.add_argument("path")
    p.add_argument("--source")
    p.add_argument("--tier", default="external",
                   choices=("owner", "known", "external"))
    p = sub.add_parser("filedrop"); p.add_argument("--dir", default="inbox")
    p.add_argument("--tier", default="external",
                   choices=("owner", "known", "external"))
    p.add_argument("--no-move", action="store_true",
                   help="import in place; do not move to processed/failed")
    p.add_argument("--settle-seconds", type=float, default=0,
                   help="defer files modified more recently than this")
    p = sub.add_parser("scheduler"); p.add_argument("--schedule")
    p.add_argument("--out"); p.add_argument("--inbox", default="inbox")
    p.add_argument("--interval", type=float, default=60)
    p.add_argument("--lockfile", default="chief-scheduler.lock")
    p.add_argument("--heartbeat", default="chief-scheduler-heartbeat.json")
    p.add_argument("--max-ticks", type=int)
    p.add_argument("--filedrop-dir",
                   help="also scan this drop directory each tick")
    p.add_argument("--filedrop-tier", default="external",
                   choices=("owner", "known", "external"))
    p = sub.add_parser("scheduler-status")
    p.add_argument("--heartbeat", default="chief-scheduler-heartbeat.json")
    p.add_argument("--max-age-seconds", type=float, default=300)
    p = sub.add_parser("backup"); p.add_argument("--out", required=True,
                   help="archive .zip path, or a directory for a "
                        "timestamped archive inside it")
    p.add_argument("--include", action="append", default=[],
                   help="extra file/dir to archive (repeatable)")
    p = sub.add_parser("backup-verify"); p.add_argument("archive")
    p = sub.add_parser("restore"); p.add_argument("archive")
    p.add_argument("--force", action="store_true",
                   help="replace an existing register (a pre-restore "
                        "copy is kept beside it)")
    p.add_argument("--extract-dir",
                   help="also extract archived extra files here")
    args = parser.parse_args(argv)
    now = parse_dt(args.now) if args.now else None

    if args.cmd in ("hierarchy-show", "delegate-check", "escalate"):
        from . import hierarchy as _h
        if args.cmd == "hierarchy-show":
            print(json.dumps(_h.hierarchy_show(), indent=2))
        elif args.cmd == "delegate-check":
            print(json.dumps(_h.delegate_check(
                args.from_layer, args.to_layer, depth=args.depth,
                budget=args.budget, spent=args.spent,
                role=args.role, write=args.write), indent=2))
        else:
            try:
                print(json.dumps(_h.escalate(args.from_layer,
                                             args.trigger), indent=2))
            except ValueError as exc:
                raise SystemExit(str(exc))
        return 0
    if args.cmd in ("runtime-run", "runtime-demo"):
        from . import runtime as _runtime
        try:
            if args.cmd == "runtime-demo":
                result = _runtime.run_demo(bus_path=args.bus,
                                           trace_path=args.trace)
            else:
                plan = json.loads(Path(args.plan).read_text(
                    encoding="utf-8"))
                result = _runtime.run_plan(plan, bus_path=args.bus,
                                           trace_path=args.trace)
        except (ValueError, OSError) as exc:
            raise SystemExit(f"runtime plan refused: {exc}")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["ok"] else 1
    if args.cmd in ("media-ingest", "media-stats"):
        from . import media as _media
        if args.cmd == "media-ingest":
            items=[json.loads(l) for l in Path(args.path).read_text(encoding="utf-8").splitlines() if l.strip()]
            print(json.dumps(_media.ingest(args.store, items)))
        else:
            print(json.dumps(_media.aggregates(args.store), ensure_ascii=False))
        return 0
    if args.cmd == "demo":
        result = run_demo(now=now)
        print("SYNTHETIC DEMO (invented company and people)")
        print(json.dumps({k: v for k, v in result.items()
                          if k not in ("market_brief", "evolution_review", "board_report")},
                         indent=2))
        print("\n--- market brief ---\n" + result["market_brief"])
        print("\n--- evolution review ---\n" + result["evolution_review"])
        print("\n--- board report ---\n" + result["board_report"])
        return 0
    if args.cmd == "doctor":
        ok = True
        checks = list(core.doctor(args.db, args.schedule))
        if args.full:
            from .observability import doctor_expansion
            checks += doctor_expansion(args.db, args.schedule,
                                       host=args.host, port=args.port)
        for name, passed, detail in checks:
            print(f"{'PASS' if passed else 'FAIL'} {name}: {detail}")
            ok = ok and passed
        return 0 if ok else 1
    # Dashboard / metrics-export run before Register(args.db) on
    # purpose: opening the register creates/migrates it, and these
    # paths are read-only by contract (mode=ro snapshot).
    if args.cmd == "dashboard":
        from .dashboard import serve_dashboard
        return serve_dashboard(args.db, host=args.host, port=args.port,
                               allow_remote=args.allow_remote)
    if args.cmd == "metrics-export":
        from .dashboard import collect_snapshot
        from .observability import snapshot_metrics
        snapshot = collect_snapshot(args.db)
        registry = snapshot_metrics(snapshot)
        if args.format == "json":
            print(json.dumps({"snapshot_metrics": snapshot["metrics"],
                              "health": snapshot["health"],
                              "registry": registry.to_dict()}, indent=2))
        else:
            print(registry.to_prometheus(), end="")
        return 0 if snapshot["health"]["ok"] else 1
    # Backup family likewise runs before Register(args.db) opens the
    # register: restore must never replace a database file this
    # process holds open.
    if args.cmd in ("backup", "backup-verify", "restore",
                    "scheduler-status"):
        if args.cmd == "scheduler-status":
            from .scheduler import watchdog_status
            verdict = watchdog_status(args.heartbeat,
                                      args.max_age_seconds, now=now)
            print(json.dumps(verdict, indent=2))
            return 0 if verdict["healthy"] else 1
        from . import backup as _backup
        try:
            if args.cmd == "backup":
                print(json.dumps(_backup.create_backup(
                    args.db, args.out, include=args.include, now=now),
                    indent=2))
                return 0
            if args.cmd == "backup-verify":
                verdict = _backup.verify_backup(args.archive)
                print(json.dumps(verdict, indent=2))
                return 0 if verdict["ok"] else 1
            print(json.dumps(_backup.restore_backup(
                args.archive, args.db, extract_dir=args.extract_dir,
                force=args.force, now=now), indent=2))
            return 0
        except (ValueError, FileExistsError, OSError) as exc:
            raise SystemExit(str(exc))

    reg = Register(args.db)
    try:
        if args.cmd == "init":
            print(f"register ready at {args.db}")
        elif args.cmd == "add":
            item_id, merged = reg.add_item(args.kind, args.title, owner=args.owner,
                                           due=args.due, blocker=args.blocker,
                                           needs_confirmation=not (args.owner and args.due),
                                           now=now)
            print(f"{'merged into' if merged else 'added'} #{item_id}")
        elif args.cmd == "list":
            _print_items(reg.list_items(args.kind, args.status, args.owner))
        elif args.cmd == "update":
            item = reg.update_item(args.id, now=now, status=args.status,
                                   owner=args.owner, due=args.due,
                                   blocker=args.blocker)
            _print_items([item])
        elif args.cmd == "close":
            _print_items([reg.close_item(args.id, now=now)])
        elif args.cmd == "import":
            stats = core.import_records(
                reg, core.load_records(args.path, source=args.source), now=now)
            print(json.dumps(stats, indent=2))
        elif args.cmd == "stale":
            _print_items(reg.stale_items(args.days, now=now))
        elif args.cmd == "decisions":
            _print_items(reg.decision_queue(now=now))
        elif args.cmd == "conflicts":
            for c in reg.conflicts():
                print(f"conflict on item {c['item_id']}: {c['detail']} <- {c['source_ref']}")
            if not reg.conflicts():
                print("(none)")
        elif args.cmd == "run-due":
            results = core.run_due(reg, core.load_schedule(args.schedule),
                                   out_dir=args.out, now=now, inbox_dir="inbox")
            for r in results:
                print(f"{r['job']}: {r['status']} {r['detail']}")
            if not results:
                print("no jobs due")
        elif args.cmd == "status":
            print(core.watchdog_report(reg, core.load_schedule(args.schedule), now=now))
        elif args.cmd == "import-research":
            print(f"imported {core.import_research_notes(reg, args.path, now=now)} notes")
        elif args.cmd == "brief":
            print(core.market_brief(reg, now=now))
        elif args.cmd == "gap-add":
            item_id, score = core.add_gap(reg, args.title, args.leverage,
                                          args.frequency, args.risk, args.effort, now=now)
            print(f"gap #{item_id} score {score}")
        elif args.cmd == "gaps":
            for g in core.ranked_gaps(reg):
                print(f"({g['score']}) #{g['id']} {g['title']}")
        elif args.cmd == "correction-add":
            core.add_correction(reg, args.detail, now=now)
            print("correction logged")
        elif args.cmd == "review":
            print(core.evolution_review(reg, now=now))
        elif args.cmd == "metrics":
            print(json.dumps(core.metrics(reg, now=now), indent=2))
        elif args.cmd == "inbox":
            print(json.dumps(core.process_inbox(reg, args.dir, now=now), indent=2))
        elif args.cmd == "audit":
            print(core.audit_jsonl(reg))
        elif args.cmd == "priorities":
            _print_items(core.priorities(reg, now=now))
        elif args.cmd == "decision-add":
            rev_fields = {}
            for key, value in (
                    ("amount_usd", args.amount_usd),
                    ("detection_hours", args.detection_hours),
                    ("rollback_cost", args.rollback_cost),
                    ("people_affected", args.people_affected),
                    ("past_overturns", args.past_overturns)):
                if value is not None:
                    rev_fields[key] = value
            if rev_fields or args.premise_trigger:
                rev_fields["premise_trigger"] = args.premise_trigger
                rev_fields["revert_method"] = args.revert_method or None
            try:
                item_id = core.add_decision(
                    reg, args.title, why=args.why, options=args.options,
                    premises=args.premises, review_date=args.review_date,
                    now=now, reversible=args.reversible,
                    reversibility_fields=rev_fields or None)
            except core.PremiseViolation as exc:
                raise SystemExit(f"rejected by premise ledger: {exc}")
            print(f"decision #{item_id} recorded with its why")
        elif args.cmd == "premise-add":
            premise_id = reg.add_premise(args.subject, args.rule,
                                         keywords=args.keywords, now=now)
            print(f"premise #{premise_id} recorded")
        elif args.cmd == "premise-list":
            for premise in reg.list_premises():
                print(f"#{premise['id']} {premise['subject']}: {premise['rule']} "
                      f"[keywords: {premise['keywords']}]")
            if not reg.list_premises():
                print("(none)")
        elif args.cmd == "premise-assess":
            from . import atlas
            try:
                print(json.dumps(atlas.assess_premise(
                    reg, args.premise_id, args.dependency,
                    args.uncertainty, args.impact,
                    args.cheapest_falsification, source=args.source,
                    now=now), indent=2, ensure_ascii=False))
            except ValueError as exc:
                raise SystemExit(str(exc))
        elif args.cmd == "premise-attack-queue":
            from . import atlas
            queue = atlas.premise_attack_queue(reg)
            print(json.dumps(
                atlas.premise_attack_aggregate(queue) if args.aggregate
                else queue, indent=2, ensure_ascii=False))
        elif args.cmd == "authority-envelope-add":
            from . import atlas
            envelope = atlas.register_envelope(reg, atlas.DecisionEnvelope(
                name=args.name, max_exposure=args.max_exposure,
                allowed_actions=tuple(a for a in args.allowed.split(",") if a),
                forbidden_actions=tuple(
                    a for a in args.forbidden.split(",") if a),
                hard_gates=tuple(g for g in args.hard_gates.split(",") if g)),
                now=now)
            print(f"envelope '{envelope.name}' registered "
                  f"(max_exposure {envelope.max_exposure})")
        elif args.cmd == "authority-check":
            from . import atlas
            gates = {}
            for part in args.gates.split(","):
                if "=" in part:
                    name, result = part.split("=", 1)
                    gates[name.strip()] = result.strip().lower() in (
                        "pass", "true", "1", "yes")
            try:
                verdict = atlas.check_authority(
                    reg, args.envelope, args.action, args.exposure,
                    confidence=args.confidence, hard_gate_results=gates,
                    now=now)
            except ValueError as exc:
                raise SystemExit(str(exc))
            print(json.dumps(verdict, indent=2, ensure_ascii=False))
            if not verdict["allowed"]:
                raise SystemExit(2)
        elif args.cmd == "thought-quality":
            from . import atlas
            try:
                print(json.dumps(atlas.thought_quality_dimensions(
                    reg, args.id), indent=2, ensure_ascii=False))
            except ValueError as exc:
                raise SystemExit(str(exc))
        elif args.cmd == "label-add":
            try:
                label_id = reg.add_label(
                    args.item_id, args.label, weight=args.weight,
                    source=args.source, source_trust=args.source_trust,
                    invalidate=args.invalidate, now=now,
                    principal=_owner_principal())
            except (ValueError, PermissionError) as exc:
                raise SystemExit(str(exc))
            kind = "invalidation" if args.invalidate else "label"
            print(f"{kind} assertion #{label_id} recorded for item "
                  f"#{args.item_id}: {args.label} (weight {args.weight})")
        elif args.cmd == "label-state":
            print(json.dumps(reg.label_state(
                args.item_id, now=now, half_life_days=args.half_life_days),
                indent=2))
        elif args.cmd == "label-vector":
            print(json.dumps(reg.label_vector(
                args.item_id, now=now, half_life_days=args.half_life_days),
                indent=2))
        elif args.cmd == "diagnosis-log":
            text = core.self_diagnosis_log(reg, now=now)
            if args.out:
                Path(args.out).write_text(text + "\n", encoding="utf-8")
                print(f"self-diagnosis written to {args.out}")
            else:
                print(text)
        elif args.cmd == "event-list":
            for e in reg.list_events(item_id=args.item,
                                     event_type=args.type,
                                     limit=args.limit):
                print(f"{e['ts']} {e['event_type']} "
                      f"item={e['item_id']} {e['detail'] or ''}")
        elif args.cmd == "invariants":
            from .invariants import check_invariants
            print(json.dumps(check_invariants(
                reg, now=now,
                schedule=core.load_schedule(args.schedule)),
                indent=2))
        elif args.cmd == "auto-label":
            print(json.dumps(core.auto_label(reg, now=now), indent=2))
        elif args.cmd == "predict":
            if args.item_id:
                print(json.dumps(core.predict_item(reg, args.item_id,
                                                   now=now), indent=2))
            else:
                print(json.dumps(core.predict_all(reg, now=now,
                                                  limit=args.limit),
                                 indent=2))
        elif args.cmd == "weights-show":
            print(json.dumps(core.get_weights(reg), indent=2))
        elif args.cmd == "weights-update":
            print(json.dumps(core.update_weights(reg, now=now), indent=2))
        elif args.cmd == "prediction-backtest":
            print(json.dumps(core.prediction_backtest(reg, now=now),
                             indent=2))
        elif args.cmd == "calibration":
            from . import calibration
            print(json.dumps(calibration.calibration_report(reg, now=now),
                             indent=2))
        elif args.cmd == "thought-verify":
            from . import thoughts
            print(json.dumps(thoughts.verify_thought_chain(reg),
                             indent=2))
        elif args.cmd == "propose-fields":
            from . import capability
            proposals = capability.propose_missing_fields(
                reg, args.item_id, context_text=args.context,
                author=args.author, now=now)
            result = {"proposals": proposals}
            if args.apply:
                result["applied"] = capability.apply_proposals(
                    reg, args.item_id, proposals,
                    min_confidence=args.min_confidence, now=now)
            print(json.dumps(result, indent=2))
        elif args.cmd == "premise-scan":
            from . import capability
            print(json.dumps(capability.premise_flag_scan(reg, now=now),
                             indent=2))
        elif args.cmd == "premise-check":
            from . import strength
            judge = None
            if args.judge == "free-router":
                from .providers import Router
                try:
                    judge = strength.RouterJudge(
                        Router(), executor_family=args.executor_family,
                        synthetic_declared=args.declare_synthetic)
                except ValueError as exc:
                    raise SystemExit(str(exc))
            try:
                verdict = strength.judge_premises(
                    reg, args.text, judge=judge,
                    executor_family=args.executor_family, now=now)
            except Exception as exc:
                print(json.dumps({"needs_confirmation": True,
                                  "error": str(exc)}, indent=2))
                raise SystemExit(2)
            if judge is not None:
                verdict["judge_route"] = judge.last_result
            print(json.dumps(verdict, indent=2, ensure_ascii=False))
        elif args.cmd == "derive-labels":
            from . import strength
            print(json.dumps(strength.derive_work_labels(reg, now=now),
                             indent=2))
        elif args.cmd == "queue-rank":
            from . import strength
            ranked = strength.rank_decision_queue(reg, now=now)
            if args.aggregate:
                print(json.dumps(
                    strength.queue_rank_aggregate(ranked, top=args.top),
                    indent=2))
            else:
                lines = [f"{i['rank']}. [{i['tier']} {i['rank_score']}] "
                         f"#{i['id']} {i['title']} "
                         f"(basis: {'; '.join(i['rank_basis'])})"
                         for i in ranked]
                if args.out:
                    Path(args.out).write_text(
                        "# Decision queue, ranked\n\n"
                        + "\n".join(lines) + "\n")
                    print(f"ranked {len(ranked)} items -> {args.out}")
                else:
                    print("\n".join(lines[:args.top]))
        elif args.cmd == "correction-gold":
            from . import strength
            pack, aggregate = strength.correction_gold(reg)
            if args.out:
                Path(args.out).write_text(json.dumps(
                    pack, indent=2, ensure_ascii=False))
            print(json.dumps(aggregate, indent=2))
        elif args.cmd == "labeling-pack":
            from . import labeling
            lines = Path(args.input).read_text(
                encoding="utf-8").splitlines()
            queue, blind, manifest = labeling.build_pack(
                lines, n=args.n)
            labeling.write_pack(args.out, queue, blind, manifest)
            print(json.dumps(manifest, indent=2))
        elif args.cmd == "labeling-score":
            from . import labeling
            pack = Path(args.pack)
            queue = [json.loads(l) for l in
                     (pack / "queue.jsonl").read_text(
                         encoding="utf-8").splitlines() if l.strip()]
            manifest = json.loads((pack / "manifest.json").read_text(
                encoding="utf-8"))
            gold = [json.loads(l) for l in
                    Path(args.gold).read_text(
                        encoding="utf-8").splitlines() if l.strip()]
            try:
                print(json.dumps(labeling.score_pack(
                    queue, gold, manifest), indent=2))
            except ValueError as exc:
                raise SystemExit(str(exc))
        elif args.cmd == "thought-add":
            from . import thoughts
            try:
                tid, created = thoughts.add_thought(
                    reg, args.thought_type, args.text, source=args.source,
                    source_trust=args.source_trust,
                    confidence=args.confidence, item_id=args.item,
                    decision_id=args.decision, correction_id=args.correction,
                    domain_labels=[s for s in args.domain.split(",") if s],
                    risk_labels=[s for s in args.risk.split(",") if s],
                    now=now, principal=_owner_principal())
            except (ValueError, PermissionError) as exc:
                raise SystemExit(str(exc))
            print(f"{'added' if created else 'already recorded'} "
                  f"thought #{tid} [{args.thought_type}]")
        elif args.cmd == "thought-list":
            from . import thoughts
            for t in thoughts.list_thoughts(
                    reg, thought_type=args.type, item_id=args.item,
                    correction_id=args.correction, limit=args.limit):
                print(f"#{t['id']} [{t['thought_type']} w={t['weight']}] "
                      f"{t['text'][:120]} <- {t['source']}")
        elif args.cmd == "thought-stats":
            from . import thoughts
            print(json.dumps(thoughts.thought_stats(reg), indent=2))
        elif args.cmd == "thought-outcome":
            from . import thoughts
            try:
                oid, created = thoughts.record_thought_outcome(
                    reg, args.id, args.outcome, detail=args.detail,
                    source=args.source, source_trust=args.source_trust,
                    now=now, principal=_owner_principal())
            except (ValueError, PermissionError) as exc:
                raise SystemExit(str(exc))
            print(f"{'recorded' if created else 'already recorded'} "
                  f"outcome #{oid} for thought #{args.id}: {args.outcome}; "
                  f"weight {thoughts.thought_weight(reg, args.id)}")
        elif args.cmd == "thought-backfill":
            from . import thoughts
            print(json.dumps(thoughts.backfill_thoughts(
                reg,
                supervisor_log_text=(Path(args.supervisor_log).read_text(
                    encoding="utf-8") if args.supervisor_log else None),
                premise_ledger_text=(Path(args.premise_ledger).read_text(
                    encoding="utf-8") if args.premise_ledger else None),
                now=now), indent=2))
        elif args.cmd == "converse":
            from . import dialectic
            try:
                result = dialectic.converse(
                    reg, args.topic, rounds=args.rounds,
                    max_thoughts=args.max_thoughts, item_id=args.item,
                    executor_family=args.executor_family,
                    judge_family=args.judge_family, now=now,
                    value_if_change=args.value_if_change,
                    round_cost=args.round_cost)
            except ValueError as exc:
                raise SystemExit(str(exc))
            if args.aggregate:
                print(json.dumps(dialectic.converse_aggregate(result),
                                 indent=2))
            else:
                print(json.dumps({k: v for k, v in result.items()
                                  if k != "turn_detail"}, indent=2,
                                 ensure_ascii=False))
        elif args.cmd == "roles":
            from . import dialectic
            for name, mandate in dialectic.ROLES:
                print(f"{name}: {mandate}")
            print(f"total: {len(dialectic.ROLES)} roles")
        elif args.cmd == "belief-edge-add":
            from . import belief
            try:
                eid, created = belief.add_edge(
                    reg, args.from_thought, args.to_thought,
                    args.relation, weight=args.weight,
                    source=args.source, now=now)
            except ValueError as exc:
                raise SystemExit(str(exc))
            print(f"{'added' if created else 'already recorded'} "
                  f"belief edge #{eid}: {args.relation}")
        elif args.cmd == "belief-edge-eval":
            from . import belief
            try:
                vid, created = belief.record_edge_evaluation(
                    reg, args.edge_id, args.oos_delta,
                    detail=args.detail, source=args.source, now=now)
            except ValueError as exc:
                raise SystemExit(str(exc))
            print(json.dumps({"evaluation_id": vid, "created": created,
                              **belief.edge_effective_weight(
                                  reg, args.edge_id, now=now)}, indent=2))
        elif args.cmd == "belief-stats":
            from . import belief
            print(json.dumps(belief.belief_stats(reg, now=now), indent=2))
        elif args.cmd == "belief-strength":
            from . import belief
            try:
                print(json.dumps(belief.belief_strength(
                    reg, args.thought_id, now=now), indent=2))
            except ValueError as exc:
                raise SystemExit(str(exc))
        elif args.cmd == "proxy-check":
            from . import proxy
            print(json.dumps(proxy.can_execute(
                reg, args.domain,
                reversible=True if args.reversible else None,
                spending=args.spending,
                external_sending=args.external_sending,
                people_or_contract=args.people_or_contract,
                text=args.text), indent=2))
        elif args.cmd == "decision-text-scan":
            from . import crucible
            print(json.dumps(crucible.scan_decision_text(args.text),
                             indent=2, ensure_ascii=False))
        elif args.cmd == "mass-correct":
            from . import crucible
            pvalues = [float(x) for x in args.pvalues.split(",") if x]
            fn = (crucible.bonferroni if args.method == "bonferroni"
                  else crucible.benjamini_hochberg)
            print(json.dumps(fn(pvalues, args.alpha), indent=2))
        elif args.cmd == "claim-register":
            from . import crucible
            try:
                print(json.dumps(crucible.register_claim(
                    reg, args.claim_key,
                    args.holdout_ids.split(","), now=now), indent=2))
            except ValueError as exc:
                raise SystemExit(str(exc))
        elif args.cmd == "claim-confirm":
            from . import crucible
            try:
                print(json.dumps(crucible.confirm_once(
                    reg, args.claim_key, args.holdout_ids.split(","),
                    args.result, now=now), indent=2))
            except ValueError as exc:
                raise SystemExit(str(exc))
        elif args.cmd == "proxy-shadow":
            from . import proxy
            print(json.dumps(proxy.record_shadow(
                reg, args.domain, args.proposed,
                owner_decision=args.owner_decision,
                executed=args.executed, now=now), indent=2))
        elif args.cmd == "proxy-overturn":
            from . import proxy
            print(json.dumps(proxy.record_overturn(
                reg, args.domain, log_id=args.log_id, now=now), indent=2))
        elif args.cmd == "proxy-stats":
            from . import proxy
            print(json.dumps(proxy.proxy_stats(reg), indent=2))
        elif args.cmd.startswith("psych-"):
            from . import psych as _psych
            _led = _psych.PsychLedger(reg.db_path)
            try:
                if args.cmd == "psych-observe":
                    print(json.dumps({"id": _led.observe(args.domain, args.variable, args.value, source=args.source, signal=args.signal, confidence=args.confidence, thought_id=args.thought_id)}))
                elif args.cmd == "psych-correct":
                    print(json.dumps({"id": _led.correct(args.domain, args.variable, args.value, signal=args.signal)}))
                elif args.cmd == "psych-state":
                    print(json.dumps({"coverage": _led.coverage(), "state": {k: v for k, v in _led.current_state().items() if v["status"] != "unmeasured"}}, indent=2, ensure_ascii=False))
                elif args.cmd == "psych-check":
                    print(json.dumps(_psych.proxy_psych_check(_led.current_state(), args.text, urgent=args.urgent), indent=2, ensure_ascii=False))
                elif args.cmd == "psych-report-plan":
                    print(json.dumps(_psych.reporter_plan(_led.current_state(), urgent=args.urgent), indent=2, ensure_ascii=False))
                elif args.cmd == "psych-premise-check":
                    print(json.dumps(_psych.premise_psych_check(args.text, _led.current_state()), indent=2, ensure_ascii=False))
            except ValueError as exc:
                raise SystemExit(str(exc))
        elif args.cmd == "decision-outcome":
            item = core.record_decision_outcome(reg, args.id, args.outcome, now=now)
            print(f"decision #{item['id']} outcome recorded")
        elif args.cmd == "cost-add":
            core.record_cost(reg, args.role, args.amount, args.detail, now=now)
            print("cost recorded")
        elif args.cmd == "costs":
            print(json.dumps(core.cost_report(reg), indent=2))
        elif args.cmd == "vision-set":
            core.set_vision(reg, args.statement, constants=args.constants,
                            non_goals=args.non_goals, values_lines=args.values,
                            risk_appetite=args.risk, capital_envelope=args.capital,
                            horizon=args.horizon, success=args.success,
                            failure=args.failure, now=now)
            print("vision recorded")
        elif args.cmd == "vision":
            print(json.dumps(core.get_vision(reg), indent=2))
        elif args.cmd == "diagnose-add":
            core.add_diagnosis_entry(reg, args.area, score=args.score,
                                     evidence=args.evidence, now=now)
            print("diagnosis entry recorded")
        elif args.cmd == "diagnose":
            print(json.dumps(core.diagnosis_scorecard(reg), indent=2))
        elif args.cmd == "board-report":
            print(core.board_report(reg, now=now))
        elif args.cmd == "serve":
            from .adapters.webhook import serve
            return serve(reg, host=args.host, port=args.port)
        elif args.cmd == "watch":
            from .adapters.watch import watch
            watch(reg, inbox_dir=args.dir, interval_seconds=args.interval,
                  passes=args.passes)
            print("watch stopped")
        elif args.cmd == "graph-import":
            from .adapters.graph import GraphClient
            client = GraphClient()
            if args.chat:
                stats = client.import_chat(reg, args.chat, top=args.top, now=now)
            elif args.team and args.channel:
                stats = client.import_channel(reg, args.team, args.channel,
                                              top=args.top, now=now)
            else:
                raise SystemExit("graph-import needs --chat or --team + --channel")
            print(json.dumps(stats, indent=2))
        elif args.cmd == "import-feed":
            from .adapters.feeds import import_feed
            try:
                stats = import_feed(reg, args.url, source=args.source,
                                    now=now, trust_tier=args.tier)
            except (ValueError, OSError) as exc:
                raise SystemExit(str(exc))
            print(json.dumps(stats, indent=2))
        elif args.cmd == "import-mbox":
            from .adapters.mailbox_import import import_mbox
            try:
                stats = import_mbox(reg, args.path, source=args.source,
                                    now=now, trust_tier=args.tier)
            except (ValueError, OSError) as exc:
                raise SystemExit(str(exc))
            print(json.dumps(stats, indent=2))
        elif args.cmd == "import-ics":
            from .adapters.calendar_ics import import_ics
            try:
                stats = import_ics(reg, args.path, source=args.source,
                                   now=now, trust_tier=args.tier)
            except (ValueError, OSError) as exc:
                raise SystemExit(str(exc))
            print(json.dumps(stats, indent=2))
        elif args.cmd == "filedrop":
            from .adapters.filedrop import scan_once
            print(json.dumps(scan_once(
                reg, args.dir, now=now, trust_tier=args.tier,
                move=not args.no_move,
                settle_seconds=args.settle_seconds), indent=2))
        elif args.cmd == "scheduler":
            from .scheduler import LockHeld, run_scheduler
            schedule = core.load_schedule(args.schedule)

            def _tick(tick_now):
                parts = []
                if args.filedrop_dir:
                    from .adapters.filedrop import scan_once
                    dropped = scan_once(
                        reg, args.filedrop_dir, now=tick_now,
                        trust_tier=args.filedrop_tier)
                    parts.append(
                        f"filedrop {dropped['imported_files']} files, "
                        f"{dropped['failed']} failed")
                results = core.run_due(
                    reg, schedule, out_dir=args.out, now=tick_now,
                    inbox_dir=args.inbox)
                parts.append(", ".join(
                    f"{r['job']}:{r['status']}" for r in results)
                    or "no jobs due")
                return "; ".join(parts)

            try:
                summary = run_scheduler(
                    _tick, interval_seconds=args.interval,
                    lock_path=args.lockfile,
                    heartbeat_path=args.heartbeat,
                    max_ticks=args.max_ticks)
            except LockHeld as exc:
                raise SystemExit(str(exc))
            print(json.dumps(summary, indent=2))
        elif args.cmd == "screen":
            print(json.dumps(core.screen_score(json.loads(args.scores)), indent=2))
    finally:
        reg.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
