"""Renders a Digest into a concise, WhatsApp-friendly markdown message."""
from __future__ import annotations

from ..models import Digest, PipelineStatus, Severity

_SEV_ICON = {Severity.CRITICAL: "[CRITICAL]", Severity.HIGH: "[HIGH]",
             Severity.MEDIUM: "[med]", Severity.LOW: "[low]"}


def render_digest_markdown(digest: Digest, product_name: str) -> str:
    lines = [f"*PulseAgent digest - {product_name}* ({digest.window_label})", ""]
    if digest.status is PipelineStatus.NEEDS_HUMAN:
        lines.append("> Needs human review before action. Reasons:")
        for f in digest.flags:
            lines.append(f">  - {f.trigger.value}: {f.detail}")
        lines.append("")
    if not digest.themes:
        lines.append("_No significant themes in this window._")
        return "\n".join(lines)

    ranked = sorted(digest.themes,
                    key=lambda t: (list(Severity).index(t.severity), t.frequency),
                    reverse=True)
    for t in ranked:
        tag = _SEV_ICON.get(t.severity, "")
        emerging = " (emerging)" if t.is_emerging else ""
        lines.append(f"*{t.title}* {tag}{emerging}")
        lines.append(f"  {t.summary}")
        lines.append(f"  sentiment: {t.sentiment.value} | posts: {t.frequency} "
                     f"| sources: {', '.join(t.supporting_post_ids[:3])}"
                     f"{'...' if len(t.supporting_post_ids) > 3 else ''}")
        lines.append("")
    return "\n".join(lines).rstrip()
