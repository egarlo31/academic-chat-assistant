"""Retriever híbrido dense + BM25 con fusión RRF(10) (configuración final).

Estrategia seleccionada en las Fases 3/3.1 sobre el conjunto dev:
pool de 50 candidatos por vía, fusión Reciprocal Rank Fusion con k=10 y
top-k operativo 3. El índice BM25 se construye de forma perezosa desde la
misma colección pgvector (361 chunks en el corpus demo) y se valida la
compatibilidad de la colección antes de la primera consulta.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Dict, List, Optional

from app.config.settings import RAG_CANDIDATE_POOL, RAG_RRF_K
from app.rag.bm25 import Bm25Index
from app.rag.exceptions import RetrievalError
from app.rag.retriever import DocumentRetriever, PostgresRetriever, RetrievedChunk

logger = logging.getLogger(__name__)


class HybridRetriever(DocumentRetriever):
    def __init__(
        self,
        dense: PostgresRetriever,
        *,
        pool: int = RAG_CANDIDATE_POOL,
        rrf_k: int = RAG_RRF_K,
        refresh_interval_seconds: float = 30.0,
    ) -> None:
        self._dense = dense
        self._pool = pool
        self._rrf_k = rrf_k
        self._refresh_interval = refresh_interval_seconds
        self._bm25: Bm25Index | None = None
        self._corpus: List[RetrievedChunk] = []
        self._by_id: Dict[str, RetrievedChunk] = {}
        self._validated = False
        self._lock = asyncio.Lock()
        self._fingerprint: Optional[int] = None
        self._last_refresh_check = 0.0

    async def _fingerprint_now(self) -> Optional[int]:
        """Conteo de chunks de la colección; None si no se puede consultar."""
        engine = getattr(self._dense, "async_engine", None)
        if engine is None:
            return None
        try:
            from sqlalchemy import text

            async with engine.connect() as connection:
                row = (
                    await connection.execute(
                        text(
                            "SELECT count(*) FROM langchain_pg_embedding e "
                            "JOIN langchain_pg_collection c ON e.collection_id = c.uuid "
                            "WHERE c.name = :name"
                        ),
                        {"name": self._dense.vector_store.collection_name},
                    )
                ).scalar_one()
            return int(row)
        except Exception:  # sin fingerprint: se conserva el índice actual
            logger.debug("No se pudo comprobar el fingerprint del corpus.", exc_info=True)
            return None

    async def _ensure_index(self) -> None:
        if self._bm25 is not None:
            if time.monotonic() - self._last_refresh_check >= self._refresh_interval:
                fingerprint = await self._fingerprint_now()
                self._last_refresh_check = time.monotonic()
                if fingerprint is not None and fingerprint != self._fingerprint:
                    logger.info(
                        "Corpus cambió (%s -> %s chunks): reconstruyendo BM25.",
                        self._fingerprint,
                        fingerprint,
                    )
                    self._bm25 = None
                else:
                    return
            else:
                return
        async with self._lock:
            if self._bm25 is not None:
                return
            try:
                if not self._validated:
                    await self._dense.validate_collection_metadata()
                    self._validated = True
                self._corpus = await self._load_corpus()
            except RetrievalError:
                raise
            except Exception as exc:
                raise RetrievalError(
                    "No se pudo preparar el índice documental (PostgreSQL)."
                ) from exc
            self._by_id = {
                chunk.chunk_id: chunk for chunk in self._corpus if chunk.chunk_id
            }
            self._fingerprint = len(self._corpus)
            self._last_refresh_check = time.monotonic()
            self._bm25 = Bm25Index([chunk.text for chunk in self._corpus])
            logger.info("Índice BM25 construido: %d chunks.", len(self._corpus))

    async def _load_corpus(self) -> List[RetrievedChunk]:
        from sqlalchemy import text

        async with self._dense.async_engine.connect() as connection:
            rows = (
                await connection.execute(
                    text(
                        "SELECT e.document, e.cmetadata "
                        "FROM langchain_pg_embedding e "
                        "JOIN langchain_pg_collection c ON e.collection_id = c.uuid "
                        "WHERE c.name = :name "
                        "ORDER BY e.cmetadata->>'chunk_id'"
                    ),
                    {"name": self._dense.vector_store.collection_name},
                )
            ).all()
        chunks: List[RetrievedChunk] = []
        for document, metadata in rows:
            metadata = metadata or {}
            chunks.append(
                RetrievedChunk(
                    chunk_id=metadata.get("chunk_id"),
                    text=document or "",
                    score=0.0,
                    title=metadata.get("title") or "",
                    source_url=metadata.get("source") or "",
                    metadata=metadata,
                )
            )
        return chunks

    async def retrieve(
        self,
        query: str,
        limit: int = 3,
        min_score: float | None = None,
        filters: Dict | None = None,
    ) -> List[RetrievedChunk]:
        await self._ensure_index()
        dense_hits = await self._dense.retrieve(
            query=query, limit=self._pool, min_score=min_score, filters=filters
        )
        sparse_hits = self._bm25.search(query, limit=self._pool) if self._bm25 else []

        fused: Dict[str, float] = {}
        dense_by_id: Dict[str, RetrievedChunk] = {}
        for rank, chunk in enumerate(dense_hits, start=1):
            if not chunk.chunk_id:
                continue
            dense_by_id[chunk.chunk_id] = chunk
            fused[chunk.chunk_id] = fused.get(chunk.chunk_id, 0.0) + 1.0 / (
                self._rrf_k + rank
            )
        for rank, hit in enumerate(sparse_hits, start=1):
            chunk_id = self._corpus[hit.index].chunk_id
            if not chunk_id:
                continue
            fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (self._rrf_k + rank)

        max_rrf = 2.0 / (self._rrf_k + 1.0)
        ordered = sorted(fused.items(), key=lambda item: -item[1])
        results: List[RetrievedChunk] = []
        for chunk_id, score in ordered[:limit]:
            base = self._by_id.get(chunk_id) or dense_by_id.get(chunk_id)
            if base is None:
                continue
            results.append(base.model_copy(update={"score": round(score / max_rrf, 4)}))
        return results

    async def ping(self) -> bool:
        return await self._dense.ping()

    async def close(self) -> None:
        await self._dense.close()
