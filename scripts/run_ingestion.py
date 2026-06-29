#!/usr/bin/env python3
"""Run Loop 1: scheduled ingestion -> synthesis -> evaluation -> delivery.

Usage:
    python scripts/run_ingestion.py
Honors all PULSEAGENT_* environment variables (see .env.example). In the default demo
profile this reads data/samples, synthesizes themes, and prints + writes a digest.
"""
import _bootstrap  # noqa: F401
import json

from pulseagent.app import run_ingestion

SEEDED_EMERGING = ["unauthorized", "widget", "screenreader"]


def main() -> None:
    state = run_ingestion(seeded_emerging=SEEDED_EMERGING)
    print("\n--- run summary ---")
    print("status        :", state.status.value)
    print("themes         :", len(state.themes))
    print("ToT confidence :", round(state.tot_confidence, 3))
    print("nodes explored :", state.nodes_explored)
    print("resolving      :", state.resolving)
    print("flags          :", [f.trigger.value for f in state.flags])
    if state.metrics:
        print("metrics        :", json.dumps(state.metrics.as_dict(), indent=2))


if __name__ == "__main__":
    main()
