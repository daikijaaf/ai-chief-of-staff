"""Real-model run pipeline: answer generation and the stage-2 check.

Requirement R3 (opt-in real-model path) and the stage-2 half of the
C12 outcome unit. The deterministic evaluation in evaluate.py is not
touched; everything here is opt-in via the CLI subcommands
``generate-answers``, ``check-stage2`` and ``stage2-report``.

Generation is a census, not a sample: every labeled question (41) is
answered under two representative modes (bm25 and
hybrid_rewrite_rerank), using that mode's top 5 chunks as context.
Neither mode refuses any labeled question on this corpus (verified
2026-12-06), so a full run produces 82 answers.

Stage 2 checks whether the generated answer text is supported by the
chunks it cited. Procedure:

- The check procedure (prompts, verdict parsing) is fixed on the
  tuning split first: the first 5 generated answers per mode, by
  question index (10 checks). These are not part of the published rate.
- The published rate is measured on the confirmation split only: all
  generated answers for confirmation questions (20 questions x 2 modes
  = 40 checks).
- Each checked answer gets two verdicts: a model verdict from a
  separate check call, and a reader verdict recorded by a human-style
  read-through in results/real_model/reader_verdicts.json. The
  headline stage-2 rate counts an answer as supported only when both
  verdicts say supported.

Every API call is saved as an execution record (datetime, model ID,
full input, full output, token usage) under results/real_model/.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .chunking import load_corpus
from .evaluate import _effective_best, _load_gold, chunk_ids
from .generate import (
    MODEL,
    build_check_prompt,
    build_generation_prompt,
    call_model,
    extract_citations,
    parse_verdict,
)
from .retrieval import NO_SOURCE_THRESHOLD, Index, search

GENERATION_MODES = ("bm25", "hybrid_rewrite_rerank")
GEN_MAX_TOKENS = 400
CHECK_MAX_TOKENS = 300
# claude-haiku-4-5 list prices, USD per million tokens, as of 2026-12-06.
PRICE_INPUT_PER_MTOK = 1.0
PRICE_OUTPUT_PER_MTOK = 5.0
# Hard stop inside the runner, below the 2 USD task budget.
BUDGET_CAP_USD = 1.80

TUNING_PILOT_PER_MODE = 5


def cost_of(usage: dict) -> float:
    return (
        usage.get("input_tokens", 0) * PRICE_INPUT_PER_MTOK
        + usage.get("output_tokens", 0) * PRICE_OUTPUT_PER_MTOK
    ) / 1_000_000


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _results_dir(root: Path) -> Path:
    return root / "results" / "real_model"


def _sources_for(index: Index, ids: dict[int, str], question: str, mode: str):
    hits = search(index, question, mode, top_k=5)
    sources = [(ids[id(chunk)], chunk) for chunk, _score in hits]
    refused = _effective_best(mode, hits) < NO_SOURCE_THRESHOLD
    return sources, refused


def run_generation(root: Path) -> dict:
    """Generate answers for all labeled questions under both modes.

    Existing successful records are reused, so a rerun only pays for
    missing answers. Returns a summary dict and writes one JSON record
    per call under results/real_model/runs/.
    """
    chunks = load_corpus(root / "docs")
    index = Index(chunks)
    ids = chunk_ids(chunks)
    questions = json.loads((root / "eval" / "questions.json").read_text(encoding="utf-8"))
    gold = _load_gold(root)
    runs_dir = _results_dir(root) / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    spent = 0.0
    summary: dict[str, dict] = {}
    for mode in GENERATION_MODES:
        made = reused = refused = 0
        for qi, item in enumerate(questions):
            if item["expected_doc"] is None:
                continue
            record_path = runs_dir / f"gen-{mode}-q{qi:02d}.json"
            if record_path.exists():
                record = json.loads(record_path.read_text(encoding="utf-8"))
                if record.get("http_status") == 200:
                    spent += cost_of(record.get("usage", {}))
                    reused += 1
                    continue
            sources, is_refused = _sources_for(index, ids, item["question"], mode)
            if is_refused:
                refused += 1
                continue
            prompt = build_generation_prompt(item["question"], sources)
            result = call_model(prompt, GEN_MAX_TOKENS)
            spent += cost_of(result["usage"])
            if spent > BUDGET_CAP_USD:
                raise RuntimeError(f"budget cap exceeded: ${spent:.4f}")
            record = {
                "kind": "generation",
                "datetime": _now(),
                "model_requested": MODEL,
                "model": result["model"],
                "http_status": result["http_status"],
                "usage": result["usage"],
                "mode": mode,
                "question_index": qi,
                "split": gold[qi]["split"] if gold else None,
                "question": item["question"],
                "context_chunk_ids": [cid for cid, _c in sources],
                "input": prompt,
                "output": result["text"],
                "cited_chunk_ids": extract_citations(result["text"]),
            }
            record_path.write_text(
                json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            made += 1
        summary[mode] = {"generated": made, "reused": reused, "refused": refused}
    summary["estimated_cost_usd"] = round(spent, 4)  # type: ignore[assignment]
    return summary


def load_generation_records(root: Path) -> list[dict]:
    runs_dir = _results_dir(root) / "runs"
    records = []
    for path in sorted(runs_dir.glob("gen-*.json")):
        records.append(json.loads(path.read_text(encoding="utf-8")))
    return records


def select_stage2_records(records: list[dict], split: str) -> list[dict]:
    """Apply the documented sampling rule for one split.

    Tuning: the first TUNING_PILOT_PER_MODE answers per mode by
    question index (procedure fixing only). Confirmation: all answers.
    """
    selected = []
    per_mode_count: dict[str, int] = {}
    for record in sorted(records, key=lambda r: (r["mode"], r["question_index"])):
        if record["split"] != split:
            continue
        if split == "tuning":
            count = per_mode_count.get(record["mode"], 0)
            if count >= TUNING_PILOT_PER_MODE:
                continue
            per_mode_count[record["mode"]] = count + 1
        selected.append(record)
    return selected


def run_stage2_checks(root: Path, split: str) -> dict:
    """Run the model support check for one split's selected answers."""
    chunks = load_corpus(root / "docs")
    ids = chunk_ids(chunks)
    by_id = {ids[id(c)]: c for c in chunks}
    records = load_generation_records(root)
    selected = select_stage2_records(records, split)
    checks_dir = _results_dir(root) / "checks"
    checks_dir.mkdir(parents=True, exist_ok=True)

    spent = 0.0
    made = reused = 0
    for record in selected:
        mode, qi = record["mode"], record["question_index"]
        check_path = checks_dir / f"check-{split}-{mode}-q{qi:02d}.json"
        if check_path.exists():
            existing = json.loads(check_path.read_text(encoding="utf-8"))
            if existing.get("http_status") in (200, None):
                spent += cost_of(existing.get("usage", {}))
                reused += 1
                continue
        cited = record["cited_chunk_ids"]
        valid_cited = [cid for cid in cited if cid in by_id]
        base = {
            "kind": "stage2_check",
            "split": split,
            "mode": mode,
            "question_index": qi,
            "question": record["question"],
            "answer_output": record["output"],
            "cited_chunk_ids": cited,
            "valid_cited_chunk_ids": valid_cited,
        }
        if not valid_cited:
            # No usable citation: the answer cannot be shown to be
            # supported, by rule, without spending a check call.
            check = {
                **base,
                "datetime": _now(),
                "model": None,
                "http_status": None,
                "usage": {},
                "input": None,
                "output": None,
                "verdict_model": "unsupported",
                "verdict_basis": "rule: no valid cited chunk",
            }
        else:
            cited_sources = [(cid, by_id[cid]) for cid in valid_cited]
            prompt = build_check_prompt(record["question"], record["output"], cited_sources)
            result = call_model(prompt, CHECK_MAX_TOKENS)
            spent += cost_of(result["usage"])
            if spent > BUDGET_CAP_USD:
                raise RuntimeError(f"budget cap exceeded: ${spent:.4f}")
            verdict = parse_verdict(result["text"])
            check = {
                **base,
                "datetime": _now(),
                "model_requested": MODEL,
                "model": result["model"],
                "http_status": result["http_status"],
                "usage": result["usage"],
                "input": prompt,
                "output": result["text"],
                "verdict_model": (
                    "supported" if verdict else "unsupported" if verdict is False else "unparsed"
                ),
                "verdict_basis": "model check call",
            }
        check_path.write_text(
            json.dumps(check, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        made += 1
    return {
        "split": split,
        "selected": len(selected),
        "checks_written": made,
        "checks_reused": reused,
        "estimated_cost_usd": round(spent, 4),
    }


def load_checks(root: Path, split: str) -> list[dict]:
    checks_dir = _results_dir(root) / "checks"
    checks = []
    for path in sorted(checks_dir.glob(f"check-{split}-*.json")):
        checks.append(json.loads(path.read_text(encoding="utf-8")))
    return checks


def assemble_stage2_report(root: Path) -> dict:
    """Combine generation records, model checks and reader verdicts.

    The published stage-2 numbers come from the confirmation split.
    Reader verdicts live in results/real_model/reader_verdicts.json,
    keyed "<mode>:<question_index>", written by the read-through pass.
    """
    records = load_generation_records(root)
    gen_by_mode: dict[str, int] = {}
    gen_cost = 0.0
    for record in records:
        gen_by_mode[record["mode"]] = gen_by_mode.get(record["mode"], 0) + 1
        gen_cost += cost_of(record.get("usage", {}))

    reader_path = _results_dir(root) / "reader_verdicts.json"
    reader = (
        json.loads(reader_path.read_text(encoding="utf-8")) if reader_path.exists() else {}
    )

    def tally(split: str) -> dict:
        checks = load_checks(root, split)
        per_mode: dict[str, dict[str, int]] = {}
        totals = {"checked": 0, "model_supported": 0, "reader_supported": 0,
                  "both_supported": 0, "agree": 0, "reader_missing": 0}
        check_cost = 0.0
        for check in checks:
            mode = check["mode"]
            bucket = per_mode.setdefault(
                mode, {"checked": 0, "model_supported": 0, "reader_supported": 0,
                       "both_supported": 0, "agree": 0, "reader_missing": 0}
            )
            check_cost += cost_of(check.get("usage", {}))
            model_ok = check["verdict_model"] == "supported"
            entry = reader.get(f"{mode}:{check['question_index']}")
            reader_ok = None if entry is None else entry["verdict"] == "supported"
            for target in (bucket, totals):
                target["checked"] += 1
                target["model_supported"] += int(model_ok)
                if reader_ok is None:
                    target["reader_missing"] += 1
                else:
                    target["reader_supported"] += int(reader_ok)
                    target["both_supported"] += int(model_ok and reader_ok)
                    target["agree"] += int(model_ok == reader_ok)
        def rates(bucket: dict[str, int]) -> dict:
            n = bucket["checked"]
            judged = n - bucket["reader_missing"]
            return {
                **bucket,
                "model_supported_rate": round(bucket["model_supported"] / n, 3) if n else 0.0,
                "reader_supported_rate": (
                    round(bucket["reader_supported"] / judged, 3) if judged else None
                ),
                "both_supported_rate": (
                    round(bucket["both_supported"] / judged, 3) if judged else None
                ),
                "agreement_rate": round(bucket["agree"] / judged, 3) if judged else None,
            }
        return {
            "per_mode": {mode: rates(b) for mode, b in per_mode.items()},
            "overall": rates(totals),
            "estimated_cost_usd": round(check_cost, 4),
        }

    confirmation = tally("confirmation")
    tuning = tally("tuning")
    report = {
        "generated_answers": {
            "per_mode": gen_by_mode,
            "total": len(records),
            "estimated_cost_usd": round(gen_cost, 4),
        },
        "stage2_confirmation": confirmation,
        "stage2_tuning_pilot": tuning,
        "estimated_total_cost_usd": round(
            gen_cost + confirmation["estimated_cost_usd"] + tuning["estimated_cost_usd"], 4
        ),
    }
    out_dir = _results_dir(root)
    (out_dir / "stage2_results.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "stage2_results.md").write_text(
        format_stage2_markdown(report), encoding="utf-8"
    )
    return report


def format_stage2_markdown(report: dict) -> str:
    gen = report["generated_answers"]
    conf = report["stage2_confirmation"]["overall"]
    lines = [
        "# Real-model results (opt-in path, requirement R3)",
        "",
        f"Model: {MODEL} via the Anthropic API (C1 route (a)). Generated on 2026-12-06.",
        "The deterministic results in results/eval_results.md are separate and unchanged.",
        "",
        "## Answer generation (census, not a sample)",
        "",
        f"All 41 labeled questions were answered under two modes, using each",
        f"mode's top 5 retrieved chunks as context: "
        + ", ".join(f"{m}: {n}" for m, n in gen["per_mode"].items())
        + f". Total answers: {gen['total']}.",
        f"Estimated generation cost: ${gen['estimated_cost_usd']:.4f}.",
        "Full execution records (datetime, model ID, input, output, token",
        "usage) are in results/real_model/runs/.",
        "",
        "## Stage 2: is the answer text supported by its citations?",
        "",
        "Stage 1 (in results/eval_results.md) checks that the cited chunk is",
        "in the gold set. Stage 2 checks the generated text itself: every",
        "factual claim in the answer must be supported by the chunks the",
        "answer cited. This is a different number from stage 1 and is",
        "reported separately, as C12 requires.",
        "",
        "Sampling rule: the check procedure (prompts and verdict parsing)",
        "was fixed on the tuning split first (first 5 generated answers per",
        "mode, 10 checks; not part of the published rate). The published",
        "rate is measured on the confirmation split only: all generated",
        "answers for the 20 confirmation questions, under both modes.",
        "",
        "Each checked answer carries two verdicts: a model verdict from a",
        "separate check call (records in results/real_model/checks/) and a",
        "reader verdict from a read-through of the answer against its",
        "cited chunks (results/real_model/reader_verdicts.json). The",
        "headline rate counts an answer as supported only when both",
        "verdicts say supported.",
        "",
        "| Mode | Checked | Supported (both verdicts) | Model only | Reader only | Agreement |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for mode, bucket in report["stage2_confirmation"]["per_mode"].items():
        lines.append(
            f"| {mode} | {bucket['checked']} | {bucket['both_supported_rate']} "
            f"({bucket['both_supported']}) | {bucket['model_supported_rate']} | "
            f"{bucket['reader_supported_rate']} | {bucket['agreement_rate']} |"
        )
    lines.append(
        f"| all | {conf['checked']} | {conf['both_supported_rate']} "
        f"({conf['both_supported']}) | {conf['model_supported_rate']} | "
        f"{conf['reader_supported_rate']} | {conf['agreement_rate']} |"
    )
    lines += [
        "",
        f"Estimated check cost (confirmation): "
        f"${report['stage2_confirmation']['estimated_cost_usd']:.4f}; "
        f"tuning pilot: ${report['stage2_tuning_pilot']['estimated_cost_usd']:.4f}.",
        f"Estimated total real-model cost: ${report['estimated_total_cost_usd']:.4f} "
        f"(list prices: input ${PRICE_INPUT_PER_MTOK}/MTok, "
        f"output ${PRICE_OUTPUT_PER_MTOK}/MTok).",
        "",
        "Limits: the reader verdicts were recorded by an AI agent's",
        "read-through, not by the project owner, and the model checker is",
        "the same model family as the generator. The confirmation sample",
        "is 40 answers, so differences below roughly 0.08 are within noise.",
        "",
    ]
    return "\n".join(lines)
