"""PostgreSQL + pgvector backend (production). Imported lazily.

Schema (created on first use)::

    CREATE EXTENSION IF NOT EXISTS vector;
    CREATE TABLE pulseagent_chunks (
        id TEXT PRIMARY KEY,
        post_id TEXT NOT NULL,
        source TEXT NOT NULL,
        text TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        metadata JSONB NOT NULL DEFAULT '{}',
        embedding vector(<dim>)
    );
    CREATE INDEX ON pulseagent_chunks USING ivfflat (embedding vector_cosine_ops);
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional, Sequence

import numpy as np

from ..models import Chunk, RetrievedChunk, Source
from .base import VectorRecord


class PgVectorStore:
    def __init__(self, dsn: str, dim: int, table: str = "pulseagent_chunks") -> None:
        try:
            import psycopg  # type: ignore
            from pgvector.psycopg import register_vector  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "pgvector backend needs `pip install 'psycopg[binary]' pgvector`."
            ) from exc
        self._psycopg = psycopg
        self._register_vector = register_vector
        self._dsn = dsn
        self._dim = dim
        self._table = table
        self._ensure_schema()

    def _connect(self):
        conn = self._psycopg.connect(self._dsn, autocommit=True)
        self._register_vector(conn)
        return conn

    def _ensure_schema(self) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            cur.execute(
                f"CREATE TABLE IF NOT EXISTS {self._table} ("
                "id TEXT PRIMARY KEY, post_id TEXT NOT NULL, source TEXT NOT NULL, "
                "text TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL, "
                f"metadata JSONB NOT NULL DEFAULT '{{}}', embedding vector({self._dim}));"
            )

    def upsert(self, records: Sequence[VectorRecord]) -> int:
        with self._connect() as conn, conn.cursor() as cur:
            for rec in records:
                c = rec.chunk
                cur.execute(
                    f"INSERT INTO {self._table} (id, post_id, source, text, created_at, metadata, embedding) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO UPDATE SET "
                    "text=EXCLUDED.text, embedding=EXCLUDED.embedding, metadata=EXCLUDED.metadata;",
                    (c.id, c.post_id, c.source.value, c.text, c.created_at,
                     json.dumps(c.metadata), np.asarray(rec.vector, dtype=np.float32)),
                )
        return len(records)

    def search(self, query_vector: np.ndarray, top_k: int,
               min_score: float = 0.0,
               since: Optional[datetime] = None) -> list[RetrievedChunk]:
        clause, params = "", [np.asarray(query_vector, dtype=np.float32)]
        if since is not None:
            clause = "WHERE created_at >= %s"
            params.append(since)
        params += [np.asarray(query_vector, dtype=np.float32), top_k]
        sql = (f"SELECT id, post_id, source, text, created_at, metadata, "
               f"1 - (embedding <=> %s) AS score FROM {self._table} {clause} "
               f"ORDER BY embedding <=> %s LIMIT %s;")
        out: list[RetrievedChunk] = []
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            for row in cur.fetchall():
                score = float(row[6])
                if score < min_score:
                    continue
                chunk = Chunk(id=row[0], post_id=row[1], source=Source(row[2]),
                              text=row[3], created_at=row[4], metadata=row[5] or {})
                out.append(RetrievedChunk(chunk=chunk, score=score))
        return out

    def count(self) -> int:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {self._table};")
            return int(cur.fetchone()[0])
