"""Collector agent: fetches posts, applies the rate-limit and input-validation guardrails.

On collector failure it does not crash the run; it records a source-failure signal and
marks the pipeline DEGRADED so the orchestrator/communicator can route to human review.
"""
from __future__ import annotations

from ..collectors.base import Collector
from ..exceptions import CollectorError, RateLimitExceeded
from ..guardrails import validate_posts
from ..guardrails.rate_limit import RateLimiter
from ..logging_config import get_logger
from ..models import PipelineStatus
from ..graph.state import PipelineState


class CollectorAgent:
    name = "collector"

    def __init__(self, collector: Collector, rate_limiter: RateLimiter, limit: int = 200) -> None:
        self._collector = collector
        self._rl = rate_limiter
        self._limit = limit
        self._log = get_logger("agent.collector")

    def run(self, state: PipelineState) -> PipelineState:
        if state.mode == "chat":
            return state  # chat loop retrieves from the existing store; no collection
        try:
            self._rl.acquire(block=True)
            state.raw_posts = self._collector.collect(limit=self._limit)
        except (CollectorError, RateLimitExceeded) as exc:
            self._log.error("collection failed: %s", exc)
            state.source_failure = True
            state.status = PipelineStatus.DEGRADED
            state.errors.append(f"collector: {exc}")
            state.raw_posts = []
        state.valid_posts, _ = validate_posts(state.raw_posts)  # guardrail 1
        self._log.info("collected=%d valid=%d", len(state.raw_posts), len(state.valid_posts))
        return state
