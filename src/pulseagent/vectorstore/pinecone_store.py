"""Pinecone backend (production). Imported lazily."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, Sequence

import numpy as np

from ..models import Chunk, RetrievedChunk, Source
from .base import VectorRecord


class PineconeStore:
    def __init__(self, api_key: str, index_name: str, dim: int) -> None:
        try:
            from pinecone import Pinecone, ServerlessSpec  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise ImportError("`pip install pinecone` to use the Pinecone backend.") from exc
        pc = Pinecone(api_key=api_key)
        if index_name not in [i["name"] for i in pc.list_indexes()]:
            pc.create_index(name=index_name, dimension=dim, metric="cosine",
                            spec=ServerlessSpec(cloud="aws", region="us-east-1"))
        self._index = pc.Index(index_name)

    def upsert(self, records: Sequence[VectorRecord]) -> int:
        vectors = []
        for rec in records:
            c = rec.chunk
            vectors.append({
                "id": c.id, "values": np.asarray(rec.vector, dtype=np.float32).tolist(),
                "metadata": {"post_id": c.post_id, "source": c.source.value, "text": c.text,
                             "created_at": c.created_at.isoformat()},
            })
        self._index.upsert(vectors=vectors)
        return len(records)

    def search(self, query_vector: np.ndarray, top_k: int,
               min_score: float = 0.0,
               since: Optional[datetime] = None) -> list[RetrievedChunk]:
        res = self._index.query(vector=np.asarray(query_vector, dtype=np.float32).tolist(),
                                top_k=top_k, include_metadata=True)
        out: list[RetrievedChunk] = []
        for match in res.get("matches", []):
            score = float(match["score"])
            if score < min_score:
                continue
            md = match.get("metadata", {})
            created = datetime.fromisoformat(md.get("created_at")) if md.get("created_at") \
                else datetime.now(timezone.utc)
            if since is not None and created < since:
                continue
            chunk = Chunk(id=match["id"], post_id=md.get("post_id", ""),
                          source=Source(md.get("source", "fixture")), text=md.get("text", ""),
                          created_at=created, metadata={})
            out.append(RetrievedChunk(chunk=chunk, score=score))
        return out

    def count(self) -> int:
        try:
            return int(self._index.describe_index_stats().get("total_vector_count", 0))
        except Exception:  # pragma: no cover
            return -1
