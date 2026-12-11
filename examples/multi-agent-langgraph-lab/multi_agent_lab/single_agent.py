"""Baseline: one function does the whole task in a single pass.

This is the honest comparison point for the multi-agent pipeline. It uses
the same retriever and the same corpus. It counts as exactly 1 model-call
equivalent, which is the cost advantage the pipeline has to justify.
"""

from __future__ import annotations

from .corpus import retrieve, tokenize


def run_single_agent(task: str, criteria: list[str]) -> dict:
    passages = retrieve(task + " " + " ".join(criteria), top_k=3)

    research_lines = [f"Retrieved {len(passages)} passage(s) for the task."]
    for p in passages:
        research_lines.append(f"- {p['citation']} {p['text']}")

    combined = " ".join(p["text"].lower() for p in passages)
    analysis_lines = ["Analysis against the task criteria:"]
    for criterion in criteria:
        terms = [t for t in tokenize(criterion) if len(t) > 2]
        addressed = any(t in combined for t in terms)
        mark = "addressed" if addressed else "not addressed"
        analysis_lines.append(f"- Criterion '{criterion}': {mark}.")

    # A single pass typically gives the premise check short treatment:
    # one generic note instead of an attack per premise.
    critique = (
        "Premise check (attacks only, no supporting evidence collected):\n"
        "- Premise challenge 1: the task statement was accepted largely as "
        "written; its premises were not individually tested."
    )

    return {
        "research_output": "\n".join(research_lines),
        "analysis_output": "\n".join(analysis_lines),
        "critique_output": critique,
        "call_count": 1,
        "completed": True,
    }
