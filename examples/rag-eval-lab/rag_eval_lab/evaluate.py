"""Evaluation: Recall@5, MRR, unanswerable handling, and stage-1 outcomes.

A labeled question counts as handled when the expected document appears
in the top 5 chunks. An unanswerable question counts as handled when the
best score falls below the no-source threshold, meaning the system
reports that no reliable source was found instead of citing a document.

Stage-1 outcome metrics (requirements C11/C12, R1) use the chunk-level
gold labels in data/gold_chunks.json. For a labeled question the system
passes when it does not refuse and the chunk it cites (the top chunk
after reranking) is one of the gold chunks. For an unanswerable
question it passes when it refuses. Rates are reported for all
questions and separately for the tuning and confirmation gold splits.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .chunking import Chunk, load_corpus
from .retrieval import MODES, NO_SOURCE_THRESHOLD, Index, search


def chunk_ids(chunks: list[Chunk]) -> dict[int, str]:
    """Map each chunk object to its gold-file ID: {doc_id}#{position in doc}."""
    counters: dict[str, int] = {}
    ids: dict[int, str] = {}
    for chunk in chunks:
        n = counters.get(chunk.doc_id, 0)
        counters[chunk.doc_id] = n + 1
        ids[id(chunk)] = f"{chunk.doc_id}#{n}"
    return ids


def _effective_best(mode: str, hits: list[tuple[Chunk, float]]) -> float:
    """Best score on the 0..1 scale the no-source threshold is defined on."""
    best = hits[0][1] if hits else 0.0
    if mode == "bm25":
        # Raw BM25 scores are unbounded, so the same saturating map used
        # by the hybrid modes puts them on the 0..1 scale.
        best = best / (best + 8.0) if best > 0 else 0.0
    return best


def _load_gold(root: Path) -> dict[int, dict] | None:
    path = root / "data" / "gold_chunks.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {item["question_index"]: item for item in data["items"]}


def _stage1_metrics(
    index: Index,
    ids: dict[int, str],
    questions: list[dict],
    gold: dict[int, dict],
    mode: str,
) -> dict[str, float]:
    """Stage-1 outcome rates for one mode, overall and per gold split."""
    # tallies[split][kind] = [passes, total]; split is all/tuning/confirmation
    tallies: dict[str, dict[str, list[int]]] = {
        split: {"citation": [0, 0], "refusal": [0, 0]}
        for split in ("all", "tuning", "confirmation")
    }
    for qi, item in enumerate(questions):
        entry = gold[qi]
        split = entry["split"]
        hits = search(index, item["question"], mode, top_k=5)
        refused = _effective_best(mode, hits) < NO_SOURCE_THRESHOLD
        if item["expected_doc"] is not None:
            cited = ids[id(hits[0][0])] if hits and not refused else None
            passed = cited is not None and cited in entry["gold_chunks"]
            kind = "citation"
        else:
            passed = refused
            kind = "refusal"
        for bucket in ("all", split):
            tallies[bucket][kind][1] += 1
            if passed:
                tallies[bucket][kind][0] += 1

    def rate(pair: list[int]) -> float:
        return pair[0] / pair[1] if pair[1] else 0.0

    metrics: dict[str, float] = {}
    for split in ("all", "tuning", "confirmation"):
        cit = tallies[split]["citation"]
        ref = tallies[split]["refusal"]
        prefix = "stage1" if split == "all" else f"stage1_{split}"
        metrics[f"{prefix}_citation_in_gold_rate"] = rate(cit)
        metrics[f"{prefix}_correct_refusal_rate"] = rate(ref)
        metrics[f"{prefix}_outcome_rate"] = (cit[0] + ref[0]) / (cit[1] + ref[1])
    return metrics


def run_evaluation(root: Path) -> dict[str, dict[str, float]]:
    chunks = load_corpus(root / "docs")
    index = Index(chunks)
    ids = chunk_ids(chunks)
    questions = json.loads((root / "eval" / "questions.json").read_text(encoding="utf-8"))
    gold = _load_gold(root)

    labeled = [q for q in questions if q["expected_doc"] is not None]
    unanswerable = [q for q in questions if q["expected_doc"] is None]

    results: dict[str, dict[str, float]] = {}
    for mode in MODES:
        recall_sum = 0.0
        reciprocal_rank_sum = 0.0
        for item in labeled:
            hits = search(index, item["question"], mode, top_k=5)
            for rank, (chunk, _score) in enumerate(hits, start=1):
                if chunk.doc_id == item["expected_doc"]:
                    recall_sum += 1.0
                    reciprocal_rank_sum += 1.0 / rank
                    break
        handled = 0
        for item in unanswerable:
            hits = search(index, item["question"], mode, top_k=5)
            if _effective_best(mode, hits) < NO_SOURCE_THRESHOLD:
                handled += 1
        entry = {
            "recall_at_5": recall_sum / len(labeled),
            "mrr": reciprocal_rank_sum / len(labeled),
            "unanswerable_handled_rate": handled / len(unanswerable) if unanswerable else 0.0,
            "labeled_questions": len(labeled),
            "unanswerable_questions": len(unanswerable),
        }
        if gold is not None:
            entry.update(_stage1_metrics(index, ids, questions, gold, mode))
        results[mode] = entry
    return results


def format_table(results: dict[str, dict[str, float]]) -> str:
    lines = [
        "| Mode | Recall@5 | MRR | Unanswerable handled |",
        "| --- | --- | --- | --- |",
    ]
    for mode in MODES:
        r = results[mode]
        lines.append(
            f"| {mode} | {r['recall_at_5']:.3f} | {r['mrr']:.3f} | "
            f"{r['unanswerable_handled_rate']:.3f} |"
        )
    if "stage1_outcome_rate" in results[MODES[0]]:
        lines += [
            "",
            "Stage-1 outcomes (chunk-level gold, data/gold_chunks.json):",
            "",
            "| Mode | Citation in gold (41) | Correct refusal (11) | Outcome (52) | "
            "Outcome tuning (26) | Outcome confirmation (26) |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for mode in MODES:
            r = results[mode]
            lines.append(
                f"| {mode} | {r['stage1_citation_in_gold_rate']:.3f} | "
                f"{r['stage1_correct_refusal_rate']:.3f} | "
                f"{r['stage1_outcome_rate']:.3f} | "
                f"{r['stage1_tuning_outcome_rate']:.3f} | "
                f"{r['stage1_confirmation_outcome_rate']:.3f} |"
            )
    return "\n".join(lines)


def _first_gold_rank(
    index: Index, ids: dict[int, str], question: str, mode: str,
    gold_chunks: list[str],
) -> int | None:
    """Rank of the first retrieved chunk that is in the gold set."""
    gold_set = set(gold_chunks)
    hits = search(index, question, mode, top_k=5)
    for rank, (chunk, _score) in enumerate(hits, start=1):
        if ids[id(chunk)] in gold_set:
            return rank
    return None


def lsa_comparison_markdown(root: Path) -> str:
    """Per-question LSA vs BM25 comparison on the labeled questions.

    For each labeled question the first gold-chunk rank of the lsa
    mode is compared with bm25 (the strongest keyword baseline here):
    a win is a strictly better rank, a loss a strictly worse one, and
    a question neither mode finds in the top 5 counts for both.
    """
    chunks = load_corpus(root / "docs")
    index = Index(chunks)
    ids = chunk_ids(chunks)
    questions = json.loads(
        (root / "eval" / "questions.json").read_text(encoding="utf-8")
    )
    gold = _load_gold(root)
    if gold is None:
        return ""
    wins: list[int] = []
    losses: list[int] = []
    ties = 0
    both_missed = 0
    for qi, item in enumerate(questions):
        if item["expected_doc"] is None:
            continue
        gold_chunks = gold[qi]["gold_chunks"]
        lsa_rank = _first_gold_rank(index, ids, item["question"], "lsa", gold_chunks)
        bm25_rank = _first_gold_rank(index, ids, item["question"], "bm25", gold_chunks)
        if lsa_rank is None and bm25_rank is None:
            both_missed += 1
        elif bm25_rank is None or (lsa_rank is not None and lsa_rank < bm25_rank):
            wins.append(qi)
        elif lsa_rank is None or bm25_rank < lsa_rank:
            losses.append(qi)
        else:
            ties += 1
    lines = [
        "",
        "LSA vs BM25, per labeled question (first gold-chunk rank, top 5):",
        "",
        f"- LSA ranked the gold chunk higher on {len(wins)} questions: {wins}",
        f"- BM25 ranked the gold chunk higher on {len(losses)} questions: {losses}",
        f"- Same rank on {ties} questions; both missed the gold chunk "
        f"in the top 5 on {both_missed} questions.",
    ]
    return "\n".join(lines) + "\n"


def main(root: Path) -> dict[str, dict[str, float]]:
    results = run_evaluation(root)
    table = format_table(results)
    print(table)
    results_dir = root / "results"
    results_dir.mkdir(exist_ok=True)
    (results_dir / "eval_results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    (results_dir / "eval_results.md").write_text(
        "# Evaluation results\n\n" + table + "\n" + lsa_comparison_markdown(root),
        encoding="utf-8",
    )
    _regenerate_docs(root)
    return results


def _regenerate_docs(root: Path) -> None:
    """Regenerate docs/generated/ from the current code, data and results.

    Lazily imported and fully guarded: a documentation failure must never
    break an evaluation run (NFR-3), so any error is reported as a warning
    on stderr and swallowed here.
    """
    try:
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        import generate_docs

        generate_docs.generate(root)
    except Exception as exc:  # noqa: BLE001 - docs must not break evaluation
        print(f"warning: documentation generation failed: {exc}", file=sys.stderr)
