"""Command line entry point.

Examples:
    python -m browser_agent_lab run --goal A
    python -m browser_agent_lab run --goal B
    python -m browser_agent_lab run --goal C --profile ./profile --login
    python -m browser_agent_lab run --goal "Find the free AI agents course and open Unit 1"
    python -m browser_agent_lab docs
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _regenerate_docs() -> list[Path] | None:
    """Regenerate the documentation set in docs/generated/.

    Lazy, best-effort: generate_docs.py lives at the project root (not
    inside the package), so it is loaded by path here. Any failure is
    reported on stderr and swallowed: documentation generation must
    never break a run or change its exit code.
    """
    try:
        import importlib.util

        generator = Path(__file__).resolve().parent.parent / "generate_docs.py"
        spec = importlib.util.spec_from_file_location("generate_docs", generator)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {generator}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.generate()
    except Exception as exc:  # documentation must never break a run
        print(f"warning: documentation generation failed: {exc}", file=sys.stderr)
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="browser_agent_lab")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run one goal against the local demo site")
    run.add_argument("--goal", required=True,
                     help="a registered goal key (A, B or C) or a free-text goal")
    run.add_argument("--max-steps", type=int, default=20)
    run.add_argument("--budget", type=int, default=200,
                     help="step budget in units; each observe and act cycle costs units")
    run.add_argument("--headed", action="store_true", help="show the browser window")
    run.add_argument("--profile", default=None, metavar="DIR",
                     help="persistent browser profile directory (Playwright "
                          "launch_persistent_context); login state stored in the "
                          "profile carries over to later runs")
    run.add_argument("--login", action="store_true",
                     help="make sure a practice-site login session exists before "
                          "the run, reusing the profile's session when present; "
                          "uses the practice site's dummy credentials")
    sub.add_parser("docs", help="regenerate the documentation set in docs/generated/")
    args = parser.parse_args(argv)

    if args.command == "docs":
        written = _regenerate_docs()
        if written is None:
            return 1
        for path in written:
            print(f"wrote {path}")
        return 0

    if args.command == "run":
        from .agent import RunConfig, run_goal
        from .goals import GOALS, goal_from_text

        goal = GOALS[args.goal] if args.goal in GOALS else goal_from_text(args.goal)
        print(f"goal {goal.name}: {goal.text}")
        result = run_goal(
            goal,
            RunConfig(max_steps=args.max_steps, budget_units=args.budget,
                      headless=not args.headed,
                      profile_dir=args.profile, auto_login=args.login),
        )
        exit_code = 0 if result.verdict.passed else 1
        # The run is complete and its verdict is known: regenerate the
        # documentation set from the current codebase. Best effort only;
        # the exit code above is returned unchanged either way.
        _regenerate_docs()
        return exit_code
    return 2


if __name__ == "__main__":
    sys.exit(main())
