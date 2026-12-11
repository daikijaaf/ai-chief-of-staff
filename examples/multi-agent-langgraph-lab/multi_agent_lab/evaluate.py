"""Evaluation: 6 public-information tasks, multi-agent vs single-agent.

This is a structural comparison of two templates, not a measurement of
the effect of role separation: the single-agent baseline's premise
check is a single fixed line (see single_agent.py), and the rubric
below awards premise check points by the number of challenges, so most
of the score gap follows from how the two templates are built.

The scorer here (`neutral_score`) is deliberately separate from the
pipeline's Judge. It applies one rubric to the assembled outputs of both
modes, so the pipeline does not grade its own homework.

Neutral rubric (10 points):
- completeness:    2 passages or more = 1, 3 or more = 2
- citations:       some cited passages = 1, 3 or more = 2
- criteria cover:  fraction of criteria addressed, scaled to 3
- premise check:   1 premise challenge = 1, 2 or more = 2
- structure:       all three sections present and non-empty = 1

Cost proxy: model-call equivalents. For the pipeline this counts the
planner, every worker attempt, and every Judge pass. For the baseline
it is 1 by construction.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from .graph import run_task
from .single_agent import run_single_agent

TASKS = [
    {
        "task": "How does hybrid search improve retrieval in a RAG system, and what trade-offs does it introduce?",
        "criteria": ["hybrid search", "retrieval quality", "trade-offs"],
    },
    {
        "task": "Why is reranking used after initial retrieval, and how is its effect measured?",
        "criteria": ["reranking", "retrieval", "evaluation metrics"],
    },
    {
        "task": "What stopping conditions should a browser agent have, and why do they matter for cost?",
        "criteria": ["stopping conditions", "browser agent", "token budget"],
    },
    {
        "task": "How does query rewriting change retrieval results, and when can it hurt precision?",
        "criteria": ["query rewriting", "retrieval", "precision"],
    },
    {
        "task": "What does a checkpointer do in a LangGraph application, and when is recovery needed?",
        "criteria": ["checkpointer", "state", "recovery"],
    },
    {
        "task": "How should chunking choices be evaluated in a document retrieval system?",
        "criteria": ["chunking", "evaluation", "retrieval"],
    },
]


def neutral_score(outputs: dict, criteria: list[str]) -> float:
    research = outputs.get("research_output", "")
    analysis = outputs.get("analysis_output", "")
    critique = outputs.get("critique_output", "")

    passage_lines = [ln for ln in research.splitlines() if ln.startswith("- ")]
    cited = [ln for ln in passage_lines if "[source:" in ln]
    completeness = (1 if len(passage_lines) >= 2 else 0) + (
        1 if len(passage_lines) >= 3 else 0
    )
    citations = (1 if len(cited) >= 1 else 0) + (1 if len(cited) >= 3 else 0)

    sections = [ln for ln in analysis.splitlines() if "Criterion '" in ln]
    addressed = [
        ln for ln in sections if "addressed" in ln and "not addressed" not in ln
    ]
    coverage = (len(addressed) / len(criteria)) if criteria else 0.0
    criteria_score = round(3.0 * coverage, 2)

    challenges = [ln for ln in critique.splitlines() if "Premise challenge" in ln]
    premise = (1 if len(challenges) >= 1 else 0) + (1 if len(challenges) >= 2 else 0)

    structure = 1 if (research.strip() and analysis.strip() and critique.strip()) else 0

    return completeness + citations + criteria_score + premise + structure


def run_evaluation(checkpoint_path: str | None = None) -> dict:
    rows = []
    run_id = uuid.uuid4().hex[:8]  # fresh threads: see cli.py for why
    for i, item in enumerate(TASKS):
        task, criteria = item["task"], item["criteria"]

        state = run_task(
            task,
            criteria=criteria,
            checkpoint_path=checkpoint_path,
            thread_id=f"eval-{run_id}-{i}",
        )
        multi_outputs = {
            "research_output": state.get("research_output", ""),
            "analysis_output": state.get("analysis_output", ""),
            "critique_output": state.get("critique_output", ""),
        }
        multi = {
            "completed": bool(state.get("final_output")),
            "score": neutral_score(multi_outputs, criteria),
            "calls": state.get("calls_delta", 0),
        }

        single_raw = run_single_agent(task, criteria)
        single = {
            "completed": single_raw["completed"],
            "score": neutral_score(single_raw, criteria),
            "calls": single_raw["call_count"],
        }
        rows.append({"task": task, "multi_agent": multi, "single_agent": single})

    def summary(mode: str) -> dict:
        done = [r[mode] for r in rows]
        n = len(done)
        return {
            "completion_rate": round(sum(r["completed"] for r in done) / n, 3),
            "mean_score": round(sum(r["score"] for r in done) / n, 2),
            "mean_calls": round(sum(r["calls"] for r in done) / n, 2),
            "total_calls": sum(r["calls"] for r in done),
        }

    return {
        "tasks": rows,
        "summary": {
            "multi_agent": summary("multi_agent"),
            "single_agent": summary("single_agent"),
        },
    }


def write_results(results: dict, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "comparison.json"
    json_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    s = results["summary"]
    lines = [
        "# Comparison results",
        "",
        "Generated by `python -m multi_agent_lab evaluate`. "
        "Scores come from the neutral scorer in evaluate.py, not from the pipeline Judge.",
        "",
        "This is a structural comparison of two templates, not a measured effect of role separation. "
        "The single-agent baseline's premise check is a single fixed line in `single_agent.py`, "
        "and the rubric awards premise check points by the number of challenges produced, "
        "so most of the score gap follows from how the two templates are built. "
        "The numbers reproduce exactly on every run.",
        "",
        "| Mode | Completion rate | Mean rubric score (of 10) | Mean model-call equivalents | Total calls |",
        "|---|---|---|---|---|",
        f"| Multi-agent pipeline | {s['multi_agent']['completion_rate']} | "
        f"{s['multi_agent']['mean_score']} | {s['multi_agent']['mean_calls']} | "
        f"{s['multi_agent']['total_calls']} |",
        f"| Single agent | {s['single_agent']['completion_rate']} | "
        f"{s['single_agent']['mean_score']} | {s['single_agent']['mean_calls']} | "
        f"{s['single_agent']['total_calls']} |",
        "",
        "## Per task",
        "",
        "| # | Task | Multi score | Multi calls | Single score | Single calls |",
        "|---|---|---|---|---|---|",
    ]
    for i, row in enumerate(results["tasks"], 1):
        lines.append(
            f"| {i} | {row['task']} | {row['multi_agent']['score']} | "
            f"{row['multi_agent']['calls']} | {row['single_agent']['score']} | "
            f"{row['single_agent']['calls']} |"
        )
    md_path = out_dir / "comparison.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md_path, json_path
