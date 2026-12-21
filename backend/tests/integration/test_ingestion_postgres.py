"""Pruebas de integración de la ingesta contra PostgreSQL + pgvector reales.

Requieren ``TEST_POSTGRES_URL`` apuntando a una base aislada con la extensión
``vector`` instalada, por ejemplo:

    TEST_POSTGRES_URL=postgresql+psycopg://postgres@127.0.0.1:55433/rag_test \
        uv run pytest -m integration backend/tests/integration

Cada prueba usa una colección única y la elimina al final; nunca borra la
colección de producción ``tutor_c``.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any, Optional

import httpx
import pytest
from langchain_core.embeddings import Embeddings
from sqlalchemy import text

from app.ingestion.chunking import chunking_configuration
from app.ingestion.hashing import sha256_file
from app.ingestion.index import (
    IndexCompatibilityError,
    PostgresVectorIndex,
    compute_index_version,
)
from app.ingestion.manifest import load_manifest
from app.ingestion.models import CorpusManifest, DocumentManifestEntry
from app.ingestion.pipeline import PIPELINE_VERSION, IngestionPipeline

TEST_POSTGRES_URL = os.getenv("TEST_POSTGRES_URL")
TEST_POSTGRES_REAL_URL = os.getenv("TEST_POSTGRES_REAL_URL")
ROOT_DIR = Path(__file__).resolve().parents[3]
DEMO_MANIFEST = ROOT_DIR / "data" / "manifests" / "corpus.demo.json"
DEMO_DATA_DIR = ROOT_DIR / "data"

requires_postgres = pytest.mark.skipif(
    not TEST_POSTGRES_URL,
    reason="TEST_POSTGRES_URL no está definida; integración PostgreSQL omitida.",
)


class DeterministicEmbeddings(Embeddings):
    """Embedding local determinista: no llama a Ollama ni a ningún proveedor."""

    def __init__(self, dimension: int = 8) -> None:
        self.dimension = dimension

    def _vector(self, text_value: str) -> list[float]:
        base = sum(ord(char) for char in text_value)
        return [round(((base + position) % 97) / 97, 6) for position in range(self.dimension)]

    def embed_documents(self, texts_value: list[str]) -> list[list[float]]:
        return [self._vector(item) for item in texts_value]

    def embed_query(self, text_value: str) -> list[float]:
        return self._vector(text_value)


def _collection(prefix: str = "itest") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def _available_embedding_model() -> str:
    """Devuelve el modelo si Ollama está disponible; si no, omite la prueba."""

    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    model = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")
    try:
        response = httpx.get(f"{base_url}/api/tags", timeout=3)
        response.raise_for_status()
        models = {item["name"] for item in response.json().get("models", [])}
    except Exception as exc:  # noqa: BLE001 - es una prueba opt-in
        pytest.skip(f"Ollama no disponible: {exc}")
    if model not in models and f"{model}:latest" not in models:
        pytest.skip(f"El modelo de embeddings {model!r} no está descargado en Ollama.")
    return model


def _make_index(
    collection: str,
    *,
    embedding_model: str = "fake-embed",
    dimension: int = 8,
) -> PostgresVectorIndex:
    assert TEST_POSTGRES_URL is not None
    return PostgresVectorIndex(
        connection=TEST_POSTGRES_URL,
        collection_name=collection,
        embedding_function=DeterministicEmbeddings(dimension),
        embedding_model=embedding_model,
        embedding_dimension=dimension,
        chunking_configuration=chunking_configuration(),
        pipeline_version=PIPELINE_VERSION,
    )


def _entry(data_dir: Path, name: str, **overrides: Any) -> DocumentManifestEntry:
    payload: dict[str, Any] = {
        "document_id": Path(name).stem,
        "title": Path(name).stem.title(),
        "relative_path": name,
        "document_hash": sha256_file(data_dir / name),
        "file_type": "text",
        "review_status": "approved",
        "license": "CC0-1.0",
        "source_url": f"https://example.test/{name}",
    }
    payload.update(overrides)
    return DocumentManifestEntry(**payload)


def _pipeline(
    data_dir: Path,
    index: PostgresVectorIndex,
    entries: list[DocumentManifestEntry],
    *,
    corpus_version: str = "itest-1",
    prune_removed: bool = False,
) -> IngestionPipeline:
    return IngestionPipeline(
        manifest=CorpusManifest(corpus_version=corpus_version, documents=entries),
        data_dir=data_dir,
        index=index,
        prune_removed=prune_removed,
    )


def _cleanup(index: PostgresVectorIndex) -> None:
    try:
        if index.collection_exists():
            index.delete_collection()
    finally:
        index.close()


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    directory = tmp_path / "data"
    directory.mkdir()
    (directory / "punteros.txt").write_text(
        "Un puntero almacena una dirección. Se inicializa antes de usarse. " * 30,
        encoding="utf-8",
    )
    (directory / "malloc.txt").write_text(
        "malloc reserva memoria en el heap y free la libera. " * 20,
        encoding="utf-8",
    )
    return directory


@pytest.mark.integration
@requires_postgres
def test_ingesta_repetida_contra_postgres(corpus: Path) -> None:
    collection = _collection()
    index = _make_index(collection)
    try:
        entries = [_entry(corpus, "punteros.txt"), _entry(corpus, "malloc.txt")]
        first = _pipeline(corpus, index, entries).run()
        after_first = index.count()
        second = _pipeline(corpus, index, entries).run()
        after_second = index.count()

        print(
            f"\n[PG] primera: {first.chunks_upserted} upserts, {after_first} filas, "
            f"{first.duration_seconds}s; segunda: {second.chunks_upserted} upserts, "
            f"{after_second} filas, {second.duration_seconds}s"
        )
        assert after_first > 0
        assert after_second == after_first
        assert second.records_before == second.records_after == after_first
        assert second.documents_updated == 0

        with index.engine.connect() as connection:
            rows = connection.execute(
                text(
                    """
                    SELECT e.id, e.cmetadata
                    FROM langchain_pg_embedding e
                    JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                    WHERE c.name = :collection
                    """
                ),
                {"collection": collection},
            ).all()
        assert len(rows) == after_first
        required = {
            "chunk_id",
            "document_id",
            "document_hash",
            "chunk_index",
            "content_hash",
            "embedding_model",
            "embedding_dimension",
            "chunking_configuration",
            "ingestion_timestamp",
        }
        for row_id, metadata in rows:
            assert required <= set(metadata)
            # El ID físico añade la versión de índice; el lógico vive en metadatos.
            assert row_id.endswith(f":{metadata['chunk_id']}")
    finally:
        _cleanup(index)


@pytest.mark.integration
@requires_postgres
def test_actualizacion_y_eliminacion_contra_postgres(corpus: Path) -> None:
    collection = _collection()
    index = _make_index(collection)
    try:
        both = [_entry(corpus, "punteros.txt"), _entry(corpus, "malloc.txt")]
        _pipeline(corpus, index, both).run()
        punteros_before = len(index.existing_state("punteros"))
        malloc_before = len(index.existing_state("malloc"))
        assert punteros_before > 1 and malloc_before > 0

        (corpus / "punteros.txt").write_text("Punteros: solo un párrafo breve.", encoding="utf-8")
        updated = _pipeline(
            corpus, index, [_entry(corpus, "punteros.txt"), _entry(corpus, "malloc.txt")]
        ).run()
        assert updated.documents_updated == 1
        assert len(index.existing_state("punteros")) == 1
        assert len(index.existing_state("malloc")) == malloc_before

        without_prune = _pipeline(corpus, index, [_entry(corpus, "punteros.txt")]).run()
        assert without_prune.chunks_deleted == 0
        assert index.existing_state("malloc")

        with_prune = _pipeline(
            corpus,
            index,
            [_entry(corpus, "punteros.txt")],
            prune_removed=True,
        ).run()
        print(f"\n[PG] prune eliminó {with_prune.chunks_deleted} chunks")
        assert index.existing_state("malloc") == {}
        assert index.count() == len(index.existing_state("punteros"))
    finally:
        _cleanup(index)


@pytest.mark.integration
@requires_postgres
def test_embeddings_incompatibles_son_rechazados(corpus: Path) -> None:
    collection = _collection()
    index = _make_index(collection)
    try:
        entries = [_entry(corpus, "punteros.txt")]
        _pipeline(corpus, index, entries).run()
        before = index.count()

        incompatible_model = _make_index(collection, embedding_model="otro-modelo")
        try:
            with pytest.raises(IndexCompatibilityError):
                _pipeline(corpus, incompatible_model, entries).run()
        finally:
            incompatible_model.close()

        incompatible_dimension = _make_index(collection, dimension=16)
        try:
            with pytest.raises(IndexCompatibilityError):
                _pipeline(corpus, incompatible_dimension, entries).run()
        finally:
            incompatible_dimension.close()

        assert index.count() == before
    finally:
        _cleanup(index)


@pytest.mark.integration
@requires_postgres
def test_rebuild_usa_coleccion_nueva_sin_borrar_la_original(corpus: Path) -> None:
    original = _collection("itest_original")
    index = _make_index(original)
    rebuilt: Optional[PostgresVectorIndex] = None
    try:
        entries = [_entry(corpus, "punteros.txt")]
        _pipeline(corpus, index, entries, corpus_version="v1").run()
        original_count = index.count()

        version = compute_index_version(
            corpus_version="v2",
            chunking_configuration=chunking_configuration(),
            embedding_model="fake-embed",
            embedding_dimension=8,
            pipeline_version=PIPELINE_VERSION,
        )
        rebuilt = _make_index(f"{original}__{version}")
        _pipeline(corpus, rebuilt, entries, corpus_version="v2").run()

        assert index.collection_exists()
        assert index.count() == original_count
        assert rebuilt.count() == original_count
    finally:
        _cleanup(index)
        if rebuilt is not None:
            _cleanup(rebuilt)


@pytest.mark.integration
@requires_postgres
def test_corpus_demo_completo_con_embeddings_de_prueba() -> None:
    """Ingiere el corpus real de demostración con embeddings deterministas.

    No usa nomic-embed-text (no disponible); valida el camino de datos completo
    sobre documentos reales: carga, chunking, metadatos, upsert y borrado.
    """

    if not DEMO_MANIFEST.exists():
        pytest.skip("No existe data/manifests/corpus.demo.json.")
    manifest = load_manifest(DEMO_MANIFEST)
    missing = [
        entry.relative_path
        for entry in manifest.active_documents()
        if entry.relative_path and not (DEMO_DATA_DIR / entry.relative_path).exists()
    ]
    if missing:
        pytest.skip(f"Faltan documentos del corpus demo: {missing}. Ejecuta fetch_demo_corpus.py.")

    collection = _collection("itest_demo")
    index = _make_index(collection)
    try:
        pipeline = IngestionPipeline(
            manifest=manifest,
            data_dir=DEMO_DATA_DIR,
            index=index,
        )
        first = pipeline.run()
        after_first = index.count()
        second = pipeline.run()
        after_second = index.count()

        print(
            f"\n[PG demo] documentos={first.documents_processed} "
            f"chunks={first.chunks_generated} filas={after_first} "
            f"segunda={after_second} duración={first.duration_seconds}s"
        )
        assert first.documents_failed == 0
        assert first.documents_processed == len(manifest.active_documents())
        assert first.chunks_generated > 0
        assert after_first == first.chunks_generated
        assert after_second == after_first
        assert second.documents_updated == 0
    finally:
        _cleanup(index)


@pytest.mark.ollama
def test_embeddings_reales_con_ollama() -> None:
    """Se ejecuta solo si Ollama y el modelo de embeddings están disponibles."""

    model = _available_embedding_model()
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    expected_dimension = int(os.getenv("OLLAMA_EMBEDDING_DIMENSION", "768"))

    from langchain_ollama import OllamaEmbeddings

    embedder = OllamaEmbeddings(model=model, base_url=base_url)
    vector = embedder.embed_query("¿Qué es un puntero en C?")
    assert len(vector) == expected_dimension


@pytest.mark.ollama
@pytest.mark.skipif(
    not TEST_POSTGRES_REAL_URL,
    reason="TEST_POSTGRES_REAL_URL no está definida (base aislada para 768 dimensiones).",
)
def test_ingesta_idempotente_con_embeddings_reales(tmp_path: Path) -> None:
    """Ingesta real: Ollama nomic-embed-text + PostgreSQL/pgvector de 768 dimensiones."""

    assert TEST_POSTGRES_REAL_URL is not None
    model = _available_embedding_model()
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")

    from langchain_ollama import OllamaEmbeddings

    embedder = OllamaEmbeddings(model=model, base_url=base_url)
    dimension = len(embedder.embed_query("sonda de dimensión"))

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    document = data_dir / "punteros.txt"
    document.write_text(
        "Un puntero almacena la dirección de memoria de otro objeto. "
        "malloc reserva memoria dinámica y free la libera. " * 20,
        encoding="utf-8",
    )
    entry = DocumentManifestEntry(
        document_id="real-embedding-doc",
        title="Punteros y memoria",
        relative_path="punteros.txt",
        document_hash=sha256_file(document),
        file_type="text",
        review_status="approved",
        license="CC0-1.0",
        source_url="https://example.test/punteros",
    )

    collection = _collection("itest_real")
    index = PostgresVectorIndex(
        connection=TEST_POSTGRES_REAL_URL,
        collection_name=collection,
        embedding_function=embedder,
        embedding_model=model,
        embedding_dimension=dimension,
        chunking_configuration=chunking_configuration(),
        pipeline_version=PIPELINE_VERSION,
    )
    try:
        pipeline = IngestionPipeline(
            manifest=CorpusManifest(corpus_version="real-embed-1", documents=[entry]),
            data_dir=data_dir,
            index=index,
        )
        first = pipeline.run()
        after_first = index.count()
        second = pipeline.run()
        after_second = index.count()

        print(
            f"\n[PG real] dimension={dimension} chunks={first.chunks_generated} "
            f"filas={after_first} segunda={after_second} duración={first.duration_seconds}s"
        )
        assert first.documents_failed == 0
        assert first.chunks_generated > 0
        assert after_first == first.chunks_generated
        assert after_second == after_first
        assert second.documents_updated == 0

        with index.engine.connect() as connection:
            dimensions = connection.execute(
                text(
                    """
                    SELECT DISTINCT vector_dims(e.embedding)
                    FROM langchain_pg_embedding e
                    JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                    WHERE c.name = :collection
                    """
                ),
                {"collection": collection},
            ).scalars().all()
        assert dimensions == [dimension]

        results = index.vector_store.similarity_search("memoria dinámica malloc free", k=2)
        assert results
        assert any("malloc" in item.page_content or "memoria" in item.page_content for item in results)
    finally:
        _cleanup(index)
