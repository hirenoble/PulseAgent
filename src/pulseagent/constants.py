"""Project-wide constants and immutable defaults.

Keeping these in one place avoids "magic numbers" scattered across the codebase and
gives a single source of truth for tuning. Anything a deployment is expected to change
lives in :mod:`pulseagent.config`; values that are conceptual defaults live here.
"""
from __future__ import annotations

from typing import Final

# --- Tree-of-Thoughts search defaults (see synthesis/tree_of_thoughts.py) ---
TOT_BEAM_WIDTH: Final[int] = 3            # k: number of candidate theme-sets kept per depth
TOT_DEPTH: Final[int] = 3                 # number of refinement rounds
TOT_BRANCHING_FACTOR: Final[int] = 3      # children generated per beam node
TOT_RESERVED_EMERGING_SLOTS: Final[int] = 1  # beam slots reserved for emerging/sparse themes

# --- Retrieval defaults ---
EMBEDDING_DIM: Final[int] = 256           # dimensionality for the offline hashing embedder
RETRIEVAL_TOP_K: Final[int] = 25
RETRIEVAL_MIN_SCORE: Final[float] = 0.05  # cosine floor; below this a result is "low relevance"
CHUNK_MAX_CHARS: Final[int] = 1200
CHUNK_OVERLAP_CHARS: Final[int] = 150

# --- Theme / conflict thresholds ---
EMERGING_MAX_FREQUENCY: Final[int] = 2    # a theme seen in <= N posts is "emerging/sparse"
CONFLICT_SENTIMENT_FLIP_TRIGGERS_RESOLVE: Final[bool] = True
LOW_CONFIDENCE_THRESHOLD: Final[float] = 0.55  # below this synthesis confidence -> human review
VOLUME_SPIKE_RATIO: Final[float] = 3.0    # batch volume / rolling avg above this -> anomaly flag

# --- Metric names (stable identifiers used in eval artifacts) ---
METRIC_THEME_COHERENCE: Final[str] = "theme_coherence"
METRIC_COVERAGE: Final[str] = "coverage"
METRIC_EMERGING_RECALL: Final[str] = "emerging_theme_recall"
METRIC_SOURCE_GROUNDING: Final[str] = "source_grounding"
METRIC_DIGEST_FAITHFULNESS: Final[str] = "digest_faithfulness"
METRIC_RETRIEVAL_RELEVANCE: Final[str] = "retrieval_relevance"
METRIC_LATENCY_S: Final[str] = "latency_seconds"
METRIC_PM_USEFULNESS: Final[str] = "pm_rated_usefulness"

ALL_METRICS: Final[tuple[str, ...]] = (
    METRIC_THEME_COHERENCE, METRIC_COVERAGE, METRIC_EMERGING_RECALL,
    METRIC_SOURCE_GROUNDING, METRIC_DIGEST_FAITHFULNESS, METRIC_RETRIEVAL_RELEVANCE,
    METRIC_LATENCY_S, METRIC_PM_USEFULNESS,
)

# Default target thresholds; a deployment can override via config. ``latency_seconds``
# is an upper bound (lower is better); the rest are lower bounds (higher is better).
DEFAULT_METRIC_TARGETS: Final[dict[str, float]] = {
    METRIC_THEME_COHERENCE: 0.70,
    METRIC_COVERAGE: 0.75,
    METRIC_EMERGING_RECALL: 0.60,
    METRIC_SOURCE_GROUNDING: 1.00,
    METRIC_DIGEST_FAITHFULNESS: 0.95,
    # Calibrated to the offline hashing embedder shipped in the demo profile. Deployments
    # using real embeddings (OpenAI) should raise this to >= 0.50 via config.
    METRIC_RETRIEVAL_RELEVANCE: 0.20,
    METRIC_LATENCY_S: 120.0,
    METRIC_PM_USEFULNESS: 0.70,
}

# Metrics where a LOWER value is better.
LOWER_IS_BETTER: Final[frozenset[str]] = frozenset({METRIC_LATENCY_S})

# --- PII / moderation patterns (guardrail layers 2 and 6) ---
EMAIL_RE: Final[str] = r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"
PHONE_RE: Final[str] = r"(?<!\w)(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{3}\)?[\s.\-]?)\d{3}[\s.\-]?\d{4}(?!\w)"
HANDLE_RE: Final[str] = r"(?<!\w)@[A-Za-z0-9_]{2,30}"  # preserved (public handle), not redacted

# A deliberately small, illustrative moderation list. Production deployments should
# back this with a managed moderation API; the interface in guardrails/moderation.py
# is built so that swap is a one-line change.
MODERATION_BLOCKLIST: Final[tuple[str, ...]] = (
    "kill yourself", "kys", "doxx", "swatting",
)

REDACTION_TOKEN: Final[str] = "[REDACTED]"
