"""Guardrail 2: PII scrubbing.

Redacts emails and phone numbers while deliberately preserving public @handles (which
are the unit of attribution for public posts). Conservative by design: when unsure, it
redacts.
"""
from __future__ import annotations

import re

from ..constants import EMAIL_RE, PHONE_RE, REDACTION_TOKEN

_EMAIL = re.compile(EMAIL_RE)
_PHONE = re.compile(PHONE_RE)


def scrub_text(text: str) -> str:
    text = _EMAIL.sub(REDACTION_TOKEN, text)
    text = _PHONE.sub(REDACTION_TOKEN, text)
    return text
