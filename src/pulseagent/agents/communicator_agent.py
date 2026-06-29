"""Communicator agent: render, moderate, faithfulness-check, flag, and deliver.

This is the last line of defense before a digest reaches a PM: it runs the outbound
moderation guardrail, the faithfulness (hallucination) check, and the human-intervention
monitor. If any high-severity trigger fires, the digest is delivered with a NEEDS_HUMAN
banner rather than presented as a confident, autonomous result.
"""
from __future__ import annotations

from ..config import Settings
from ..delivery.base import DeliveryChannel
from ..delivery.render import render_digest_markdown
from ..exceptions import DeliveryError
from ..guardrails import check_faithfulness, moderate
from ..intervention import InterventionMonitor
from ..logging_config import get_logger
from ..models import Digest, InterventionTrigger, PipelineStatus, Severity
from ..graph.state import PipelineState

_HARD_TRIGGERS = {
    InterventionTrigger.LOW_CONFIDENCE,
    InterventionTrigger.SENSITIVE_CONTENT,
    InterventionTrigger.SOURCE_FAILURE,
}


class CommunicatorAgent:
    name = "communicator"

    def __init__(self, channel: DeliveryChannel, settings: Settings,
                 monitor: InterventionMonitor) -> None:
        self._channel = channel
        self._settings = settings
        self._monitor = monitor
        self._log = get_logger("agent.communicator")

    def run(self, state: PipelineState) -> PipelineState:
        draft = Digest.make(self._settings.window_label, state.themes)
        body = render_digest_markdown(draft, self._settings.product_name)

        if self._settings.guardrails.enable_moderation:  # guardrail 6
            body, state.sensitive_detected = moderate(body)
        if self._settings.guardrails.enable_faithfulness_check:  # guardrail 4
            state.faithfulness = check_faithfulness(body, state.themes)

        state.flags = self._monitor.assess(
            synthesis_confidence=state.tot_confidence, resolving=state.resolving,
            sensitive_detected=state.sensitive_detected, source_failure=state.source_failure,
            batch_volume=len(state.valid_posts), rolling_avg_volume=state.rolling_avg_volume,
            pm_requested=state.pm_requested)

        if any(f.trigger in _HARD_TRIGGERS for f in state.flags):
            state.status = PipelineStatus.NEEDS_HUMAN
        elif state.resolving and state.status is PipelineStatus.OK:
            state.status = PipelineStatus.RESOLVING

        digest = Digest.make(self._settings.window_label, state.themes,
                             status=state.status, flags=state.flags)
        body = render_digest_markdown(digest, self._settings.product_name)
        state.digest = digest
        state.body = body

        try:
            self._channel.send(digest, body)
        except DeliveryError as exc:
            self._log.error("delivery failed: %s", exc)
            state.errors.append(f"delivery: {exc}")
            if state.status is PipelineStatus.OK:
                state.status = PipelineStatus.DEGRADED
        return state
