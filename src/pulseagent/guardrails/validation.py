"""Guardrail 1: input validation and source filtering."""
from __future__ import annotations

from typing import Sequence

from ..logging_config import get_logger
from ..models import Post

log = get_logger("guardrail.validation")

_MIN_LEN = 3
_MAX_LEN = 20000


def validate_posts(posts: Sequence[Post]) -> tuple[list[Post], int]:
    """Return (valid_posts, dropped_count). Drops empty/oversized/dupe-id posts."""
    seen: set[str] = set()
    valid: list[Post] = []
    for p in posts:
        text = (p.text or "").strip()
        if not (_MIN_LEN <= len(text) <= _MAX_LEN):
            continue
        if p.id in seen:
            continue
        seen.add(p.id)
        valid.append(p)
    dropped = len(posts) - len(valid)
    if dropped:
        log.info("validation dropped %d/%d posts", dropped, len(posts))
    return valid, dropped
