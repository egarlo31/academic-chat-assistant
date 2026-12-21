"""Pipeline de ingesta documental reproducible para el corpus C."""

from app.ingestion.chunking import (
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    build_chunk_drafts,
    chunk_id_for,
    chunking_configuration,
)
from app.ingestion.hashing import sha256_bytes, sha256_file, sha256_text
from app.ingestion.index import (
    IndexCompatibilityError,
    PostgresVectorIndex,
    compute_index_version,
)
from app.ingestion.loader import DocumentLoadError, LoadedDocument, load_document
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
    IngestionStats,
)
from app.ingestion.pipeline import PIPELINE_VERSION, IngestionIntegrityError, IngestionPipeline

__all__ = [
    "ChunkMetadata",
    "ChunkRecord",
    "CorpusManifest",
    "DEFAULT_CHUNK_OVERLAP",
    "DEFAULT_CHUNK_SIZE",
    "DocumentLoadError",
    "DocumentManifestEntry",
    "IndexCompatibilityError",
    "IndexManifest",
    "IngestionIntegrityError",
    "IngestionPipeline",
    "IngestionStats",
    "LoadedDocument",
    "ManifestError",
    "PIPELINE_VERSION",
    "PostgresVectorIndex",
    "build_chunk_drafts",
    "chunk_id_for",
    "chunking_configuration",
    "compute_index_version",
    "load_document",
    "load_manifest",
    "resolve_document_path",
    "save_manifest",
    "sha256_bytes",
    "sha256_file",
    "sha256_text",
]
