"""Retriever agent: chunk -> PII scrub -> embed/index -> semantic retrieval.

Ingestion mode indexes the window and uses the window's chunks as synthesis evidence,
plus a broad semantic query to measure retrieval relevance. Chat mode retrieves the
evidence relevant to the PM's question.
"""
from __future__ import annotations

from ..config import Settings
from ..guardrails import scrub_text
from ..logging_config import get_logger
from ..retrieval.chunking import chunk_posts
from ..retrieval.retriever import Retriever
from ..graph.state import PipelineState


class RetrieverAgent:
    name = "retriever"

    def __init__(self, retriever: Retriever, settings: Settings) -> None:
        self._retriever = retriever
        self._settings = settings
        self._log = get_logger("agent.retriever")

    def run(self, state: PipelineState) -> PipelineState:
        if state.mode == "chat":
            query = state.query or self._settings.product_name
            state.retrieved = self._retriever.retrieve(query)
            state.evidence = [r.chunk for r in state.retrieved]
            return state

        chunks = chunk_posts(state.valid_posts,
                             max_chars=self._settings.retrieval.chunk_max_chars,
                             overlap=self._settings.retrieval.chunk_overlap_chars)
        if self._settings.guardrails.enable_pii_scrub:  # guardrail 2
            for c in chunks:
                c.text = scrub_text(c.text)
        state.chunks = chunks
        self._retriever.index(chunks)
        state.evidence = chunks
        probe = f"{self._settings.product_name} problems bugs complaints feedback"
        state.retrieved = self._retriever.retrieve(probe)
        self._log.info("indexed=%d evidence=%d retrieved=%d",
                       len(chunks), len(state.evidence), len(state.retrieved))
        return state
