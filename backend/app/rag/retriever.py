import logging
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from langchain_ollama import OllamaEmbeddings
from langchain_postgres import PGVector
from pydantic import BaseModel, ValidationError, field_validator, model_validator
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine

load_dotenv()
logger = logging.getLogger(__name__)

REQUIRED_METADATA_KEYS = ("source", "title")


class RetrievalError(Exception):
    """Error lanzado cuando falla la vectorización o la consulta a PostgreSQL."""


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
        missing = [
            key
            for key in REQUIRED_METADATA_KEYS
            if not str(self.metadata.get(key, "")).strip()
        ]
        if missing:
            raise ValueError(f"Faltan metadatos obligatorios: {', '.join(missing)}")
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

    @abstractmethod
    async def close(self) -> None:
        pass


class PostgresRetriever(DocumentRetriever):
    def __init__(
        self,
        connection_string: Optional[str] = None,
        collection_name: Optional[str] = None,
        ollama_base_url: Optional[str] = None,
        embedding_model: Optional[str] = None,
    ):
        if connection_string is None:
            password = os.getenv("POSTGRES_PASSWORD")
            if not password:
                raise ValueError("Falta configurar POSTGRES_PASSWORD en .env")
            connection_string = URL.create(
                drivername="postgresql+psycopg_async",
                username=os.getenv("POSTGRES_USER", "postgres"),
                password=password,
                host=os.getenv("POSTGRES_HOST", "localhost"),
                port=int(os.getenv("POSTGRES_PORT", "5432")),
                database=os.getenv("POSTGRES_DB", "rag_db"),
            ).render_as_string(hide_password=False)

        self.embedder = OllamaEmbeddings(
            model=embedding_model or os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text"),
            base_url=ollama_base_url or os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        )
        self.async_engine = create_async_engine(connection_string)
        self.vector_store = PGVector(
            embeddings=self.embedder,
            collection_name=collection_name or os.getenv("PG_VECTOR_COLLECTION", "tutor_c"),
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
                logger.error("Fragmento con metadatos inválidos en PostgreSQL: %s", str(metadata))
                raise InvalidChunkMetadataError(
                    "El fragmento recuperado no cumple con los metadatos obligatorios."
                ) from exc

            chunks_recuperados.append(chunk)

        chunks_recuperados.sort(key=lambda x: x.score, reverse=True)
        return chunks_recuperados

    async def close(self) -> None:
        await self.async_engine.dispose()