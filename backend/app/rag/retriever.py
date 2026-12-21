import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from langchain_postgres import PGVector
from pydantic import BaseModel, ValidationError, field_validator, model_validator
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine

from app.config.settings import settings
from app.rag.embeddings import build_embedding_provider
from app.rag.exceptions import IndexIncompatibilityError, RetrievalError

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

    async def ping(self) -> bool:
        """Comprobación de disponibilidad sin inferencia (readiness)."""
        return True


class PostgresRetriever(DocumentRetriever):
    def __init__(
        self,
        connection_string: Optional[str] = None,
        collection_name: Optional[str] = None,
        ollama_base_url: Optional[str] = None,
        embedding_model: Optional[str] = None,
        provider: Optional[str] = None,
        embedder: Any = None,
    ):
        db_url: str | URL
        if connection_string:
            db_url = connection_string
        else:
            db_url = URL.create(
                drivername="postgresql+psycopg_async",
                username=settings.postgres_user,
                password=settings.require_postgres_password(),
                host=settings.postgres_host,
                port=settings.postgres_port,
                database=settings.postgres_db,
            )

        if embedder is not None:
            self.embedder = embedder
        elif embedding_model is not None and provider is None:
            # Compatibilidad: llamadas históricas que pasaban el modelo
            # Ollama resuelven al proveedor Ollama con ese modelo.
            self.embedder = build_embedding_provider(
                provider="ollama", model=embedding_model, ollama_base_url=ollama_base_url
            )
        else:
            self.embedder = build_embedding_provider(
                provider=provider, ollama_base_url=ollama_base_url
            )
        self.async_engine = create_async_engine(
            db_url,
            connect_args={"connect_timeout": 5},
        )
        self.vector_store = PGVector(
            embeddings=self.embedder,
            collection_name=collection_name or settings.resolve_collection_name(),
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
            logger.exception("Fallo en la recuperación documental (embeddings/PostgreSQL)")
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

    async def ping(self) -> bool:
        from sqlalchemy import text

        async with self.async_engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True

    async def validate_collection_metadata(self) -> None:
        """Rechaza la colección si sus metadatos declaran otro embedding.

        Las colecciones sin metadatos (legadas) no se bloquean aquí: se
        registran y la migración sigue requiriendo autorización.
        """
        from sqlalchemy import text

        async with self.async_engine.connect() as connection:
            row = (
                await connection.execute(
                    text(
                        "SELECT cmetadata FROM langchain_pg_collection "
                        "WHERE name = :name"
                    ),
                    {"name": self.vector_store.collection_name},
                )
            ).first()
        metadata = (row[0] if row else None) or {}
        declared_model = metadata.get("embedding_model")
        declared_dim = metadata.get("embedding_dimension")
        expected_model = getattr(self.embedder, "model_id", settings.effective_embedding_model)
        expected_dim = getattr(self.embedder, "dimension", settings.effective_embedding_dimension)
        if declared_model and declared_model != expected_model:
            raise IndexIncompatibilityError(
                "La colección usa otro modelo de embeddings "
                f"({declared_model!r} != {expected_model!r}); reconstruya el índice "
                "en una colección nueva."
            )
        if declared_dim is not None and int(declared_dim) != int(expected_dim):
            raise IndexIncompatibilityError(
                "La colección usa otra dimensión de embeddings "
                f"({declared_dim}); reconstruya el índice."
            )

    async def close(self) -> None:
        await self.async_engine.dispose()