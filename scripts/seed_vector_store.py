#!/usr/bin/env python3
"""Populate the vector store from the configured collector without delivering a digest.

Useful before running the chat loop in the demo profile (so Loop 2 has data to retrieve).

Usage:
    python scripts/seed_vector_store.py
"""
import _bootstrap  # noqa: F401

from pulseagent.config import load_settings
from pulseagent.factory import build_container
from pulseagent.graph.state import PipelineState
from pulseagent.logging_config import configure_logging


def main() -> None:
    settings = load_settings()
    configure_logging(settings.log_level, settings.log_json)
    container = build_container(settings)
    state = PipelineState(mode="ingestion")
    state = container.orchestrator.run(state)
    state = container.collector.run(state)
    state = container.retriever.run(state)
    print(f"seeded vector store: indexed {len(state.chunks)} chunks "
          f"({container.retriever_service.store_size()} total in store)")


if __name__ == "__main__":
    main()
