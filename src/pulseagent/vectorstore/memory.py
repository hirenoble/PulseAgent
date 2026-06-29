"""In-memory cosine vector store (demo/tests).

Vectors are assumed L2-normalized by the embedder, so cosine similarity is a dot
product. Adequate for thousands of posts; production uses pgvector or Pinecone.

Optional JSON persistence lets the two loops share a store across separate process
invocations (Loop 1 ingestion writes; Loop 2 chat reads), which is what ``seed_vector_store``
and the chat CLI rely on. Production backends are durable by nature and ignore this.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from ..models import Chunk, RetrievedChunk, Source
from .base import VectorRecord


class MemoryVectorStore:
    def __init__(self, persist_path: Optional[str] = None) -> None:
        self._records: dict[str, VectorRecord] = {}
        self._path = Path(persist_path) if persist_path else None
        if self._path and self._path.exists():
            self._load()

    def _load(self) -> None:
        try:
            rows = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        for r in rows:
            c = r["chunk"]
            chunk = Chunk(id=c["id"], post_id=c["post_id"], source=Source(c["source"]),
                          text=c["text"], created_at=datetime.fromisoformat(c["created_at"]),
                          metadata=c.get("metadata", {}))
            self._records[chunk.id] = VectorRecord(
                chunk=chunk, vector=np.asarray(r["vector"], dtype=np.float32))

    def _save(self) -> None:
        if not self._path:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        rows = [{
            "chunk": {"id": r.chunk.id, "post_id": r.chunk.post_id,
                      "source": r.chunk.source.value, "text": r.chunk.text,
                      "created_at": r.chunk.created_at.isoformat(),
                      "metadata": r.chunk.metadata},
            "vector": [round(float(x), 6) for x in r.vector.tolist()],
        } for r in self._records.values()]
        self._path.write_text(json.dumps(rows), encoding="utf-8")

    def upsert(self, records: Sequence[VectorRecord]) -> int:
        for rec in records:
            self._records[rec.chunk.id] = rec
        self._save()
        return len(records)

    def search(self, query_vector: np.ndarray, top_k: int,
               min_score: float = 0.0,
               since: Optional[datetime] = None) -> list[RetrievedChunk]:
        if not self._records:
            return []
        items = [r for r in self._records.values()
                 if since is None or r.chunk.created_at >= since]
        if not items:
            return []
        matrix = np.vstack([r.vector for r in items])
        scores = matrix @ query_vector
        order = np.argsort(-scores)[:top_k]
        results: list[RetrievedChunk] = []
        for i in order:
            score = float(scores[i])
            if score >= min_score:
                results.append(RetrievedChunk(chunk=items[i].chunk, score=score))
        return results

    def count(self) -> int:
        return len(self._records)
