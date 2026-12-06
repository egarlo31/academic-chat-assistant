import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from langchain_ollama import OllamaEmbeddings
from langchain_postgres import PGVector
from pydantic import BaseModel, ValidationError, field_validator, model_validator
from sqlalchemy.ext.asyncio import create_async_engine

from app.config.settings import (
    OLLAMA_BASE_URL,
    OLLAMA_EMBEDDING_MODEL,
    PG_VECTOR_COLLECTION,
    get_database_url_async,
)
from app.rag.exceptions import RetrievalError

logger = logging.getLogger(__name__)

REQUIRED_METADATA_KEYS = ("source", "title")


class InvalidChunkMetadataError(RetrievalError):
    """Error lanzado cuando un fragmento recuperado carece de metadatos obligatorios."""


class RetrievedChunk(BaseModel):
    chunk_id: Optional[str] = None
    text: str
    score: float
    title: str
    source_url: str
    metadata: Dict[str, Any]

    @field_validator("title", "source_url")
    @classmethod
    def _validate_non_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("El metadato obligatorio no puede estar vacío.")
        return value

    @model_validator(mode="after")
    def _validate_required_metadata(self) -> "RetrievedChunk":
        self.metadata.setdefault("title", self.title)
        self.metadata.setdefault("source", self.source_url)
        return self


class DocumentRetriever(ABC):
    @abstractmethod
    async def retrieve(
        self,
        query: str,
        limit: int = 3,
        min_score: Optional[float] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[RetrievedChunk]:
        pass

    async def close(self) -> None:
        return None


class PostgresRetriever(DocumentRetriever):
    def __init__(
        self,
        connection_string: Optional[str] = None,
        collection_name: Optional[str] = None,
        ollama_base_url: Optional[str] = None,
        embedding_model: Optional[str] = None,
    ):
        db_url = connection_string or get_database_url_async()
        self.embedder = OllamaEmbeddings(
            model=embedding_model or OLLAMA_EMBEDDING_MODEL,
            base_url=ollama_base_url or OLLAMA_BASE_URL,
        )
        self.async_engine = create_async_engine(db_url)
        self.vector_store = PGVector(
            embeddings=self.embedder,
            collection_name=collection_name or PG_VECTOR_COLLECTION,
            connection=self.async_engine,
            use_jsonb=True,
        )

    async def retrieve(
        self,
        query: str,
        limit: int = 3,
        min_score: Optional[float] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[RetrievedChunk]:
        search_kwargs: Dict[str, Any] = {"k": limit}
        if filters:
            search_kwargs["filter"] = filters

        try:
            resultados = await self.vector_store.asimilarity_search_with_score(
                query, **search_kwargs
            )
        except Exception as exc:
            logger.exception("Fallo en la recuperación documental (Ollama/PostgreSQL)")
            raise RetrievalError(
                "No se pudo completar la búsqueda en la base documental."
            ) from exc

        chunks_recuperados: List[RetrievedChunk] = []
        for doc, distancia in resultados:
            score_similitud = round(1.0 - distancia, 4)
            if min_score is not None and score_similitud < min_score:
                continue

            metadata = dict(doc.metadata or {})
            try:
                chunk = RetrievedChunk(
                    chunk_id=metadata.get("chunk_id"),
                    text=doc.page_content,
                    score=score_similitud,
                    title=metadata.get("title") or "",
                    source_url=metadata.get("source") or "",
                    metadata=metadata,
                )
            except ValidationError as exc:
                logger.error(
                    "Fragmento con metadatos inválidos en PostgreSQL: %s",
                    str(metadata),
                )
                raise InvalidChunkMetadataError(
                    "El fragmento recuperado no cumple con los metadatos obligatorios."
                ) from exc

            chunks_recuperados.append(chunk)

        chunks_recuperados.sort(key=lambda x: x.score, reverse=True)
        return chunks_recuperados

    async def close(self) -> None:
        await self.async_engine.dispose()