import logging
import os
from abc import ABC, abstractmethod
from typing import List, Optional

from dotenv import load_dotenv
from langchain_ollama import OllamaEmbeddings
from langchain_postgres import PGVector
from pydantic import BaseModel
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine

load_dotenv()
logger = logging.getLogger(__name__)


class RetrievalError(Exception):
    """Error lanzado cuando falla la vectorización o la consulta a PostgreSQL."""


class RetrievedChunk(BaseModel):
    chunk_id: Optional[str] = None
    text: str
    score: float
    title: Optional[str] = None
    source_url: Optional[str] = None
    metadata: dict


class DocumentRetriever(ABC):
    @abstractmethod
    async def retrieve(self, query: str, limit: int = 3) -> List[RetrievedChunk]:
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

    async def retrieve(self, query: str, limit: int = 3) -> List[RetrievedChunk]:
        try:
            resultados = await self.vector_store.asimilarity_search_with_score(
                query, k=limit
            )
        except Exception as exc:
            logger.exception("Fallo en la recuperación documental (Ollama/PostgreSQL)")
            raise RetrievalError(
                "No se pudo completar la búsqueda en la base documental."
            ) from exc

        chunks_recuperados: List[RetrievedChunk] = []
        for doc, distancia in resultados:
            score_similitud = 1.0 - distancia
            chunk = RetrievedChunk(
                chunk_id=doc.metadata.get("chunk_id"),
                text=doc.page_content,
                score=round(score_similitud, 4),
                title=doc.metadata.get("title"),
                source_url=doc.metadata.get("source"),
                metadata=doc.metadata,
            )
            chunks_recuperados.append(chunk)

        chunks_recuperados.sort(key=lambda x: x.score, reverse=True)
        return chunks_recuperados

    async def close(self) -> None:
        await self.async_engine.dispose()