"""Shared pipeline state passed between agents.

A single mutable dataclass keeps the agent contract simple: each agent receives the
state, does its job, mutates the relevant fields, and returns it. This maps cleanly onto
a LangGraph ``StateGraph`` (see ``ingestion_graph.py``) while remaining runnable by the
dependency-free :class:`~pulseagent.graph.runner.PythonPipelineRunner`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ..models import (Chunk, Digest, EvaluationReport, InterventionFlag, PipelineStatus,
                      Post, RetrievedChunk, Theme)


@dataclass(slots=True)
class PipelineState:
    mode: str = "ingestion"                 # ingestion | chat
    query: Optional[str] = None             # chat-loop question

    raw_posts: list[Post] = field(default_factory=list)
    valid_posts: list[Post] = field(default_factory=list)
    chunks: list[Chunk] = field(default_factory=list)
    evidence: list[Chunk] = field(default_factory=list)
    retrieved: list[RetrievedChunk] = field(default_factory=list)

    themes: list[Theme] = field(default_factory=list)
    prior_themes: list[Theme] = field(default_factory=list)
    dropped_ungrounded: int = 0

    digest: Optional[Digest] = None
    body: str = ""
    metrics: Optional[EvaluationReport] = None

    # Signals consumed by the intervention monitor.
    tot_confidence: float = 0.0
    nodes_explored: int = 0
    resolving: bool = False
    resolution_notes: list[str] = field(default_factory=list)
    sensitive_detected: bool = False
    source_failure: bool = False
    rolling_avg_volume: Optional[float] = None
    pm_requested: bool = False

    flags: list[InterventionFlag] = field(default_factory=list)
    status: PipelineStatus = PipelineStatus.OK
    errors: list[str] = field(default_factory=list)
    latency_seconds: float = 0.0
    faithfulness: float = 1.0
    started_monotonic: float = 0.0

    @property
    def needs_human(self) -> bool:
        return self.status is PipelineStatus.NEEDS_HUMAN
