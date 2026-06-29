"""Typed exception hierarchy.

A single base (:class:`PulseAgentError`) lets callers catch "anything PulseAgent" while
specific subclasses allow precise handling (e.g. a collector failure triggers the
API-failure fallback guardrail rather than crashing the run).
"""
from __future__ import annotations


class PulseAgentError(Exception):
    """Base class for all PulseAgent errors."""


class ConfigError(PulseAgentError):
    """Raised when configuration is missing or invalid."""


class CollectorError(PulseAgentError):
    """Raised when a data source cannot be reached or returns invalid data."""


class RetrievalError(PulseAgentError):
    """Raised when embedding or vector-store operations fail irrecoverably."""


class SynthesisError(PulseAgentError):
    """Raised when the Tree-of-Thoughts engine cannot produce a candidate."""


class DeliveryError(PulseAgentError):
    """Raised when a digest cannot be delivered to the configured channel."""


class GuardrailTripped(PulseAgentError):
    """Raised when a hard guardrail blocks the pipeline (vs. a soft, logged degrade)."""


class RateLimitExceeded(PulseAgentError):
    """Raised when an outbound call would exceed the configured rate budget."""
