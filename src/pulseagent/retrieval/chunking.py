"""Chunking.

Social posts are usually short, so the default strategy is one chunk per post. Longer
bodies (e.g. Reddit self-text) are split on sentence/paragraph boundaries with a small
overlap so that context is preserved across chunk edges.
"""
from __future__ import annotations

import re
from typing import Iterable

from ..constants import CHUNK_MAX_CHARS, CHUNK_OVERLAP_CHARS
from ..models import Chunk, Post, stable_id

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def _split_long(text: str, max_chars: int, overlap: int) -> list[str]:
    sentences = _SENT_SPLIT.split(text)
    chunks: list[str] = []
    current = ""
    for sent in sentences:
        if len(current) + len(sent) + 1 <= max_chars:
            current = f"{current} {sent}".strip()
        else:
            if current:
                chunks.append(current)
            tail = current[-overlap:] if overlap and current else ""
            current = f"{tail} {sent}".strip()
    if current:
        chunks.append(current)
    return chunks or [text]


def chunk_post(post: Post, max_chars: int = CHUNK_MAX_CHARS,
               overlap: int = CHUNK_OVERLAP_CHARS) -> list[Chunk]:
    text = post.text.strip()
    if not text:
        return []
    parts = [text] if len(text) <= max_chars else _split_long(text, max_chars, overlap)
    chunks: list[Chunk] = []
    for i, part in enumerate(parts):
        chunks.append(Chunk(
            id=stable_id(post.id, str(i)), post_id=post.id, text=part,
            source=post.source, created_at=post.created_at,
            metadata={"author_handle": post.author_handle, "url": post.url,
                      "score": post.score, "part": i},
        ))
    return chunks


def chunk_posts(posts: Iterable[Post], **kw) -> list[Chunk]:
    out: list[Chunk] = []
    for post in posts:
        out.extend(chunk_post(post, **kw))
    return out
