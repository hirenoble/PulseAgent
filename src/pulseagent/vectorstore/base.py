"""Vector store protocol shared by the in-memory, pgvector and Pinecone backends."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional, Protocol, Sequence, runtime_checkable

import numpy as np

from ..models import Chunk, RetrievedChunk


@dataclass(slots=True)
class VectorRecord:
    chunk: Chunk
    vector: np.ndarray


@runtime_checkable
class VectorStore(Protocol):
    def upsert(self, records: Sequence[VectorRecord]) -> int:
        """Insert/update records; returns number written."""
        ...

    def search(self, query_vector: np.ndarray, top_k: int,
               min_score: float = 0.0,
               since: Optional[Any] = None) -> list[RetrievedChunk]:
        ...

    def count(self) -> int:
        ...
