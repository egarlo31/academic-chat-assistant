"""Adaptador de índice vectorial sobre PostgreSQL + pgvector.

Verificado experimentalmente contra pgvector 1.0.0 / PostgreSQL 18:

- ``PGVector.add_texts(..., ids=[...])`` hace ``ON CONFLICT (id) DO UPDATE``:
  repetir la misma clave actualiza la fila, no la duplica.
- ``PGVector.delete(ids=[...], collection_only=True)`` borra por ID.
- ``langchain_pg_collection.cmetadata`` persiste la configuración del índice.
- ``langchain_pg_embedding.id`` es una clave primaria global: el mismo
  ``chunk_id`` en dos colecciones colisiona. Por eso el ID físico lleva la
  versión de índice como prefijo.

El adaptador no elimina colecciones existentes: si la configuración no
coincide, falla y exige una colección nueva (modo rebuild).
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Iterable, Optional

from langchain_core.embeddings import Embeddings
from langchain_postgres import PGVector
from sqlalchemy import Engine, create_engine, text

from app.ingestion.models import ChunkRecord, IndexManifest

logger = logging.getLogger(__name__)

REQUIRED_COLLECTION_METADATA = (
    "index_version",
    "corpus_version",
    "chunking_configuration",
    "embedding_model",
    "embedding_dimension",
    "pipeline_version",
)


class IndexCompatibilityError(RuntimeError):
    """El índice existente no es compatible con la configuración solicitada."""


def compute_index_version(
    *,
    corpus_version: str,
    chunking_configuration: str,
    embedding_model: str,
    embedding_dimension: int,
    pipeline_version: str,
) -> str:
    """Versión determinista del índice a partir de todo lo que lo condiciona."""

    payload = "|".join(
        [
            corpus_version,
            chunking_configuration,
            embedding_model,
            str(embedding_dimension),
            pipeline_version,
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


class PostgresVectorIndex:
    """Índice pgvector con IDs explícitos y validación de compatibilidad.

    ``PGVector`` se construye de forma perezosa: instanciar el adaptador no
    conecta ni crea colecciones. Así ``--dry-run`` no escribe nada.
    """

    def __init__(
        self,
        *,
        connection: str | Engine,
        collection_name: str,
        embedding_function: Embeddings,
        embedding_model: str,
        embedding_dimension: int,
        chunking_configuration: str,
        pipeline_version: str,
    ) -> None:
        self._owns_engine = isinstance(connection, str)
        self._engine: Engine = (
            create_engine(connection, future=True) if isinstance(connection, str) else connection
        )
        self._collection_name = collection_name
        self._embedding_function = embedding_function
        self._embedding_model = embedding_model
        self._embedding_dimension = embedding_dimension
        self._chunking_configuration = chunking_configuration
        self._pipeline_version = pipeline_version
        self._index_version: Optional[str] = None
        self._vector_store: Optional[PGVector] = None
        self._lock_connection = None  # conexión retenida con el advisory lock (REM-079)

    # --- propiedades ---------------------------------------------------

    @property
    def collection_name(self) -> str:
        return self._collection_name

    @property
    def embedding_model(self) -> str:
        return self._embedding_model

    @property
    def embedding_dimension(self) -> int:
        return self._embedding_dimension

    @property
    def engine(self) -> Engine:
        return self._engine

    @property
    def vector_store(self) -> PGVector:
        return self._ensure_store()

    def vector_id(self, chunk_id: str) -> str:
        """ID físico único en la tabla, estable por versión de índice.

        ``langchain_pg_embedding.id`` es una clave primaria global: reutilizar el
        mismo ``chunk_id`` en dos colecciones haría que el upsert actualizara la
        fila de la primera colección en lugar de insertar en la segunda
        (comprobado experimentalmente).
        """

        if self._index_version is None:
            raise RuntimeError("ensure_ready() debe ejecutarse antes de calcular vector_id().")
        return f"{self._index_version}:{chunk_id}"

    # --- ciclo de vida --------------------------------------------------

    def _ensure_store(self, collection_metadata: Optional[dict] = None) -> PGVector:
        if self._vector_store is None:
            self._vector_store = PGVector(
                embeddings=self._embedding_function,
                connection=self._engine,
                collection_name=self._collection_name,
                embedding_length=self._embedding_dimension,
                collection_metadata=collection_metadata,
                use_jsonb=True,
            )
        return self._vector_store

    def collection_metadata(self) -> Optional[dict]:
        with self._engine.connect() as connection:
            row = connection.execute(
                text("SELECT cmetadata FROM langchain_pg_collection WHERE name = :name"),
                {"name": self._collection_name},
            ).first()
        return None if row is None else (row[0] or {})

    def collection_exists(self) -> bool:
        return self.collection_metadata() is not None

    def _acquire_ingest_lock(self) -> None:
        """Bloqueo exclusivo de ingesta por colección (advisory lock de sesión)."""
        if self._lock_connection is not None:
            return
        connection = self._engine.connect()
        acquired = connection.execute(
            text("SELECT pg_try_advisory_lock(hashtext(:name))"),
            {"name": f"ingest:{self._collection_name}"},
        ).scalar_one()
        if not acquired:
            connection.close()
            raise IndexCompatibilityError(
                f"Ya hay una ingesta en curso para la colección {self._collection_name!r} "
                "(bloqueo REM-079); espera a que termine o revisa los procesos."
            )
        self._lock_connection = connection

    def ensure_ready(self, manifest: IndexManifest) -> None:
        """Valida la colección o adopta una recién creada y vacía."""

        self._acquire_ingest_lock()
        expected = manifest.collection_metadata()
        store = self._ensure_store(expected)
        existing = self.collection_metadata()

        if existing is None:
            store.collection_metadata = expected
            store.create_collection()
            self._index_version = manifest.index_version
            logger.info("Colección %s creada con %s", self._collection_name, expected)
            return

        if not existing:
            stored = self.count()
            if stored:
                raise IndexCompatibilityError(
                    f"La colección {self._collection_name!r} tiene {stored} registros y "
                    "ningún metadato de índice. Es una colección legada: usa otra "
                    "colección o el modo rebuild; no se modifica."
                )
            with self._engine.begin() as connection:
                connection.execute(
                    text(
                        "UPDATE langchain_pg_collection SET cmetadata = CAST(:metadata AS jsonb) "
                        "WHERE name = :name"
                    ),
                    {"metadata": json.dumps(expected), "name": self._collection_name},
                )
            self._index_version = manifest.index_version
            logger.info("Metadatos asignados a la colección vacía %s", self._collection_name)
            return

        mismatches = {
            key: (existing.get(key), expected.get(key))
            for key in REQUIRED_COLLECTION_METADATA
            if existing.get(key) != expected.get(key)
        }
        if mismatches:
            raise IndexCompatibilityError(
                f"La colección {self._collection_name!r} no es compatible con la "
                f"configuración solicitada: {mismatches}. Usa otra colección o el modo rebuild."
            )
        self._index_version = manifest.index_version

    # --- lectura --------------------------------------------------------

    def existing_state(self, document_id: str) -> dict[str, Optional[str]]:
        """ID físico → content_hash de los fragmentos almacenados de un documento."""

        with self._engine.connect() as connection:
            rows = connection.execute(
                text(
                    """
                    SELECT e.id, e.cmetadata->>'content_hash'
                    FROM langchain_pg_embedding e
                    JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                    WHERE c.name = :collection
                      AND e.cmetadata->>'document_id' = :document_id
                    """
                ),
                {"collection": self._collection_name, "document_id": document_id},
            ).all()
        return {row[0]: row[1] for row in rows}

    def distinct_document_ids(self) -> set[str]:
        with self._engine.connect() as connection:
            rows = connection.execute(
                text(
                    """
                    SELECT DISTINCT e.cmetadata->>'document_id'
                    FROM langchain_pg_embedding e
                    JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                    WHERE c.name = :collection
                    """
                ),
                {"collection": self._collection_name},
            ).all()
        return {row[0] for row in rows if row[0]}

    def count(self) -> int:
        with self._engine.connect() as connection:
            return int(
                connection.execute(
                    text(
                        """
                        SELECT count(*)
                        FROM langchain_pg_embedding e
                        JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                        WHERE c.name = :collection
                        """
                    ),
                    {"collection": self._collection_name},
                ).scalar_one()
            )

    # --- escritura ------------------------------------------------------

    def upsert(self, records: Iterable[ChunkRecord]) -> int:
        batch = list(records)
        if not batch:
            return 0
        ids = [self.vector_id(record.metadata.chunk_id) for record in batch]
        if len(ids) != len(set(ids)):
            raise ValueError("La ingesta contiene chunk_id duplicados en el mismo lote.")
        self._ensure_store().add_texts(
            texts=[record.text for record in batch],
            metadatas=[record.metadata.model_dump(mode="json") for record in batch],
            ids=ids,
        )
        return len(ids)

    def delete_ids(self, ids: Iterable[str]) -> int:
        batch = list(ids)
        if not batch:
            return 0
        self._ensure_store().delete(ids=batch, collection_only=True)
        return len(batch)

    def delete_collection(self) -> None:
        """Elimina la colección. Solo para bases de prueba aisladas o rebuild explícito."""

        self._ensure_store().delete_collection()

    def write_manifest(self, manifest: IndexManifest, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def close(self) -> None:
        if self._lock_connection is not None:
            try:
                self._lock_connection.execute(
                    text("SELECT pg_advisory_unlock(hashtext(:name))"),
                    {"name": f"ingest:{self._collection_name}"},
                )
            except Exception:  # cerrar la conexión libera el lock igualmente
                logger.debug("No se pudo desbloquear la ingesta al cerrar.", exc_info=True)
            finally:
                self._lock_connection.close()
                self._lock_connection = None
        if self._owns_engine:
            self._engine.dispose()
