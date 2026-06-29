"""Prompt templates for the LLM-backed synthesis model.

These are deliberately explicit about the JSON contract so outputs can be parsed
deterministically. They are not used by the offline demo (which uses the heuristic
model), but document exactly how the production path reasons.
"""
from __future__ import annotations

SYSTEM = (
    "You are PulseAgent's insight synthesizer. You read public product-feedback posts "
    "and group them into a small set of coherent THEMES. Every theme must be grounded in "
    "specific posts (cite their ids). Surface emerging or sparse themes even when they "
    "appear in only one or two posts. Be precise and never invent feedback that is not "
    "present in the evidence."
)

PROPOSE = """\
PRODUCT: {product}

EVIDENCE (each line: <post_id> :: <text>):
{evidence}

CURRENT THEME SET (may be empty):
{current}

Task: produce {n} ALTERNATIVE candidate theme sets that improve on the current one by
merging, splitting, refining, or adding an emerging theme. Reserve attention for small
but important signals.

Return JSON: a list of {n} objects, each:
{{"themes": [{{"title": str, "summary": str, "sentiment": "negative|neutral|positive|mixed",
"severity": "low|medium|high|critical", "supporting_post_ids": [str],
"keywords": [str], "is_emerging": bool}}]}}
"""

EVALUATE = """\
PRODUCT: {product}
EVIDENCE post ids: {post_ids}

CANDIDATE THEME SET:
{candidate}

Score this candidate from 0..1 on four axes and return JSON:
{{"coherence": float, "coverage": float, "grounding": float, "emerging_coverage": float}}
- coherence: are themes internally consistent and distinct?
- coverage: what fraction of the evidence is represented?
- grounding: are all themes backed by cited post ids that exist in the evidence?
- emerging_coverage: are small/emerging signals surfaced rather than buried?
"""
