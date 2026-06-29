"""Human-intervention triggers (six conditions).

The monitor inspects a completed (or in-flight) pipeline state and returns flags. The
orchestrator routes to a human-review terminus when any flag fires, rather than
auto-delivering a digest it is not confident in.
"""
from __future__ import annotations

from typing import Optional, Sequence

from .config import GuardrailConfig
from .logging_config import get_logger
from .models import InterventionFlag, InterventionTrigger, Severity

log = get_logger("intervention")


class InterventionMonitor:
    def __init__(self, guardrails: GuardrailConfig) -> None:
        self._g = guardrails

    def assess(self, *, synthesis_confidence: float, resolving: bool,
               sensitive_detected: bool, source_failure: bool,
               batch_volume: int, rolling_avg_volume: Optional[float],
               pm_requested: bool = False) -> list[InterventionFlag]:
        flags: list[InterventionFlag] = []
        if synthesis_confidence < self._g.low_confidence_threshold:
            flags.append(InterventionFlag(
                InterventionTrigger.LOW_CONFIDENCE,
                f"confidence {synthesis_confidence:.2f} < {self._g.low_confidence_threshold:.2f}",
                Severity.HIGH))
        if resolving:
            flags.append(InterventionFlag(
                InterventionTrigger.CONFLICTING_SIGNALS,
                "short- vs long-term signals required reconciliation", Severity.MEDIUM))
        if sensitive_detected:
            flags.append(InterventionFlag(
                InterventionTrigger.SENSITIVE_CONTENT,
                "moderation modified outbound content", Severity.HIGH))
        if source_failure:
            flags.append(InterventionFlag(
                InterventionTrigger.SOURCE_FAILURE,
                "a collector failed or returned anomalous data", Severity.HIGH))
        if rolling_avg_volume and rolling_avg_volume > 0:
            ratio = batch_volume / rolling_avg_volume
            if ratio >= self._g.volume_spike_ratio:
                flags.append(InterventionFlag(
                    InterventionTrigger.VOLUME_ANOMALY,
                    f"volume {batch_volume} is {ratio:.1f}x rolling avg", Severity.MEDIUM))
        if pm_requested:
            flags.append(InterventionFlag(
                InterventionTrigger.PM_OVERRIDE, "PM explicitly requested review",
                Severity.LOW))
        if flags:
            log.warning("intervention flags raised: %s", [f.trigger.value for f in flags])
        return flags
