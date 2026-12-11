"""Command line interface.

Usage:
    python -m rag_eval_lab ask "your question"
    python -m rag_eval_lab evaluate
    python -m rag_eval_lab evaluate-chunks
    python -m rag_eval_lab docs
    python -m rag_eval_lab generate-answers   (opt-in, real model, costs money)
    python -m rag_eval_lab check-stage2 tuning|confirmation  (opt-in)
    python -m rag_eval_lab stage2-report
"""

from __future__ import annotations

import sys
from pathlib import Path

from .chunking import load_corpus
from .evaluate import main as run_eval
from .retrieval import NO_SOURCE_THRESHOLD, Index, search

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODE = "hybrid_rewrite_rerank"
NO_SOURCE_MESSAGE = "No reliable source found in the corpus for this question."


def ask(question: str) -> int:
    index = Index(load_corpus(ROOT / "docs"))
    hits = search(index, question, DEFAULT_MODE, top_k=5)
    if not hits or hits[0][1] < NO_SOURCE_THRESHOLD:
        print(NO_SOURCE_MESSAGE)
        return 0
    for rank, (chunk, score) in enumerate(hits, start=1):
        print(f"{rank}. {chunk.doc_id} | {chunk.heading} | score {score:.3f}")
    return 0


def docs() -> int:
    """Regenerate docs/generated/ only, without running the evaluation."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import generate_docs

    for path in generate_docs.generate(ROOT):
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


def generate_answers() -> int:
    """Opt-in real-model answer generation (R3). Costs API money."""
    from .real_model import run_generation

    summary = run_generation(ROOT)
    for mode, counts in summary.items():
        if isinstance(counts, dict):
            print(f"{mode}: {counts}")
    print(f"estimated_cost_usd: {summary['estimated_cost_usd']}")
    return 0


def check_stage2(split: str) -> int:
    """Opt-in stage-2 support check for one gold split."""
    from .real_model import run_stage2_checks

    print(run_stage2_checks(ROOT, split))
    return 0


def stage2_report() -> int:
    """Assemble results/real_model/stage2_results.{json,md}."""
    from .real_model import assemble_stage2_report, format_stage2_markdown

    print(format_stage2_markdown(assemble_stage2_report(ROOT)))
    return 0


def evaluate_chunks() -> int:
    """Compare chunking strategies (paragraph-level gold, bm25/hybrid)."""
    from .chunk_eval import main as run_chunk_eval

    run_chunk_eval(ROOT)
    return 0


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[1] == "evaluate":
        run_eval(ROOT)
        return 0
    if len(argv) >= 2 and argv[1] == "evaluate-chunks":
        return evaluate_chunks()
    if len(argv) >= 2 and argv[1] == "docs":
        return docs()
    if len(argv) >= 2 and argv[1] == "generate-answers":
        return generate_answers()
    if len(argv) >= 3 and argv[1] == "check-stage2" and argv[2] in ("tuning", "confirmation"):
        return check_stage2(argv[2])
    if len(argv) >= 2 and argv[1] == "stage2-report":
        return stage2_report()
    if len(argv) >= 3 and argv[1] == "ask":
        return ask(" ".join(argv[2:]))
    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
