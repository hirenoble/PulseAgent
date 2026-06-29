"""Offline, deterministic embedder.

A hashing bag-of-words vectorizer with sublinear term weighting and L2 normalization.
It produces stable, reproducible vectors with no model download or network call, which
makes the demo profile fully self-contained while still giving meaningful cosine
similarity for retrieval. Swap in :mod:`openai_embeddings` for production semantics.

Uses a stable content hash (not Python's salted ``hash``) so vectors are identical across
processes and runs - important for reproducible evaluation and non-flaky tests.
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Sequence

import numpy as np

_TOKEN_RE = re.compile(r"[a-z0-9']+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


class HashingEmbedder:
    def __init__(self, dim: int = 256, seed: int = 1) -> None:
        self.dim = dim
        self._seed = seed

    def _index(self, token: str) -> tuple[int, float]:
        digest = hashlib.blake2b(f"{self._seed}:{token}".encode("utf-8"),
                                 digest_size=8).digest()
        h = int.from_bytes(digest, "big")
        idx = h % self.dim
        sign = 1.0 if (h >> 63) & 1 else -1.0  # signed hashing reduces collisions
        return idx, sign

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            counts: dict[int, float] = {}
            signs: dict[int, float] = {}
            for tok in _tokenize(text):
                idx, sign = self._index(tok)
                counts[idx] = counts.get(idx, 0.0) + 1.0
                signs[idx] = sign
            for idx, count in counts.items():
                out[row, idx] = signs[idx] * (1.0 + math.log(count))
            norm = np.linalg.norm(out[row])
            if norm > 0:
                out[row] /= norm
        return out
