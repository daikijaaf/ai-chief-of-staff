"""Command line interface.

Usage:
    python -m multi_agent_lab run "task text" [--fail-worker NAME]
                                  [--fail-mode once|always]
                                  [--criteria "a,b,c"]
    python -m multi_agent_lab evaluate
    python -m multi_agent_lab evaluate-real   (opt-in; real model, network)
    python -m multi_agent_lab docs        regenerate docs/generated/ only

--fail-worker NAME            inject a failure into worker NAME on its
                              first attempt (the retry then succeeds)
--fail-worker NAME:always     shorthand for --fail-worker NAME
                              --fail-mode always (every attempt fails, so
                              the worker runs in degraded mode)
"""

from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

from .evaluate import run_evaluation, write_results
from .graph import run_task
from .workers import WORKER_NAMES

RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
CHECKPOINT_PATH = str(Path(__file__).resolve().parent.parent / "checkpoints.sqlite")


def _parse_fail_worker(raw: str) -> tuple[str, str]:
    if not raw:
        return "", ""
    if ":" in raw:
        name, mode = raw.split(":", 1)
        return name.strip(), mode.strip()
    return raw.strip(), "once"


def cmd_run(args: argparse.Namespace) -> int:
    fail_worker, fail_mode = _parse_fail_worker(args.fail_worker)
    if fail_worker and fail_worker not in WORKER_NAMES:
        print(f"error: --fail-worker must be one of {WORKER_NAMES}", file=sys.stderr)
        return 2
    criteria = (
        [c.strip() for c in args.criteria.split(",") if c.strip()]
        if args.criteria
        else None
    )
    state = run_task(
        args.task,
        criteria=criteria,
        fail_worker=fail_worker,
        fail_mode=fail_mode,
        checkpoint_path=CHECKPOINT_PATH,
        # A fresh thread per invocation: with a checkpointer, reusing a
        # thread id would merge the new run into the old run's state.
        thread_id=f"cli-{uuid.uuid4().hex[:8]}",
    )
    print("=== Run log ===")
    for line in state.get("log", []):
        print(f"- {line}")
    print()
    print("=== Final output ===")
    print(state.get("final_output", "(no final output produced)"))
    return 0


def _regenerate_docs() -> list:
    """Regenerate docs/generated/ via the stdlib-only generate_docs.py.

    Loaded by file path (it lives at the project root, outside the package)
    and guarded: a documentation failure must never break evaluation.
    """
    import importlib.util

    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "generate_docs", root / "generate_docs.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.generate_all()


def cmd_docs(args: argparse.Namespace) -> int:
    try:
        written = _regenerate_docs()
    except Exception as exc:  # noqa: BLE001 - reported, not hidden
        print(f"error: documentation generation failed: {exc}", file=sys.stderr)
        return 1
    for path in written:
        print(f"wrote {path}")
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    results = run_evaluation(checkpoint_path=CHECKPOINT_PATH)
    md_path, json_path = write_results(results, RESULTS_DIR)
    # Auto-generate the documentation set from the fresh results. Lazy and
    # guarded (NFR-04): doc failure warns, it never breaks evaluation.
    try:
        written = _regenerate_docs()
        print(f"Regenerated documentation set: {len(written)} files in docs/generated/")
    except Exception as exc:  # noqa: BLE001 - docs must not break evaluate
        print(f"warning: documentation generation failed: {exc}", file=sys.stderr)
    s = results["summary"]
    print("=== Comparison (neutral scorer, 6 tasks) ===")
    for mode in ("multi_agent", "single_agent"):
        m = s[mode]
        print(
            f"{mode}: completion={m['completion_rate']}, "
            f"mean score={m['mean_score']}/10, mean calls={m['mean_calls']}, "
            f"total calls={m['total_calls']}"
        )
    print(f"\nWrote {md_path} and {json_path}")
    return 0


def cmd_evaluate_real(args: argparse.Namespace) -> int:
    # Opt-in real-model path (M1/M2): makes network calls through the
    # registered Anthropic connector helper. Never runs by default.
    from .real_model import run_real_evaluation

    summary = run_real_evaluation()
    print("=== Real-model gold check (6 tasks) ===")
    print(
        f"outcomes passed: {summary['outcomes_passed']}/{summary['tasks_total']} "
        f"(achievement rate {summary['achievement_rate']})"
    )
    print(f"total estimated cost: ${summary['total_estimated_cost_usd']}")
    print(
        "cost per outcome: "
        + (
            f"${summary['cost_per_outcome_usd']}"
            if summary["cost_per_outcome_usd"] is not None
            else "not computable (no output passed)"
        )
    )
    print("\nWrote results/real_model/ (per-task records, summary.json, summary.md)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="multi_agent_lab")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="run one task through the pipeline")
    p_run.add_argument("task")
    p_run.add_argument("--fail-worker", default="")
    p_run.add_argument("--fail-mode", choices=["once", "always"], default="")
    p_run.add_argument("--criteria", default="")
    p_run.set_defaults(func=cmd_run)

    p_eval = sub.add_parser("evaluate", help="run the 6-task comparison")
    p_eval.set_defaults(func=cmd_evaluate)

    p_eval_real = sub.add_parser(
        "evaluate-real",
        help="opt-in: run the 6 tasks through the real-model path and "
        "check the outputs against the gold (makes network calls)",
    )
    p_eval_real.set_defaults(func=cmd_evaluate_real)

    p_docs = sub.add_parser("docs", help="regenerate docs/generated/ only")
    p_docs.set_defaults(func=cmd_docs)

    args = parser.parse_args(argv)
    if args.command == "run" and args.fail_mode:
        # An explicit --fail-mode overrides the mode parsed from NAME:mode.
        name, _ = _parse_fail_worker(args.fail_worker)
        args.fail_worker = f"{name}:{args.fail_mode}" if name else ""
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
