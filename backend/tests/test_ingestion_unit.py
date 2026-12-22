"""Pruebas unitarias del pipeline de ingesta (sin base de datos).

El índice falso reproduce la semántica verificada experimentalmente en
pgvector 1.0.0: upsert por ID y borrado por ID. La persistencia real se cubre
en ``backend/tests/integration/test_ingestion_postgres.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import pytest

from app.ingestion.chunking import (
    build_chunk_drafts,
    chunk_id_for,
    chunking_configuration,
)
from app.ingestion.hashing import sha256_file
from app.ingestion.index import compute_index_version
from app.ingestion.loader import DocumentLoadError, load_document
from app.ingestion.manifest import (
    ManifestError,
    load_manifest,
    resolve_document_path,
    save_manifest,
)
from app.ingestion.models import (
    ChunkMetadata,
    ChunkRecord,
    CorpusManifest,
    DocumentManifestEntry,
    IndexManifest,
)
from app.ingestion.pipeline import PIPELINE_VERSION, IngestionPipeline


class FakeIndex:
    """Doble fiel del contrato del índice."""

    collection_name = "test_collection"
    embedding_model = "fake-embed"
    embedding_dimension = 8

    def __init__(self) -> None:
        self.rows: dict[str, dict[str, Any]] = {}
        self.ready_manifest: Optional[IndexManifest] = None
        self.deleted: list[str] = []
        self.upserted: list[str] = []
        self.fail_document: Optional[str] = None

    def count(self) -> int:
        return len(self.rows)

    def ensure_ready(self, manifest: IndexManifest) -> None:
        self.ready_manifest = manifest

    def vector_id(self, chunk_id: str) -> str:
        return f"fake:{chunk_id}"

    def existing_state(self, document_id: str) -> dict[str, Optional[str]]:
        return {
            chunk_id: metadata.get("content_hash")
            for chunk_id, metadata in self.rows.items()
            if metadata.get("document_id") == document_id
        }

    def distinct_document_ids(self) -> set[str]:
        return {metadata["document_id"] for metadata in self.rows.values()}

    def upsert(self, records: list[ChunkRecord]) -> int:
        first = records[0].metadata.document_id
        if self.fail_document is not None and first == self.fail_document:
            raise RuntimeError("fallo simulado de indexación")
        for record in records:
            self.rows[self.vector_id(record.metadata.chunk_id)] = record.metadata.model_dump(
                mode="json"
            )
            self.upserted.append(self.vector_id(record.metadata.chunk_id))
        return len(records)

    def delete_ids(self, ids: list[str]) -> int:
        for chunk_id in ids:
            self.rows.pop(chunk_id, None)
            self.deleted.append(chunk_id)
        return len(ids)

    def write_manifest(self, manifest: IndexManifest, path: Path) -> None:
        path.write_text(manifest.model_dump_json(), encoding="utf-8")


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "data"
    directory.mkdir()
    (directory / "punteros.txt").write_text(
        "Un puntero almacena la dirección de memoria de otro objeto. "
        "Se declara con * y se inicializa antes de usarse. " * 20,
        encoding="utf-8",
    )
    (directory / "malloc.txt").write_text(
        "malloc reserva memoria dinámica en el heap y devuelve un puntero. "
        "free libera esa memoria. " * 10,
        encoding="utf-8",
    )
    return directory


def make_entry(
    data_dir: Path,
    relative_path: str,
    document_id: Optional[str] = None,
    **overrides: Any,
) -> DocumentManifestEntry:
    payload: dict[str, Any] = {
        "document_id": document_id or Path(relative_path).stem,
        "title": Path(relative_path).stem.title(),
        "relative_path": relative_path,
        "document_hash": sha256_file(data_dir / relative_path),
        "file_type": "text",
        "review_status": "approved",
        "license": "CC0-1.0",
        "source_url": f"https://example.test/{relative_path}",
        "language_standard": "C11",
    }
    payload.update(overrides)
    return DocumentManifestEntry(**payload)


def make_pipeline(
    data_dir: Path,
    index: FakeIndex,
    documents: list[DocumentManifestEntry],
    *,
    tmp_path: Path,
    prune_removed: bool = False,
    dry_run: bool = False,
) -> IngestionPipeline:
    manifest = CorpusManifest(corpus_version="test-1", documents=documents)
    return IngestionPipeline(
        manifest=manifest,
        data_dir=data_dir,
        index=index,  # type: ignore[arg-type]
        prune_removed=prune_removed,
        dry_run=dry_run,
        index_manifest_path=tmp_path / "index.json",
    )


# --- manifiestos ---------------------------------------------------------


def test_manifest_rechaza_document_id_duplicado(data_dir: Path) -> None:
    entry = make_entry(data_dir, "punteros.txt")
    with pytest.raises(ValueError, match="document_id duplicado"):
        CorpusManifest(corpus_version="v1", documents=[entry, entry.model_copy()])


def test_manifest_rechaza_contenido_duplicado(data_dir: Path) -> None:
    entry = make_entry(data_dir, "punteros.txt")
    copia = entry.model_copy(update={"document_id": "otro"})
    with pytest.raises(ValueError, match="Contenido duplicado"):
        CorpusManifest(corpus_version="v1", documents=[entry, copia])


def test_relative_path_no_escapa_del_directorio(data_dir: Path) -> None:
    with pytest.raises(ValueError, match="no puede salir"):
        DocumentManifestEntry(
            document_id="x", title="X", relative_path="../secreto.txt", review_status="pending"
        )
    entrada = make_entry(data_dir, "punteros.txt")
    with pytest.raises(ManifestError):
        resolve_document_path(entrada.model_copy(update={"relative_path": "../../x"}), data_dir)


def test_manifest_roundtrip(tmp_path: Path, data_dir: Path) -> None:
    manifest = CorpusManifest(
        corpus_version="v1", documents=[make_entry(data_dir, "punteros.txt")]
    )
    path = tmp_path / "corpus.json"
    save_manifest(manifest, path)
    assert load_manifest(path) == manifest


# --- chunking y metadatos -------------------------------------------------


def test_chunk_ids_deterministas(data_dir: Path) -> None:
    loaded = load_document(data_dir / "punteros.txt")
    first = build_chunk_drafts(loaded)
    second = build_chunk_drafts(loaded)

    assert [draft.content_hash for draft in first] == [draft.content_hash for draft in second]
    ids = [chunk_id_for("punteros", draft.chunk_index) for draft in first]
    assert ids == [chunk_id_for("punteros", draft.chunk_index) for draft in second]
    assert len(ids) == len(set(ids))


def test_chunking_configuration_linea_base() -> None:
    assert chunking_configuration() == "recursive-character|size=1000|overlap=200|version=1"
    assert chunking_configuration(section_aware=True) != chunking_configuration()
    assert chunking_configuration(section_aware=True).startswith(chunking_configuration())


def test_loader_section_aware_extrae_secciones(tmp_path: Path) -> None:
    html = tmp_path / "doc.html"
    html.write_text(
        "<html><head><title>Doc</title></head><body>"
        "<h1>Punteros</h1><p>Un puntero almacena una dirección.</p>"
        "<h2>Declaración</h2><p>Se declara con asterisco.</p>"
        "<h1>Memoria</h1><p>malloc reserva memoria.</p>"
        "</body></html>",
        encoding="utf-8",
    )

    loaded = load_document(html, section_aware=True)
    assert [segment.section for segment in loaded.segments] == [
        "Punteros",
        "Punteros > Declaración",
        "Memoria",
    ]
    assert loaded.segments[0].title == "Doc"

    baseline = load_document(html)
    assert len(baseline.segments) == 1
    assert baseline.segments[0].section is None


def test_clean_html_elimina_boilerplate_y_conserva_tecnico(tmp_path: Path) -> None:
    html = tmp_path / "doc.html"
    html.write_text(
        "<html><head><title>Doc</title></head><body>"
        "<nav>MENU DE NAVEGACION</nav>"
        "<header>Cabecera repetida</header>"
        "<main><h1>Punteros</h1>"
        "<p>Un puntero almacena una dirección de memoria.</p>"
        "<pre><code>int *p = &amp;x;</code></pre>"
        "</main>"
        "<footer>Pie de página</footer>"
        "<div class='copyright'>Copyright 2026 FSF. Licencia GFDL.</div>"
        "<script>alert(1)</script>"
        "</body></html>",
        encoding="utf-8",
    )
    original_hash = sha256_file(html)

    from app.ingestion.cleaning import clean_html_text

    cleaned = clean_html_text(html.read_text(encoding="utf-8"))
    assert "Un puntero almacena una dirección de memoria." in cleaned
    assert "int *p = &x;" in cleaned
    for removed in ("MENU DE NAVEGACION", "Cabecera repetida", "Pie de página", "Copyright", "alert(1)"):
        assert removed not in cleaned
    assert sha256_file(html) == original_hash

    loaded = load_document(html, clean_boilerplate=True)
    assert "Un puntero almacena" in loaded.segments[0].text
    assert "MENU DE NAVEGACION" not in loaded.segments[0].text


def test_chunking_configuration_cleaning_distinta() -> None:
    from app.ingestion.cleaning import cleaning_configuration

    cleaning = cleaning_configuration(True)
    assert chunking_configuration(cleaning=cleaning) != chunking_configuration()
    assert chunking_configuration(cleaning=cleaning).endswith(f"|clean={cleaning}")


def test_loader_section_aware_con_cleaning(tmp_path: Path) -> None:
    html = tmp_path / "doc.html"
    html.write_text(
        "<html><body><nav>menu</nav><main><h1>Memoria</h1>"
        "<p>malloc reserva memoria.</p><h2>free</h2><p>free la libera.</p>"
        "</main><footer>pie</footer></body></html>",
        encoding="utf-8",
    )
    loaded = load_document(html, section_aware=True, clean_boilerplate=True)
    assert [segment.section for segment in loaded.segments] == ["Memoria", "Memoria > free"]
    assert all("menu" not in segment.text and "pie" not in segment.text for segment in loaded.segments)


def test_chunk_metadata_valida_y_offsets_coherentes(data_dir: Path) -> None:
    loaded = load_document(data_dir / "punteros.txt")
    draft = build_chunk_drafts(loaded)[0]
    metadata = ChunkMetadata(
        chunk_id=chunk_id_for("punteros", draft.chunk_index),
        document_id="punteros",
        document_hash=sha256_file(data_dir / "punteros.txt"),
        chunk_index=draft.chunk_index,
        page=draft.page,
        start_offset=draft.start_offset,
        end_offset=draft.end_offset,
        content_hash=draft.content_hash,
        title="Punteros",
        source="https://example.test/punteros",
        embedding_model="fake-embed",
        embedding_dimension=8,
        chunking_configuration=chunking_configuration(),
        ingestion_timestamp="2026-12-20T00:00:00+00:00",
    )

    assert metadata.end_offset is not None
    assert metadata.start_offset is not None
    assert metadata.end_offset > metadata.start_offset
    assert metadata.section is None
    assert metadata.page is None


def test_chunk_metadata_rechaza_offsets_invertidos() -> None:
    with pytest.raises(ValueError, match="end_offset"):
        ChunkMetadata(
            chunk_id="c",
            document_id="d",
            document_hash="a" * 64,
            chunk_index=0,
            start_offset=10,
            end_offset=5,
            content_hash="b" * 64,
            title="Punteros",
            source="https://example.test/punteros",
            embedding_model="m",
            embedding_dimension=8,
            chunking_configuration="cfg",
            ingestion_timestamp="2026-12-20T00:00:00+00:00",
        )


def test_loader_rechaza_formato_no_soportado(tmp_path: Path) -> None:
    path = tmp_path / "documento.xyz"
    path.write_text("x", encoding="utf-8")
    with pytest.raises(DocumentLoadError, match="Formato no soportado"):
        load_document(path)


# --- pipeline -------------------------------------------------------------


def test_ingesta_repetida_no_crece(data_dir: Path, tmp_path: Path) -> None:
    index = FakeIndex()
    pipeline = make_pipeline(
        data_dir, index, [make_entry(data_dir, "punteros.txt")], tmp_path=tmp_path
    )

    first = pipeline.run()
    records_after_first = index.count()
    upserts_after_first = len(index.upserted)
    second = pipeline.run()

    assert first.documents_processed == 1
    assert second.documents_processed == 1
    assert second.documents_updated == 0
    # REM-078: sin cambios no debe haber ni embeddings ni escrituras.
    assert second.chunks_upserted == 0
    assert second.documents_skipped == 1
    assert len(index.upserted) == upserts_after_first
    assert index.count() == records_after_first
    assert second.records_before == second.records_after == records_after_first


def test_actualizacion_documental_elimina_obsoletos(data_dir: Path, tmp_path: Path) -> None:
    index = FakeIndex()
    entry = make_entry(data_dir, "punteros.txt")
    pipeline = make_pipeline(data_dir, index, [entry], tmp_path=tmp_path)
    pipeline.run()
    before = index.count()
    assert before > 1

    (data_dir / "punteros.txt").write_text("Texto corto sobre punteros.", encoding="utf-8")
    updated_entry = make_entry(data_dir, "punteros.txt")
    updated = make_pipeline(data_dir, index, [updated_entry], tmp_path=tmp_path).run()

    assert updated.documents_updated == 1
    assert index.count() == 1
    assert updated.chunks_deleted == before - 1


def test_documento_no_aprobado_se_omite(data_dir: Path, tmp_path: Path) -> None:
    index = FakeIndex()
    entry = make_entry(data_dir, "punteros.txt", review_status="pending", license=None)
    stats = make_pipeline(data_dir, index, [entry], tmp_path=tmp_path).run()

    assert stats.documents_skipped == 1
    assert stats.documents_processed == 0
    assert index.count() == 0


def test_documento_faltante_se_reporta_sin_detener_el_resto(data_dir: Path, tmp_path: Path) -> None:
    index = FakeIndex()
    entries = [
        make_entry(data_dir, "punteros.txt"),
        make_entry(data_dir, "malloc.txt").model_copy(
            update={"relative_path": "no-existe.txt"}
        ),
    ]
    stats = make_pipeline(data_dir, index, entries, tmp_path=tmp_path).run()

    assert stats.documents_processed == 1
    assert stats.documents_failed == 1
    assert any("no-existe.txt" in error for error in stats.errors)


def test_hash_incorrecto_falla_integridad(data_dir: Path, tmp_path: Path) -> None:
    index = FakeIndex()
    entry = make_entry(data_dir, "punteros.txt").model_copy(
        update={"document_hash": "0" * 64}
    )
    stats = make_pipeline(data_dir, index, [entry], tmp_path=tmp_path).run()

    assert stats.documents_failed == 1
    assert any("hash" in error for error in stats.errors)
    assert index.count() == 0


def test_fallo_parcial_del_indice_conserva_datos_anteriores(
    data_dir: Path, tmp_path: Path
) -> None:
    index = FakeIndex()
    entries = [make_entry(data_dir, "punteros.txt"), make_entry(data_dir, "malloc.txt")]
    make_pipeline(data_dir, index, entries, tmp_path=tmp_path).run()
    malloc_chunks = len(index.existing_state("malloc"))
    assert malloc_chunks > 0

    (data_dir / "malloc.txt").write_text("Contenido nuevo de malloc.", encoding="utf-8")
    updated_entries = [
        make_entry(data_dir, "punteros.txt"),
        make_entry(data_dir, "malloc.txt"),
    ]
    index.fail_document = "malloc"
    stats = make_pipeline(data_dir, index, updated_entries, tmp_path=tmp_path).run()

    assert stats.documents_failed == 1
    assert stats.documents_processed == 1
    assert len(index.existing_state("malloc")) == malloc_chunks


def test_prune_removed_solo_elimina_ausentes(data_dir: Path, tmp_path: Path) -> None:
    index = FakeIndex()
    both = [make_entry(data_dir, "punteros.txt"), make_entry(data_dir, "malloc.txt")]
    make_pipeline(data_dir, index, both, tmp_path=tmp_path).run()

    without_prune = make_pipeline(
        data_dir, index, [make_entry(data_dir, "punteros.txt")], tmp_path=tmp_path
    ).run()
    assert without_prune.chunks_deleted == 0
    assert index.existing_state("malloc")

    with_prune = make_pipeline(
        data_dir,
        index,
        [make_entry(data_dir, "punteros.txt")],
        tmp_path=tmp_path,
        prune_removed=True,
    ).run()
    assert with_prune.chunks_deleted > 0
    assert index.existing_state("malloc") == {}


def test_dry_run_no_escribe(data_dir: Path, tmp_path: Path) -> None:
    index = FakeIndex()
    stats = make_pipeline(
        data_dir, index, [make_entry(data_dir, "punteros.txt")], tmp_path=tmp_path, dry_run=True
    ).run()

    assert stats.documents_processed == 1
    assert stats.chunks_generated > 0
    assert index.count() == 0
    assert index.ready_manifest is None


def test_index_version_determinista_y_sensible() -> None:
    base = dict(
        corpus_version="v1",
        chunking_configuration="cfg-a",
        embedding_model="modelo",
        embedding_dimension=768,
        pipeline_version=PIPELINE_VERSION,
    )
    assert compute_index_version(**base) == compute_index_version(**base)
    assert compute_index_version(**base) != compute_index_version(
        **{**base, "embedding_model": "otro"}
    )
    assert compute_index_version(**base) != compute_index_version(
        **{**base, "embedding_dimension": 384}
    )
