"""Integración PG real aislada: ingesta idempotente + lock (REM-078/079).

Requiere TEST_POSTGRES_URL (sync, p. ej. CI con servicio pgvector).
Usa una colección efímera con nombre único y la elimina al final.
Sin Ollama: embeddings deterministas falsos por hash del texto.
"""

from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

URL = os.environ.get("TEST_POSTGRES_URL")


def _fake_embeddings(dim: int = 8):
    from langchain_core.embeddings import Embeddings

    class Fake(Embeddings):
        def _vec(self, text: str) -> list[float]:
            digest = hashlib.sha256(text.encode()).digest()
            return [digest[i % len(digest)] / 255.0 for i in range(dim)]

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return [self._vec(t) for t in texts]

        def embed_query(self, text: str) -> list[float]:
            return self._vec(text)

    return Fake()


@pytest.fixture
def pg_url() -> str:
    if not URL:
        pytest.skip("TEST_POSTGRES_URL no definido (integración aislada opt-in)")
    return URL


def test_ingesta_pg_idempotente_y_lock(pg_url: str, tmp_path: Path):
    from sqlalchemy import create_engine, text

    from app.ingestion.index import IndexCompatibilityError, PostgresVectorIndex
    from app.ingestion.manifest import load_manifest
    from app.ingestion.pipeline import IngestionPipeline

    collection = f"test_contract_{uuid.uuid4().hex[:8]}"
    data_dir = tmp_path / "data"
    (data_dir).mkdir(parents=True)
    (data_dir / "doc.txt").write_text(
        "Los punteros almacenan direcciones de memoria. " * 12, encoding="utf-8"
    )
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        '{"corpus_version":"contract-1","documents":[{"document_id":"doc",'
        '"title":"Doc","relative_path":"doc.txt","file_type":"text",'
        '"review_status":"approved","license":"CC0-1.0",'
        '"source_url":"https://example.test/doc"}],'
        '"description":"isolation test"}',
        encoding="utf-8",
    )
    manifest = load_manifest(manifest_path)
    embedder = _fake_embeddings()

    def make_index() -> PostgresVectorIndex:
        return PostgresVectorIndex(
            connection=pg_url,
            collection_name=collection,
            embedding_function=embedder,
            embedding_model="fake-embed",
            embedding_dimension=8,
            chunking_configuration="recursive-character|size=1000|overlap=200|version=1",
            pipeline_version="test",
        )

    try:
        index = make_index()
        pipeline = IngestionPipeline(
            manifest=manifest,
            data_dir=data_dir,
            index=index,  # type: ignore[arg-type]
            index_manifest_path=tmp_path / "index.json",
        )
        first = pipeline.run()
        assert first.documents_failed == 0
        assert first.chunks_upserted > 0

        # Segunda pasada sin cambios: cero escrituras (REM-078).
        second = pipeline.run()
        assert second.chunks_upserted == 0
        index.close()

        # Lock de ingesta concurrente (REM-079): una segunda instancia
        # sobre la misma colección debe ser rechazada mientras la primera
        # retiene el lock dentro de ensure_ready.
        held = make_index()
        held._acquire_ingest_lock()
        try:
            contender = make_index()
            with pytest.raises(IndexCompatibilityError):
                contender._acquire_ingest_lock()
            contender.close()
        finally:
            held.close()
    finally:
        engine = create_engine(pg_url, future=True)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM langchain_pg_embedding WHERE collection_id IN "
                    "(SELECT uuid FROM langchain_pg_collection WHERE name = :n)"
                ),
                {"n": collection},
            )
            connection.execute(
                text("DELETE FROM langchain_pg_collection WHERE name = :n"), {"n": collection}
            )
        engine.dispose()
