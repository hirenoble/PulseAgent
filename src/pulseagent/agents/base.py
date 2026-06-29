from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..graph.state import PipelineState


@runtime_checkable
class Agent(Protocol):
    name: str

    def run(self, state: PipelineState) -> PipelineState:
        ...
