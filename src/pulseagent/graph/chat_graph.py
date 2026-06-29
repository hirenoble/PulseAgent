"""LangGraph realization of Loop 2 (on-demand PM chat). Imported lazily."""
from __future__ import annotations

from .state import PipelineState


def build_chat_graph(container):
    try:
        from langgraph.graph import END, START, StateGraph  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise ImportError("`pip install langgraph` to use the LangGraph engine.") from exc

    g = StateGraph(PipelineState)
    g.add_node("orchestrator", container.orchestrator.run)
    g.add_node("retriever", container.retriever.run)
    g.add_node("proposer", container.proposer.run)
    g.add_node("communicator", container.communicator.run)
    g.add_node("finalize", container.orchestrator.finalize)

    g.add_edge(START, "orchestrator")
    g.add_edge("orchestrator", "retriever")
    g.add_edge("retriever", "proposer")
    g.add_edge("proposer", "communicator")
    g.add_edge("communicator", "finalize")
    g.add_edge("finalize", END)
    return g.compile()
