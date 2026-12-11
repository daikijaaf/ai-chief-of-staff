"""Graph assembly: Planner -> three parallel Workers -> Judge.

    START -> planner -> research --+
                        analysis --+--> judge --(one retry)--> worker --+
                        critique --+        |                             |
                                              +------------<--------------+
                                              |
                                              +--> finalize -> END

State is checkpointed with the SQLite checkpointer when a path is given,
so a run can be inspected or resumed by thread id.
"""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from .judge import judge_node, route_after_judge
from .workers import DEGRADED_MISSING, WORKER_NAMES, make_worker_node, planner_node


def _merge_dicts(left: dict | None, right: dict | None) -> dict:
    merged = dict(left or {})
    merged.update(right or {})
    return merged


class LabState(TypedDict, total=False):
    task: str
    criteria: list[str]
    fail_worker: str
    fail_mode: str  # "" | "once" | "always"
    research_output: str
    analysis_output: str
    critique_output: str
    # Reducer fields: parallel workers write deltas, never absolute values.
    attempts_delta: Annotated[dict, _merge_dicts]
    calls_delta: Annotated[int, operator.add]
    degraded: Annotated[list, operator.add]
    retried: Annotated[list, operator.add]
    log: Annotated[list, operator.add]
    judge_scores: dict
    judge_total: int
    retry_target: str
    retry_reason: str
    final_output: str


def finalize_node(state: dict) -> dict:
    degraded = state.get("degraded", [])
    lines = [
        f"Task: {state['task']}",
        "",
        "## Research",
        state.get("research_output", ""),
        "",
        "## Analysis",
        state.get("analysis_output", ""),
        "",
        "## Critique",
        state.get("critique_output", ""),
        "",
        "## Judge verdict",
        f"Rubric total: {state.get('judge_total', 0)}/9.",
    ]
    for name in degraded:
        lines.append(
            f"DEGRADED: worker '{name}' ran in degraded mode. "
            f"Missing: {DEGRADED_MISSING[name]}."
        )
    lines.append(
        f"Worker attempts: {state.get('attempts_delta', {})}. "
        f"Model-call equivalents used: {state.get('calls_delta', 0)}."
    )
    return {"final_output": "\n".join(lines)}


def build_graph(checkpointer=None):
    graph = StateGraph(LabState)
    graph.add_node("planner", planner_node)
    for name in WORKER_NAMES:
        graph.add_node(name, make_worker_node(name))
    graph.add_node("judge", judge_node)
    graph.add_node("finalize", finalize_node)

    graph.add_edge(START, "planner")
    for name in WORKER_NAMES:  # parallel fan-out
        graph.add_edge("planner", name)
        graph.add_edge(name, "judge")
    graph.add_conditional_edges(
        "judge",
        route_after_judge,
        {name: name for name in WORKER_NAMES} | {"finalize": "finalize"},
    )
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=checkpointer)


def run_task(
    task: str,
    criteria: list[str] | None = None,
    fail_worker: str = "",
    fail_mode: str = "",
    checkpoint_path: str | None = None,
    thread_id: str = "default",
) -> dict:
    """Run one task end to end and return the final state."""
    initial = {
        "task": task,
        "criteria": criteria or [],
        "fail_worker": fail_worker,
        "fail_mode": fail_mode,
    }
    config = {"configurable": {"thread_id": thread_id}}
    if checkpoint_path:
        from langgraph.checkpoint.sqlite import SqliteSaver

        with SqliteSaver.from_conn_string(checkpoint_path) as saver:
            app = build_graph(checkpointer=saver)
            return app.invoke(initial, config=config)
    app = build_graph()
    return app.invoke(initial, config=config)
