"""Esquemas del pipeline de ingesta documental.

Los modelos distinguen tres niveles:

- ``CorpusManifest``: qué documentos forman el corpus y con qué procedencia.
- ``ChunkMetadata``: qué fragmento concreto se indexó y de dónde salió.
- ``IndexManifest``: qué configuración produjo el índice almacenado.

Los campos desconocidos se representan como ``None``; nunca se rellenan con
suposiciones.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ReviewStatus = Literal["pending", "approved", "rejected"]

SHA256_PATTERN = r"^[0-9a-f]{64}$"


def utc_now_iso() -> str:
    """Devuelve el instante actual en UTC con formato ISO 8601."""

    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class DocumentManifestEntry(BaseModel):
    """Procedencia y estado de revisión de un documento del corpus."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    publisher: Optional[str] = None
    source_url: Optional[str] = None
    document_version: Optional[str] = None
    retrieval_date: Optional[str] = None
    document_hash: Optional[str] = Field(default=None, pattern=SHA256_PATTERN)
    file_type: Optional[str] = None
    language: Literal["C"] = "C"
    language_standard: Optional[str] = None
    compiler: Optional[str] = None
    compiler_version: Optional[str] = None
    license: Optional[str] = None
    redistribution_allowed: Optional[bool] = None
    review_status: ReviewStatus = "pending"
    relative_path: Optional[str] = None
    active: bool = True
    notes: Optional[str] = None

    @field_validator("retrieval_date")
    @classmethod
    def _validate_retrieval_date(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("retrieval_date debe tener formato ISO 8601 (YYYY-MM-DD).") from exc
        return value

    @field_validator("relative_path")
    @classmethod
    def _validate_relative_path(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        normalized = value.replace("\\", "/")
        if normalized.startswith("/") or (len(normalized) > 1 and normalized[1] == ":"):
            raise ValueError("relative_path debe ser una ruta relativa al directorio de datos.")
        parts = [part for part in normalized.split("/") if part not in ("", ".")]
        if any(part == ".." for part in parts):
            raise ValueError("relative_path no puede salir del directorio de datos.")
        return "/".join(parts)

    @model_validator(mode="after")
    def _validate_ingestable(self) -> "DocumentManifestEntry":
        if self.active and self.relative_path is None:
            raise ValueError(
                f"El documento activo {self.document_id!r} debe declarar relative_path."
            )
        if self.review_status == "approved" and self.license is None:
            raise ValueError(
                f"El documento aprobado {self.document_id!r} debe declarar su licencia."
            )
        return self


class CorpusManifest(BaseModel):
    """Manifiesto versionado del corpus documental."""

    model_config = ConfigDict(extra="forbid")

    corpus_version: str = Field(min_length=1)
    description: Optional[str] = None
    documents: list[DocumentManifestEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_unique_documents(self) -> "CorpusManifest":
        ids = [document.document_id for document in self.documents]
        duplicated_ids = {item for item in ids if ids.count(item) > 1}
        if duplicated_ids:
            raise ValueError(f"document_id duplicado: {sorted(duplicated_ids)}")

        hashes = [
            document.document_hash
            for document in self.documents
            if document.active and document.relative_path and document.document_hash
        ]
        duplicated_hashes = {item for item in hashes if hashes.count(item) > 1}
        if duplicated_hashes:
            raise ValueError(
                "Contenido duplicado bajo distintos document_id: "
                f"{sorted(duplicated_hashes)}"
            )
        return self

    def active_documents(self) -> list[DocumentManifestEntry]:
        return [document for document in self.documents if document.active]


class ChunkMetadata(BaseModel):
    """Metadatos persistidos junto a cada fragmento indexado.

    Solo se incluyen valores obtenidos o calculados; los que no pueden
    determinarse quedan en ``None``.
    """

    model_config = ConfigDict(extra="forbid")

    chunk_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_hash: str = Field(pattern=SHA256_PATTERN)
    document_version: Optional[str] = None
    chunk_index: int = Field(ge=0)
    section: Optional[str] = None
    page: Optional[int] = Field(default=None, ge=0)
    start_offset: Optional[int] = Field(default=None, ge=0)
    end_offset: Optional[int] = Field(default=None, ge=0)
    content_hash: str = Field(pattern=SHA256_PATTERN)
    language_standard: Optional[str] = None
    source_url: Optional[str] = None
    # Compatibilidad con el contrato de RetrievedChunk (title/source).
    title: str = Field(min_length=1)
    source: str = Field(min_length=1)
    embedding_model: str = Field(min_length=1)
    embedding_dimension: int = Field(gt=0)
    chunking_configuration: str = Field(min_length=1)
    ingestion_timestamp: str

    @model_validator(mode="after")
    def _validate_offsets(self) -> "ChunkMetadata":
        if (
            self.start_offset is not None
            and self.end_offset is not None
            and self.end_offset < self.start_offset
        ):
            raise ValueError("end_offset no puede ser menor que start_offset.")
        return self


class ChunkRecord(BaseModel):
    """Fragmento listo para indexar: texto + metadatos validados."""

    text: str = Field(min_length=1)
    metadata: ChunkMetadata


class IndexManifest(BaseModel):
    """Configuración que produjo un índice; se guarda en la colección."""

    model_config = ConfigDict(extra="forbid")

    index_version: str = Field(min_length=1)
    corpus_version: str = Field(min_length=1)
    document_versions: dict[str, Optional[str]] = Field(default_factory=dict)
    chunking_configuration: str = Field(min_length=1)
    embedding_model: str = Field(min_length=1)
    embedding_dimension: int = Field(gt=0)
    pipeline_version: str = Field(min_length=1)
    collection_name: str = Field(min_length=1)
    created_at: str = Field(default_factory=utc_now_iso)
    document_count: int = Field(default=0, ge=0)
    chunk_count: int = Field(default=0, ge=0)

    def collection_metadata(self) -> dict[str, object]:
        """Subconjunto estable que se guarda en ``langchain_pg_collection``."""

        return {
            "index_version": self.index_version,
            "corpus_version": self.corpus_version,
            "chunking_configuration": self.chunking_configuration,
            "embedding_model": self.embedding_model,
            "embedding_dimension": self.embedding_dimension,
            "pipeline_version": self.pipeline_version,
        }


class IngestionStats(BaseModel):
    """Resultado cuantitativo de una ejecución de ingesta."""

    documents_processed: int = 0
    documents_updated: int = 0
    documents_skipped: int = 0
    documents_failed: int = 0
    chunks_generated: int = 0
    chunks_upserted: int = 0
    chunks_deleted: int = 0
    duplicates_detected: int = 0
    records_before: int = 0
    records_after: int = 0
    errors: list[str] = Field(default_factory=list)
    duration_seconds: float = 0.0
