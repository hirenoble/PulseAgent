"""Orchestrator / Planner agent.

Sets up the run: records the start time, loads the rolling-average post volume from a
small on-disk history (used by the volume-anomaly intervention trigger), and records the
current batch volume at the end of the run.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from ..config import Settings
from ..logging_config import get_logger
from ..graph.state import PipelineState


class _VolumeTracker:
    def __init__(self, path: str, window: int = 7) -> None:
        self._path = Path(path)
        self._window = window

    def average(self) -> float | None:
        if not self._path.exists():
            return None
        try:
            hist = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        recent = [int(x) for x in hist][-self._window:]
        return sum(recent) / len(recent) if recent else None

    def record(self, count: int) -> None:
        hist = []
        if self._path.exists():
            try:
                hist = json.loads(self._path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                hist = []
        hist.append(int(count))
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(hist[-100:]), encoding="utf-8")


class OrchestratorAgent:
    name = "orchestrator"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._log = get_logger("agent.orchestrator")
        self._volume = _VolumeTracker(
            str(Path(settings.theme_store_path).parent / "volume_history.json"))

    def run(self, state: PipelineState) -> PipelineState:
        state.started_monotonic = time.monotonic()
        state.rolling_avg_volume = self._volume.average()
        self._log.info("planning %s run for %r (rolling avg volume=%s)",
                       state.mode, self._settings.product_name, state.rolling_avg_volume)
        return state

    def finalize(self, state: PipelineState) -> PipelineState:
        state.latency_seconds = time.monotonic() - state.started_monotonic
        if state.mode == "ingestion":
            self._volume.record(len(state.valid_posts))
        return state
