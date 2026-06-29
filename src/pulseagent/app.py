"""Application entrypoints: the two loops.

``run_ingestion`` executes Loop 1 (collect -> synthesize -> evaluate -> deliver) and
``run_chat`` executes Loop 2 (retrieve -> synthesize -> answer). Both select the
orchestration engine (``python`` or ``langgraph``) from configuration and assemble the
eight-metric evaluation report once the run completes.
"""
from __future__ import annotations

from typing import Optional, Sequence

from .config import Settings, load_settings
from .factory import Container, build_container
from .logging_config import configure_logging, get_logger
from .graph.state import PipelineState

log = get_logger("app")


def _attach_metrics(container: Container, state: PipelineState,
                    seeded_emerging: Sequence[str] = ()) -> None:
    # Measure retrieval relevance by querying the store with the synthesized themes' own
    # vocabulary: "can we retrieve the evidence that supports what we reported?" This is a
    # more meaningful signal than a generic probe.
    relevance_hits = state.retrieved
    if state.themes:
        query = " ".join(kw for t in state.themes[:5] for kw in t.keywords[:3])
        if query.strip():
            relevance_hits = container.retriever_service.retrieve(query, top_k=8)
    state.metrics = container.evaluator_service.evaluate(
        themes=state.themes, evidence=state.evidence, retrieved=relevance_hits,
        latency_seconds=state.latency_seconds, seeded_emerging_keywords=seeded_emerging,
        digest_faithfulness=state.faithfulness)


def _run(container: Container, state: PipelineState) -> PipelineState:
    engine = container.settings.providers.engine
    if engine == "langgraph":
        if state.mode == "chat":
            from .graph.chat_graph import build_chat_graph
            graph = build_chat_graph(container)
        else:
            from .graph.ingestion_graph import build_ingestion_graph
            graph = build_ingestion_graph(container)
        return graph.invoke(state)
    # default: dependency-free python engine
    return (container.runner.run_chat(state) if state.mode == "chat"
            else container.runner.run_ingestion(state))


def run_ingestion(settings: Optional[Settings] = None,
                  seeded_emerging: Sequence[str] = ()) -> PipelineState:
    settings = settings or load_settings()
    configure_logging(settings.log_level, settings.log_json)
    container = build_container(settings)
    state = _run(container, PipelineState(mode="ingestion"))
    _attach_metrics(container, state, seeded_emerging)
    return state


def run_chat(query: str, settings: Optional[Settings] = None) -> PipelineState:
    settings = settings or load_settings()
    configure_logging(settings.log_level, settings.log_json)
    container = build_container(settings)
    state = _run(container, PipelineState(mode="chat", query=query, pm_requested=True))
    _attach_metrics(container, state)
    return state
