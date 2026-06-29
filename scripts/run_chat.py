#!/usr/bin/env python3
"""Run Loop 2: on-demand PM chat.

Usage:
    python scripts/run_chat.py "why are people unhappy about login?"
Reads from the existing vector store, so run ingestion (or seed_vector_store) first.
"""
import _bootstrap  # noqa: F401
import sys

from pulseagent.app import run_chat


def main() -> None:
    query = " ".join(sys.argv[1:]) or "what are the top issues this week?"
    state = run_chat(query)
    print("\n--- chat summary ---")
    print("query  :", query)
    print("themes :", len(state.themes))
    print("status :", state.status.value)


if __name__ == "__main__":
    main()
