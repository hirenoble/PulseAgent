"""LangGraph realization of Loop 1 (scheduled ingestion).

Imported lazily so the package works without LangGraph installed. The graph wires the
same agent callables used by the Python runner, with a conditional edge that routes a
flagged run through a dedicated ``human_review`` node before finishing.
"""
from __future__ import annotations

from .state import PipelineState


def build_ingestion_graph(container):
    try:
        from langgraph.graph import END, START, StateGraph  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise ImportError("`pip install langgraph` to use the LangGraph engine.") from exc

    g = StateGraph(PipelineState)
    g.add_node("orchestrator", container.orchestrator.run)
    g.add_node("collector", container.collector.run)
    g.add_node("retriever", container.retriever.run)
    g.add_node("proposer", container.proposer.run)
    g.add_node("evaluator", container.evaluator.run)
    g.add_node("communicator", container.communicator.run)
    g.add_node("human_review", lambda s: s)        # checkpoint terminus for flagged runs
    g.add_node("finalize", container.orchestrator.finalize)

    g.add_edge(START, "orchestrator")
    g.add_edge("orchestrator", "collector")
    g.add_edge("collector", "retriever")
    g.add_edge("retriever", "proposer")
    g.add_edge("proposer", "evaluator")
    g.add_edge("evaluator", "communicator")

    def route(state: PipelineState) -> str:
        return "human_review" if state.needs_human else "finalize"

    g.add_conditional_edges("communicator", route,
                            {"human_review": "human_review", "finalize": "finalize"})
    g.add_edge("human_review", "finalize")
    g.add_edge("finalize", END)
    return g.compile()
