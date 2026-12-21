import importlib
import importlib.util
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from langchain_core.documents import Document

from app.ingestion.hashing import sha256_file
from app.rag.exceptions import RetrievalError
from app.rag.retriever import InvalidChunkMetadataError, PostgresRetriever

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _build_mocked_retriever() -> PostgresRetriever:
    with (
        patch("app.rag.retriever.build_embedding_provider"),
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
    ingesta = importlib.import_module("scripts.ingesta")
    assert callable(ingesta.main)
    assert callable(ingesta.build_draft_manifest)

    archivo = tmp_path / "manual" / "punteros.txt"
    archivo.parent.mkdir(parents=True)
    archivo.write_text("Un puntero almacena una dirección de memoria.", encoding="utf-8")

    manifest = ingesta.build_draft_manifest(tmp_path, corpus_version="test")
    assert len(manifest.documents) == 1
    entry = manifest.documents[0]
    assert entry.relative_path == "manual/punteros.txt"
    assert entry.review_status == "pending"
    assert entry.document_hash == sha256_file(archivo)
    assert entry.file_type == "text"


def test_prueba_servicio_importa_correctamente():
    script_path = BACKEND_DIR / "scripts" / "prueba_servicio.py"
    assert script_path.exists(), f"No se encontró {script_path}"

    spec = importlib.util.spec_from_file_location("prueba_servicio", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.PostgresRetriever is PostgresRetriever