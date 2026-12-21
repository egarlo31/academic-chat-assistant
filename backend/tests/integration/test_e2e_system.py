"""E2E del sistema: HTTP -> híbrido -> PostgreSQL/pgvector -> Ollama -> respuesta.

El proveedor LLM es un doble (sin llamadas externas facturables); la ingesta,
los embeddings, la recuperación híbrida y el contrato HTTP/citas son reales.
Requiere TEST_POSTGRES_REAL_URL y Ollama con nomic-embed-text.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest
from conftest import FakeLLMProvider
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_ollama import OllamaEmbeddings

from app.application.chat_service import ChatService
from app.ingestion.chunking import chunking_configuration
from app.ingestion.hashing import sha256_file
from app.ingestion.index import PostgresVectorIndex
from app.ingestion.models import CorpusManifest, DocumentManifestEntry
from app.ingestion.pipeline import PIPELINE_VERSION, IngestionPipeline
from app.rag.hybrid import HybridRetriever
from app.rag.retriever import PostgresRetriever
from app.routes.chat import router

REAL_URL = os.getenv("TEST_POSTGRES_REAL_URL")


def _async_url(sync_url: str) -> str:
    return sync_url.replace("postgresql+psycopg://", "postgresql+psycopg_async://", 1)


@pytest.mark.ollama
@pytest.mark.skipif(
    not REAL_URL,
    reason="TEST_POSTGRES_REAL_URL no definida; E2E con embeddings reales omitido.",
)
def test_e2e_chat_con_hibrido_pgvector_y_ollama(tmp_path: Path) -> None:
    assert REAL_URL is not None
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    model = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")
    embedder = OllamaEmbeddings(model=model, base_url=base_url)
    dimension = len(embedder.embed_query("sonda"))

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    document = data_dir / "memoria.txt"
    document.write_text(
        "malloc reserva memoria dinámica en el heap y devuelve un puntero. "
        "free libera esa memoria. Si no se libera hay fuga de memoria. " * 30,
        encoding="utf-8",
    )
    entry = DocumentManifestEntry(
        document_id="e2e-memoria-doc",
        title="Memoria dinámica en C",
        relative_path="memoria.txt",
        document_hash=sha256_file(document),
        file_type="text",
        review_status="approved",
        license="CC0-1.0",
        source_url="https://example.test/memoria",
    )
    collection = f"e2e_{uuid.uuid4().hex[:10]}"
    index = PostgresVectorIndex(
        connection=REAL_URL,
        collection_name=collection,
        embedding_function=embedder,
        embedding_model=model,
        embedding_dimension=dimension,
        chunking_configuration=chunking_configuration(),
        pipeline_version=PIPELINE_VERSION,
    )
    retriever = None
    try:
        IngestionPipeline(
            manifest=CorpusManifest(corpus_version="e2e-1", documents=[entry]),
            data_dir=data_dir,
            index=index,
        ).run()
        index.close()

        dense = PostgresRetriever(
            connection_string=_async_url(REAL_URL),
            collection_name=collection,
            ollama_base_url=base_url,
            embedding_model=model,
        )
        retriever = HybridRetriever(dense, pool=10, rrf_k=10)
        llm = FakeLLMProvider(answer="Se libera con free [1].")
        app = FastAPI()
        app.include_router(router)
        app.state.chat_service = ChatService(llm, retriever)
        client = TestClient(app)

        response = client.post(
            "/api/v1/chat",
            json={
                "message": "¿Cómo libero la memoria de malloc?",
                "history": [{"role": "user", "content": "¿Qué es malloc?"}],
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert "[1]" in body["answer"]
        assert body["sources"], "el híbrido debe recuperar el documento de memoria"
        assert body["citations"] and body["citations"][0]["n"] == 1
        assert body["citations"][0]["chunk_id"]
    finally:
        if retriever is not None:
            import asyncio

            asyncio.run(retriever.close())
        try:
            if index.collection_exists():
                index.delete_collection()
        except Exception:  # noqa: BLE001 - limpieza best-effort del test
            pass
        index.close()
