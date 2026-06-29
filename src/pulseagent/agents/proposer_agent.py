"""Proposer agent: runs Tree-of-Thoughts synthesis over the evidence."""
from __future__ import annotations

from ..logging_config import get_logger
from ..synthesis.tree_of_thoughts import TreeOfThoughts
from ..graph.state import PipelineState


class ProposerAgent:
    name = "proposer"

    def __init__(self, engine: TreeOfThoughts) -> None:
        self._engine = engine
        self._log = get_logger("agent.proposer")

    def run(self, state: PipelineState) -> PipelineState:
        result = self._engine.synthesize(state.evidence)
        # propagate the engine's confidence onto each theme for downstream display
        for t in result.theme_set.themes:
            t.confidence = round(max(t.confidence, result.confidence), 4)
        state.themes = result.theme_set.themes
        state.tot_confidence = result.confidence
        state.nodes_explored = result.nodes_explored
        self._log.info("ToT produced %d themes (confidence=%.3f, nodes=%d)",
                       len(state.themes), state.tot_confidence, state.nodes_explored)
        return state
