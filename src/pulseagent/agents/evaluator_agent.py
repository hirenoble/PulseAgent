"""Evaluator agent: grounding guardrail, conflict reconciliation, theme persistence.

The numeric eight-metric report is assembled at the end of the run (see app.py) once
faithfulness and end-to-end latency are known; this agent owns the *quality gates*:
dropping ungrounded themes and reconciling short- vs long-term signals.
"""
from __future__ import annotations

from ..conflict import ConflictResolver
from ..config import Settings
from ..guardrails import enforce_grounding
from ..logging_config import get_logger
from ..models import PipelineStatus
from ..theme_store import ThemeStore
from ..graph.state import PipelineState


class EvaluatorAgent:
    name = "evaluator"

    def __init__(self, settings: Settings, resolver: ConflictResolver,
                 theme_store: ThemeStore) -> None:
        self._settings = settings
        self._resolver = resolver
        self._store = theme_store
        self._log = get_logger("agent.evaluator")

    def run(self, state: PipelineState) -> PipelineState:
        if self._settings.guardrails.require_grounding:  # guardrail 3
            kept, dropped = enforce_grounding(state.themes)
            state.themes = kept
            state.dropped_ungrounded = len(dropped)

        state.prior_themes = self._store.load()
        resolution = self._resolver.reconcile(state.themes, state.prior_themes)
        state.themes = resolution.themes
        state.resolving = resolution.resolving
        state.resolution_notes = resolution.notes
        if state.resolving and state.status is PipelineStatus.OK:
            state.status = PipelineStatus.RESOLVING

        self._store.save(state.themes)
        self._log.info("evaluator: %d themes kept, dropped_ungrounded=%d, resolving=%s",
                       len(state.themes), state.dropped_ungrounded, state.resolving)
        return state
