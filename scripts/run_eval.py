#!/usr/bin/env python3
"""Offline evaluation harness.

Runs an ingestion pass against the fixture data using the seeded ground-truth in
data/eval/seeded_themes.json, prints the eight-metric report, and writes the result to
data/eval/evaluation_results.json.

Usage:
    python scripts/run_eval.py
"""
import _bootstrap  # noqa: F401
import json
from pathlib import Path

from pulseagent.app import run_ingestion
from pulseagent.config import demo_settings

ROOT = Path(__file__).resolve().parent.parent
SEED_FILE = ROOT / "data" / "eval" / "seeded_themes.json"
OUT_FILE = ROOT / "data" / "eval" / "evaluation_results.json"


def main() -> None:
    seeded = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    keywords = seeded.get("seeded_emerging_keywords", [])
    state = run_ingestion(settings=demo_settings(), seeded_emerging=keywords)
    report = state.metrics.as_dict()
    OUT_FILE.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print("\nwrote", OUT_FILE.relative_to(ROOT))
    print("ALL PASSED:", report["all_passed"])


if __name__ == "__main__":
    main()
