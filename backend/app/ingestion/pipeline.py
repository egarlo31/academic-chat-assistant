"""Orquestación de la ingesta documental idempotente.

Flujo por documento:

1. validar manifiesto y ruta;
2. cargar y hashear el archivo;
3. fragmentar con la configuración de la línea base;
4. construir metadatos completos;
5. hacer upsert con IDs deterministas;
6. borrar los fragmentos obsoletos de ese documento.

Un fallo en un documento no detiene el resto: se registra y el índice queda
consistente para los documentos procesados. Repetir la ingesta es seguro.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Optional

from app.ingestion.chunking import (
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    build_chunk_drafts,
    chunk_id_for,
    chunking_configuration,
)
from app.ingestion.cleaning import cleaning_configuration
from app.ingestion.hashing import sha256_file
from app.ingestion.index import IndexCompatibilityError, PostgresVectorIndex, compute_index_version
from app.ingestion.loader import DocumentLoadError, load_document
from app.ingestion.manifest import ManifestError, resolve_document_path
from app.ingestion.models import (
    ChunkMetadata,
    ChunkRecord,
    CorpusManifest,
    IndexManifest,
    IngestionStats,
    utc_now_iso,
)

logger = logging.getLogger(__name__)

PIPELINE_VERSION = "1.0.0"
UPSERT_BATCH_SIZE = 64


class IngestionIntegrityError(RuntimeError):
    """El documento no coincide con lo declarado en el manifiesto."""


def _batched(items: list[ChunkRecord], size: int) -> Iterator[list[ChunkRecord]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


class IngestionPipeline:
    """Coordina manifiesto, documentos e índice."""

    def __init__(
        self,
        *,
        manifest: CorpusManifest,
        data_dir: Path,
        index: PostgresVectorIndex,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
        section_aware: bool = False,
        clean_boilerplate: bool = False,
        prune_removed: bool = False,
        dry_run: bool = False,
        index_manifest_path: Optional[Path] = None,
        batch_size: int = UPSERT_BATCH_SIZE,
    ) -> None:
        self._manifest = manifest
        self._data_dir = data_dir
        self._index = index
        self._embedding_model = index.embedding_model
        self._embedding_dimension = index.embedding_dimension
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap
        self._section_aware = section_aware
        self._clean_boilerplate = clean_boilerplate
        self._chunking_configuration = chunking_configuration(
            chunk_size,
            chunk_overlap,
            section_aware,
            cleaning=cleaning_configuration(clean_boilerplate),
        )
        self._prune_removed = prune_removed
        self._dry_run = dry_run
        self._index_manifest_path = index_manifest_path
        self._batch_size = batch_size

    def _index_manifest(self, *, chunk_count: int, document_count: int) -> IndexManifest:
        return IndexManifest(
            index_version=compute_index_version(
                corpus_version=self._manifest.corpus_version,
                chunking_configuration=self._chunking_configuration,
                embedding_model=self._embedding_model,
                embedding_dimension=self._embedding_dimension,
                pipeline_version=PIPELINE_VERSION,
            ),
            corpus_version=self._manifest.corpus_version,
            document_versions={
                entry.document_id: entry.document_version
                for entry in self._manifest.active_documents()
            },
            chunking_configuration=self._chunking_configuration,
            embedding_model=self._embedding_model,
            embedding_dimension=self._embedding_dimension,
            pipeline_version=PIPELINE_VERSION,
            collection_name=self._index.collection_name,
            document_count=document_count,
            chunk_count=chunk_count,
        )

    def run(self) -> IngestionStats:
        started = time.perf_counter()
        stats = IngestionStats()
        timestamp = utc_now_iso()

        planned = self._index_manifest(chunk_count=0, document_count=0)
        if not self._dry_run:
            self._index.ensure_ready(planned)
            stats.records_before = self._index.count()

        seen_hashes: dict[str, str] = {}
        current_ids_by_document: dict[str, set[str]] = {}

        for entry in self._manifest.active_documents():
            try:
                path = resolve_document_path(entry, self._data_dir)
                if entry.review_status != "approved":
                    stats.documents_skipped += 1
                    logger.warning(
                        "Documento %s omitido: review_status=%s",
                        entry.document_id,
                        entry.review_status,
                    )
                    continue

                loaded = load_document(
                    path,
                    section_aware=self._section_aware,
                    clean_boilerplate=self._clean_boilerplate,
                )
                if entry.file_type is not None and entry.file_type != loaded.file_type:
                    raise IngestionIntegrityError(
                        f"file_type declarado {entry.file_type!r} != detectado {loaded.file_type!r}"
                    )

                document_hash = sha256_file(path)
                if entry.document_hash is not None and entry.document_hash != document_hash:
                    raise IngestionIntegrityError(
                        "el hash del archivo no coincide con document_hash del manifiesto"
                    )
                if entry.document_hash is None:
                    logger.warning(
                        "Documento %s sin document_hash en el manifiesto; se usa el calculado %s",
                        entry.document_id,
                        document_hash,
                    )

                previous_owner = seen_hashes.get(document_hash)
                if previous_owner is not None:
                    stats.duplicates_detected += 1
                    raise IngestionIntegrityError(
                        f"contenido duplicado: idéntico a {previous_owner!r}"
                    )
                seen_hashes[document_hash] = entry.document_id

                drafts = build_chunk_drafts(
                    loaded,
                    chunk_size=self._chunk_size,
                    chunk_overlap=self._chunk_overlap,
                )
                records = [
                    ChunkRecord(
                        text=draft.text,
                        metadata=ChunkMetadata(
                            chunk_id=chunk_id_for(entry.document_id, draft.chunk_index),
                            document_id=entry.document_id,
                            document_hash=document_hash,
                            document_version=entry.document_version,
                            chunk_index=draft.chunk_index,
                            section=draft.section,
                            page=draft.page,
                            start_offset=draft.start_offset,
                            end_offset=draft.end_offset,
                            content_hash=draft.content_hash,
                            language_standard=entry.language_standard,
                            source_url=entry.source_url,
                            title=entry.title,
                            source=entry.source_url or entry.document_id,
                            embedding_model=self._embedding_model,
                            embedding_dimension=self._embedding_dimension,
                            chunking_configuration=self._chunking_configuration,
                            ingestion_timestamp=timestamp,
                        ),
                    )
                    for draft in drafts
                ]
                stats.chunks_generated += len(records)
                if not self._dry_run:
                    current_ids_by_document[entry.document_id] = {
                        self._index.vector_id(record.metadata.chunk_id) for record in records
                    }

                if self._dry_run:
                    stats.documents_processed += 1
                    continue

                existing = self._index.existing_state(entry.document_id)
                new_state = {
                    self._index.vector_id(record.metadata.chunk_id): record.metadata.content_hash
                    for record in records
                }
                if existing and existing == new_state:
                    # Sin cambios (mismo contenido, chunking/modelo/pipeline
                    # vía index_version): cero embeddings y cero escrituras.
                    stats.documents_skipped += 1
                    logger.info("Documento %s sin cambios: se omite (REM-078).", entry.document_id)
                else:
                    changed = [
                        record
                        for record in records
                        if existing.get(self._index.vector_id(record.metadata.chunk_id))
                        != record.metadata.content_hash
                    ]
                    if existing and changed:
                        stats.documents_updated += 1
                    for batch in _batched(changed, self._batch_size):
                        stats.chunks_upserted += self._index.upsert(batch)

                obsolete = set(existing) - set(new_state)
                stats.chunks_deleted += self._index.delete_ids(sorted(obsolete))
                stats.documents_processed += 1

            except (
                DocumentLoadError,
                ManifestError,
                IngestionIntegrityError,
                IndexCompatibilityError,
            ) as exc:
                stats.documents_failed += 1
                stats.errors.append(f"{entry.document_id}: {exc}")
                logger.error("Fallo al ingerir %s: %s", entry.document_id, exc)
            except Exception as exc:  # noqa: BLE001 - se reporta y se continúa
                stats.documents_failed += 1
                stats.errors.append(f"{entry.document_id}: error inesperado: {exc}")
                logger.exception("Error inesperado al ingerir %s", entry.document_id)

        if self._prune_removed and not self._dry_run:
            stored = self._index.distinct_document_ids()
            # Se protegen todos los documentos activos del manifiesto, incluso
            # los omitidos o fallidos: podar solo lo que ya no está declarado.
            protected = {entry.document_id for entry in self._manifest.active_documents()}
            removed = stored - protected
            for document_id in sorted(removed):
                ids = self._index.existing_state(document_id)
                stats.chunks_deleted += self._index.delete_ids(sorted(ids))
                logger.info("Documento eliminado del índice: %s (%d chunks)", document_id, len(ids))

        stats.records_after = 0 if self._dry_run else self._index.count()

        if not self._dry_run:
            final_manifest = self._index_manifest(
                chunk_count=stats.records_after,
                document_count=len(current_ids_by_document),
            )
            if self._index_manifest_path is not None:
                self._index.write_manifest(final_manifest, self._index_manifest_path)
            self._verify_consistency(current_ids_by_document, stats)

        stats.duration_seconds = round(time.perf_counter() - started, 3)
        return stats

    def _verify_consistency(
        self,
        current_ids_by_document: dict[str, set[str]],
        stats: IngestionStats,
    ) -> None:
        for document_id, expected_ids in current_ids_by_document.items():
            stored_ids = set(self._index.existing_state(document_id))
            if stored_ids != expected_ids:
                missing = expected_ids - stored_ids
                extra = stored_ids - expected_ids
                stats.errors.append(
                    f"{document_id}: verificación de integridad falló "
                    f"(faltan={len(missing)}, sobran={len(extra)})"
                )
