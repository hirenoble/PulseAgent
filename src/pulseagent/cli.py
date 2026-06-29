"""Console entrypoints exposed via ``[project.scripts]`` in pyproject.toml.

After ``pip install -e .`` these are available as ``pulseagent-ingest`` and
``pulseagent-chat``.
"""
from __future__ import annotations

import json
import sys

from .app import run_chat, run_ingestion


def ingest() -> None:
    state = run_ingestion(seeded_emerging=["unauthorized", "widget", "screenreader"])
    summary = {
        "status": state.status.value,
        "themes": len(state.themes),
        "tot_confidence": round(state.tot_confidence, 3),
        "flags": [f.trigger.value for f in state.flags],
        "metrics": state.metrics.as_dict() if state.metrics else None,
    }
    print(json.dumps(summary, indent=2))


def chat() -> None:
    query = " ".join(sys.argv[1:]) or "what are the top issues this week?"
    state = run_chat(query)
    print(json.dumps({"query": query, "themes": len(state.themes),
                      "status": state.status.value}, indent=2))
