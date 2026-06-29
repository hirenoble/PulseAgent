"""Embeds and indexes chunks, and performs semantic retrieval.

Failure handling: an empty or below-threshold result set is returned as an empty list
(callers treat that as a retrieval miss and may flag low relevance) rather than raising,
so a sparse window degrades gracefully instead of aborting the run.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Sequence

from ..config import RetrievalConfig
from ..embeddings.base import Embedder
from ..logging_config import get_logger
from ..models import Chunk, RetrievedChunk
from ..vectorstore.base import VectorRecord, VectorStore

log = get_logger("retrieval")


class Retriever:
    def __init__(self, embedder: Embedder, store: VectorStore, config: RetrievalConfig) -> None:
        self._embedder = embedder
        self._store = store
        self._config = config

    def index(self, chunks: Sequence[Chunk]) -> int:
        if not chunks:
            return 0
        vectors = self._embedder.embed([c.text for c in chunks])
        records = [VectorRecord(chunk=c, vector=vectors[i]) for i, c in enumerate(chunks)]
        written = self._store.upsert(records)
        log.info("indexed %d chunks (store size=%d)", written, self._store.count())
        return written

    def retrieve(self, query: str, *, top_k: Optional[int] = None,
                 since: Optional[datetime] = None) -> list[RetrievedChunk]:
        vector = self._embedder.embed([query])[0]
        results = self._store.search(
            vector, top_k=top_k or self._config.top_k,
            min_score=self._config.min_score, since=since,
        )
        log.info("retrieved %d chunks for query=%r", len(results), query[:60])
        return results

    def store_size(self) -> int:
        return self._store.count()
