import importlib
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.documents import Document

from app.rag.exceptions import RetrievalError
from app.rag.retriever import InvalidChunkMetadataError, PostgresRetriever

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _build_mocked_retriever() -> PostgresRetriever:
    with (
        patch("app.rag.retriever.OllamaEmbeddings"),
        patch("app.rag.retriever.create_async_engine"),
        patch("app.rag.retriever.PGVector"),
    ):
        return PostgresRetriever(
            connection_string="postgresql+psycopg_async://user:pass@localhost:5432/test_db",
            collection_name="test_collection",
        )


async def test_retrieve_orden_descendente_por_score():
    retriever = _build_mocked_retriever()
    docs_y_distancias = [
        (
            Document(
                page_content="Fragmento 1",
                metadata={"chunk_id": "1", "title": "Doc 1", "source": "doc1.pdf"},
            ),
            0.45,
        ),
        (
            Document(
                page_content="Fragmento 2",
                metadata={"chunk_id": "2", "title": "Doc 2", "source": "doc2.pdf"},
            ),
            0.12,
        ),
        (
            Document(
                page_content="Fragmento 3",
                metadata={"chunk_id": "3", "title": "Doc 3", "source": "doc3.pdf"},
            ),
            0.30,
        ),
    ]
    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        return_value=docs_y_distancias
    )

    resultados = await retriever.retrieve("punteros en C", limit=3)

    assert [r.score for r in resultados] == [0.88, 0.7, 0.55]
    assert [r.chunk_id for r in resultados] == ["2", "3", "1"]


async def test_resultado_vacio_legitimo_vs_error_de_retrieval():
    retriever = _build_mocked_retriever()

    retriever.vector_store.asimilarity_search_with_score = AsyncMock(return_value=[])
    assert await retriever.retrieve("tema inexistente") == []

    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        return_value=[
            (
                Document(
                    page_content="Bajo score",
                    metadata={"chunk_id": "10", "title": "Doc", "source": "doc.pdf"},
                ),
                0.70,
            )
        ]
    )
    assert await retriever.retrieve("consulta", min_score=0.50) == []

    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        side_effect=RuntimeError("Connection refused")
    )
    with pytest.raises(RetrievalError):
        await retriever.retrieve("punteros")


async def test_error_del_retriever_real_es_el_que_captura_la_ruta():
    from app.rag.exceptions import RetrievalError as ErrorDeLaRuta

    retriever = _build_mocked_retriever()
    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        side_effect=RuntimeError("Connection refused")
    )

    with pytest.raises(ErrorDeLaRuta):
        await retriever.retrieve("punteros")


async def test_metadatos_obligatorios():
    retriever = _build_mocked_retriever()
    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        return_value=[
            (
                Document(
                    page_content="Contenido sin fuente",
                    metadata={"chunk_id": "99", "title": "Sin fuente"},
                ),
                0.10,
            )
        ]
    )

    with pytest.raises(InvalidChunkMetadataError):
        await retriever.retrieve("punteros")


def test_ingesta_importable_sin_ejecutar(tmp_path):
    with (
        patch("langchain_community.document_loaders.DirectoryLoader") as mock_loader,
        patch("langchain_postgres.PGVector") as mock_pgvector,
    ):
        ingesta = importlib.import_module("scripts.ingesta")
        assert callable(ingesta.main)
        assert callable(ingesta.run_ingestion)
        assert mock_loader.call_count == 0
        assert mock_pgvector.call_count == 0

        archivo = tmp_path / "manual" / "punteros.pdf"
        archivo.parent.mkdir(parents=True)
        docs = [
            Document(page_content="Texto 1", metadata={"source": str(archivo), "page": 1}),
            Document(page_content="Texto 2", metadata={"source": str(archivo), "page": 1}),
        ]
        normalizados = ingesta.normalize_chunks_metadata(docs, tmp_path)
        assert normalizados[0].metadata["source"] == "manual/punteros.pdf"
        assert normalizados[0].metadata["title"] == "punteros"
        assert normalizados[0].metadata["chunk_id"] == "manual/punteros.pdf:p1:c1"
        assert normalizados[1].metadata["chunk_id"] == "manual/punteros.pdf:p1:c2"


def test_prueba_servicio_importa_correctamente():
    script_path = BACKEND_DIR / "scripts" / "prueba_servicio.py"
    assert script_path.exists(), f"No se encontró {script_path}"

    spec = importlib.util.spec_from_file_location("prueba_servicio", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.PostgresRetriever is PostgresRetriever