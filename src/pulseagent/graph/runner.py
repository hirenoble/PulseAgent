"""Dependency-free orchestration engine.

Mirrors the LangGraph topology (see ``ingestion_graph.py``) without requiring LangGraph,
so the demo profile runs on the standard library alone. The same agent instances are
reused by both runtimes, guaranteeing identical business behavior.
"""
from __future__ import annotations

from ..logging_config import get_logger
from .state import PipelineState

log = get_logger("graph.python_runner")


class PythonPipelineRunner:
    def __init__(self, *, orchestrator, collector, retriever, proposer,
                 evaluator, communicator) -> None:
        self._orchestrator = orchestrator
        self._collector = collector
        self._retriever = retriever
        self._proposer = proposer
        self._evaluator = evaluator
        self._communicator = communicator

    def run_ingestion(self, state: PipelineState) -> PipelineState:
        state.mode = "ingestion"
        state = self._orchestrator.run(state)
        state = self._collector.run(state)
        state = self._retriever.run(state)
        state = self._proposer.run(state)
        state = self._evaluator.run(state)
        state = self._communicator.run(state)        # human-review banner if flagged
        state = self._orchestrator.finalize(state)
        log.info("ingestion complete: status=%s themes=%d latency=%.2fs",
                 state.status.value, len(state.themes), state.latency_seconds)
        return state

    def run_chat(self, state: PipelineState) -> PipelineState:
        state.mode = "chat"
        state = self._orchestrator.run(state)
        state = self._retriever.run(state)
        state = self._proposer.run(state)
        state = self._communicator.run(state)
        state = self._orchestrator.finalize(state)
        log.info("chat complete: status=%s themes=%d", state.status.value, len(state.themes))
        return state
