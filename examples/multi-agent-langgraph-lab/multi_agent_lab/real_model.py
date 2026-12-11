"""Real-model path (opt-in): the 6 evaluation tasks answered by a real
language model, checked against the required-items gold.

This module is the C1 real-model route for this lab (requirements M1,
M2). It is never invoked by the deterministic pipeline: it runs only
through the explicit CLI subcommand `evaluate-real`. The default path
(`run`, `evaluate`) makes no network calls and needs no key.

Design: per task, two model calls.

- Worker call: the model receives the task, the criteria, and the
  evidence passages chosen by the lab's own deterministic retriever,
  and must answer as claim bullets, each ending with the citation of
  its evidence passage (prompt: prompts/real_model/worker.md).
- Judge call: the model checks that answer for coverage, grounding
  and form (prompt: prompts/real_model/judge.md). The Judge output is
  recorded; it is not the outcome measure.

The outcome measure is the gold check in this module (M3, C12):
rule-based citation checking against gold/required_items.json, with
a full review of every output by the confirmer recorded on top of
it in the run summary. Form scoring (the pipeline Judge, the neutral
scorer) stays in the deterministic comparison and is not mixed in
here (M2).

Calls go through the registered Anthropic connector helper
(anthropic_api.py), which handles the credential; this module never
sees an API key. Every call's rendered prompt, raw output, token
usage and estimated cost are written to results/real_model/.

Cost is an estimate: token usage returned by the API, priced at the
published claude-haiku-4-5 rates used when this was written
(input $1.00 per million tokens, output $5.00 per million tokens).
It is labelled an estimate everywhere it appears.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from .corpus import PASSAGES, retrieve
from .evaluate import TASKS

ROOT = Path(__file__).resolve().parent.parent
GOLD_PATH = ROOT / "gold" / "required_items.json"
PROMPTS_DIR = ROOT / "prompts" / "real_model"
RESULTS_DIR = ROOT / "results" / "real_model"
HELPER = (
    Path.home()
    / "workspace/custom-connectors/custom.anthropic/bin/anthropic_api.py"
)

MODEL = "claude-haiku-4-5"
WORKER_MAX_TOKENS = 1200
JUDGE_MAX_TOKENS = 400
EVIDENCE_K = 6
# Published per-million-token rates for claude-haiku-4-5 (estimate basis).
PRICE_INPUT_PER_MTOK = 1.00
PRICE_OUTPUT_PER_MTOK = 5.00

_CITATION_RE = re.compile(r"\[source: ([A-Za-z0-9_]+\.txt#\d+)\]")


# --------------------------------------------------------------------------
# Gold loading and checking
# --------------------------------------------------------------------------

def valid_passage_ids() -> set[str]:
    return {f"{p['source']}#{p['index']}" for p in PASSAGES}


def load_gold(path: Path = GOLD_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def gold_task_for(gold: dict, task_text: str) -> dict:
    for entry in gold["tasks"]:
        if entry["task"] == task_text:
            return entry
    raise KeyError(f"no gold entry for task: {task_text!r}")


def check_output(output: str, gold_task: dict, valid_ids: set[str]) -> dict:
    """Rule-based gold check of one worker output.

    - A required item is met when the output cites its evidence
      passage (citation presence, per the C12 checking rule).
    - Claim bullets are lines starting with "- ". A bullet explicitly
      marked NO EVIDENCE is a stated gap, not a claim. Any other
      bullet with no citation to an existing corpus passage is a
      claim without evidence; a citation to a passage ID that does
      not exist counts as no evidence and is listed as fabricated.
    - Passed = every item met and zero claims without evidence.
    """
    cited = _CITATION_RE.findall(output)
    cited_set = set(cited)
    fabricated = sorted(c for c in cited_set if c not in valid_ids)

    items = []
    for item in gold_task["required_items"]:
        met = all(ev in cited_set for ev in item["evidence"])
        items.append(
            {
                "item_id": item["item_id"],
                "evidence": item["evidence"],
                "cited": [ev for ev in item["evidence"] if ev in cited_set],
                "met": met,
            }
        )

    unsupported = []
    claim_bullets = 0
    for line in output.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        if "NO EVIDENCE" in stripped:
            continue
        claim_bullets += 1
        bullet_citations = _CITATION_RE.findall(stripped)
        if not any(c in valid_ids for c in bullet_citations):
            unsupported.append(stripped)

    return {
        "items": items,
        "items_met": sum(1 for i in items if i["met"]),
        "items_total": len(items),
        "claim_bullets": claim_bullets,
        "unsupported_claims": unsupported,
        "unsupported_count": len(unsupported),
        "fabricated_citations": fabricated,
        "passed": all(i["met"] for i in items) and not unsupported,
    }


# --------------------------------------------------------------------------
# Model calling (through the connector helper; injectable for tests)
# --------------------------------------------------------------------------

def estimate_cost_usd(usage: dict) -> float:
    input_tokens = (
        usage.get("input_tokens", 0)
        + usage.get("cache_creation_input_tokens", 0)
        + usage.get("cache_read_input_tokens", 0)
    )
    output_tokens = usage.get("output_tokens", 0)
    return round(
        input_tokens / 1_000_000 * PRICE_INPUT_PER_MTOK
        + output_tokens / 1_000_000 * PRICE_OUTPUT_PER_MTOK,
        6,
    )


def make_default_caller(artifact_dir: Path):
    """Build the real caller: one helper subprocess per call.

    Rendered prompts and raw responses are saved under
    artifact_dir/prompts/ so the run record holds the exact inputs
    and outputs. Returns dicts {text, usage, model, http_status}.
    """
    prompts_dir = artifact_dir / "prompts"
    prompts_dir.mkdir(parents=True, exist_ok=True)

    def caller(prompt: str, max_tokens: int, label: str) -> dict:
        prompt_file = prompts_dir / f"{label}.prompt.md"
        out_file = prompts_dir / f"{label}.response.txt"
        prompt_file.write_text(prompt, encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable,
                str(HELPER),
                "call",
                "--model",
                MODEL,
                "--max-tokens",
                str(max_tokens),
                "--prompt-file",
                str(prompt_file),
                "--out",
                str(out_file),
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        usage = {}
        model = MODEL
        status = None
        for line in proc.stdout.splitlines():
            if line.startswith("usage: "):
                usage = json.loads(line[len("usage: "):])
            elif line.startswith("model: "):
                model = line[len("model: "):].strip()
            elif line.startswith("http_status: "):
                status = int(line[len("http_status: "):].strip())
        if proc.returncode != 0 or status != 200:
            raise RuntimeError(
                f"Anthropic helper call '{label}' failed "
                f"(returncode {proc.returncode}, http_status {status}): "
                f"{proc.stdout[-500:]} {proc.stderr[-500:]}"
            )
        return {
            "text": out_file.read_text(encoding="utf-8"),
            "usage": usage,
            "model": model,
            "http_status": status,
        }

    return caller


def _render(template_name: str, **fields) -> str:
    template = (PROMPTS_DIR / template_name).read_text(encoding="utf-8")
    return template.format(**fields)


def _passages_block(passages: list[dict]) -> str:
    return "\n\n".join(f"{p['citation']} {p['text']}" for p in passages)


# --------------------------------------------------------------------------
# Running tasks and the full evaluation
# --------------------------------------------------------------------------

def run_task_real(
    task_index: int,
    task: str,
    criteria: list[str],
    gold_task: dict,
    caller,
    valid_ids: set[str],
) -> dict:
    passages = retrieve(task + " " + " ".join(criteria), top_k=EVIDENCE_K)
    block = _passages_block(passages)
    criteria_text = ", ".join(criteria)

    worker_prompt = _render(
        "worker.md", task=task, criteria=criteria_text, passages=block
    )
    worker = caller(worker_prompt, WORKER_MAX_TOKENS, f"task-{task_index + 1}-worker")

    judge_prompt = _render(
        "judge.md",
        task=task,
        criteria=criteria_text,
        answer=worker["text"],
        passages=block,
    )
    judge = caller(judge_prompt, JUDGE_MAX_TOKENS, f"task-{task_index + 1}-judge")

    usage_total = {
        "input_tokens": worker["usage"].get("input_tokens", 0)
        + judge["usage"].get("input_tokens", 0),
        "output_tokens": worker["usage"].get("output_tokens", 0)
        + judge["usage"].get("output_tokens", 0),
    }
    cost = estimate_cost_usd(worker["usage"]) + estimate_cost_usd(judge["usage"])

    return {
        "task_index": task_index,
        "task": task,
        "criteria": criteria,
        "datetime": datetime.now().astimezone().isoformat(timespec="seconds"),
        "model": worker["model"],
        "evidence_passages": [p["citation"] for p in passages],
        "prompts": {"worker": worker_prompt, "judge": judge_prompt},
        "outputs": {"worker": worker["text"], "judge": judge["text"]},
        "usage": {
            "worker": worker["usage"],
            "judge": judge["usage"],
            "total": usage_total,
        },
        "estimated_cost_usd": round(cost, 6),
        "gold_check": check_output(worker["text"], gold_task, valid_ids),
    }


def run_real_evaluation(caller=None, out_dir: Path = RESULTS_DIR) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    if caller is None:
        caller = make_default_caller(out_dir)
    gold = load_gold()
    valid_ids = valid_passage_ids()

    records = []
    for i, item in enumerate(TASKS):
        gold_task = gold_task_for(gold, item["task"])
        record = run_task_real(
            i, item["task"], item["criteria"], gold_task, caller, valid_ids
        )
        records.append(record)
        (out_dir / f"task-{i + 1}.json").write_text(
            json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    passed = sum(1 for r in records if r["gold_check"]["passed"])
    total_cost = round(sum(r["estimated_cost_usd"] for r in records), 6)
    summary = {
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "model": records[0]["model"] if records else MODEL,
        "route": "Anthropic API via the registered connector helper (opt-in)",
        "gold": "gold/required_items.json (provisional; see gold/GOLD.md)",
        "tasks_total": len(records),
        "outcomes_passed": passed,
        "achievement_rate": round(passed / len(records), 3) if records else 0.0,
        "total_estimated_cost_usd": total_cost,
        "cost_per_outcome_usd": (
            round(total_cost / passed, 6) if passed else None
        ),
        "cost_note": (
            "Estimated from API token usage at published claude-haiku-4-5 "
            "rates (input $1.00/MTok, output $5.00/MTok). Cost per outcome "
            "is the total cost of all attempts divided by the number of "
            "outputs that passed gold checking (C12)."
        ),
        "full_review": None,
        "tasks": [
            {
                "task_index": r["task_index"],
                "task": r["task"],
                "passed": r["gold_check"]["passed"],
                "items_met": r["gold_check"]["items_met"],
                "items_total": r["gold_check"]["items_total"],
                "unsupported_count": r["gold_check"]["unsupported_count"],
                "estimated_cost_usd": r["estimated_cost_usd"],
                "usage_total": r["usage"]["total"],
            }
            for r in records
        ],
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (out_dir / "summary.md").write_text(
        render_summary_md(summary), encoding="utf-8"
    )
    return summary


def render_summary_md(summary: dict) -> str:
    lines = [
        "# Real-model run: gold-check results",
        "",
        f"Generated {summary['generated']} by "
        "`python -m multi_agent_lab evaluate-real` (opt-in; the default "
        "path makes no network calls).",
        "",
        f"Model: {summary['model']}. Route: {summary['route']}.",
        f"Gold: {summary['gold']}.",
        "",
        "This is the C12 outcome measurement for this lab, kept separate "
        "from the structural comparison in ../comparison.md (M2). The "
        "outcome unit is an output that passes gold checking: every "
        "required item of the task met (rule-based citation check plus "
        "the confirmer's full review) and zero claims without evidence.",
        "",
        f"- Outcomes passed: {summary['outcomes_passed']} of "
        f"{summary['tasks_total']} (achievement rate "
        f"{summary['achievement_rate']})",
        f"- Total estimated cost: ${summary['total_estimated_cost_usd']}",
        f"- Cost per outcome: "
        + (
            f"${summary['cost_per_outcome_usd']}"
            if summary["cost_per_outcome_usd"] is not None
            else "not computable (no output passed)"
        ),
        "",
        summary["cost_note"],
        "",
        "| # | Passed (rule check) | Required items met | Claims without evidence | Est. cost (USD) |",
        "|---|---|---|---|---|",
    ]
    for row in summary["tasks"]:
        lines.append(
            f"| {row['task_index'] + 1} | "
            f"{'yes' if row['passed'] else 'no'} | "
            f"{row['items_met']}/{row['items_total']} | "
            f"{row['unsupported_count']} | {row['estimated_cost_usd']} |"
        )
    review = summary.get("full_review")
    lines += ["", "## Full review (confirmer)", ""]
    if review:
        lines.append(review)
    else:
        lines.append("Not yet recorded for this run.")
    lines.append("")
    return "\n".join(lines)
