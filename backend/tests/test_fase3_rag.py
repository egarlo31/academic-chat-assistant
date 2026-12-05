import importlib
import importlib.util
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.documents import Document

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.rag.retriever import (
    DocumentRetriever,
    InvalidChunkMetadataError,
    PostgresRetriever,
    RetrievalError,
)


def _build_mocked_retriever() -> PostgresRetriever:
    with (
        patch("app.rag.retriever.OllamaEmbeddings"),
        patch("app.rag.retriever.create_async_engine"),
        patch("app.rag.retriever.PGVector"),
    ):
        retriever = PostgresRetriever(
            connection_string="postgresql+psycopg_async://user:pass@localhost:5432/rag_db"
        )
    retriever.vector_store = MagicMock()
    retriever.async_engine = AsyncMock()
    return retriever


@pytest.mark.asyncio
async def test_retrieve_orden_descendente_por_score():
    retriever = _build_mocked_retriever()
    assert isinstance(retriever, DocumentRetriever)

    docs_con_distancia = [
        (
            Document(
                page_content="Chunk bajo",
                metadata={"chunk_id": "1", "title": "Doc 1", "source": "data/a.pdf"},
            ),
            0.45,  # score = 0.55
        ),
        (
            Document(
                page_content="Chunk alto",
                metadata={"chunk_id": "2", "title": "Doc 2", "source": "data/b.pdf"},
            ),
            0.12,  # score = 0.88
        ),
        (
            Document(
                page_content="Chunk medio",
                metadata={"chunk_id": "3", "title": "Doc 3", "source": "data/c.pdf"},
            ),
            0.30,  # score = 0.70
        ),
    ]
    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        return_value=docs_con_distancia
    )

    chunks = await retriever.retrieve("punteros en C", limit=3)

    assert [c.score for c in chunks] == [0.88, 0.7, 0.55]
    assert [c.chunk_id for c in chunks] == ["2", "3", "1"]


@pytest.mark.asyncio
async def test_resultado_vacio_legitimo_vs_error_de_retrieval():
    retriever = _build_mocked_retriever()

    # 1. Vacío legítimo desde la base vectorial
    retriever.vector_store.asimilarity_search_with_score = AsyncMock(return_value=[])
    assert await retriever.retrieve("consulta sin resultados") == []

    # 2. Vacío legítimo por umbral min_score
    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        return_value=[
            (
                Document(
                    page_content="Poco relevante",
                    metadata={"chunk_id": "1", "title": "Doc", "source": "data/a.pdf"},
                ),
                0.70,  # score = 0.30
            )
        ]
    )
    assert await retriever.retrieve("consulta", min_score=0.50) == []

    # 3. Error de infraestructura -> RetrievalError tipado
    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        side_effect=RuntimeError("Connection refused")
    )
    with pytest.raises(RetrievalError):
        await retriever.retrieve("consulta con fallo")


@pytest.mark.asyncio
async def test_metadatos_obligatorios():
    retriever = _build_mocked_retriever()

    # Falta 'source' en metadata -> debe fallar con InvalidChunkMetadataError (RetrievalError)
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


def test_ingesta_importable_sin_ejecutar():
    with (
        patch("langchain_community.document_loaders.DirectoryLoader") as mock_loader,
        patch("langchain_postgres.PGVector") as mock_pgvector,
    ):
        sys.modules.pop("scripts.ingesta", None)
        module = importlib.import_module("scripts.ingesta")

        assert callable(module.main)
        assert callable(module.run_ingestion)
        mock_loader.assert_not_called()
        mock_pgvector.assert_not_called()


def test_prueba_servicio_importa_correctamente():
    script_path = ROOT_DIR / "prueba_servicio.py"
    spec = importlib.util.spec_from_file_location("prueba_servicio", script_path)
    assert spec is not None and spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.PostgresRetriever is PostgresRetriever
    assert callable(module.simular_peticion_backend)
    
async def test_error_del_retriever_real_es_el_que_captura_la_ruta():
    from app.rag.exceptions import RetrievalError as ErrorDeLaRuta

    retriever = _build_mocked_retriever()
    retriever.vector_store.asimilarity_search_with_score = AsyncMock(
        side_effect=RuntimeError("Connection refused")
    )

    with pytest.raises(ErrorDeLaRuta):
        await retriever.retrieve("punteros")