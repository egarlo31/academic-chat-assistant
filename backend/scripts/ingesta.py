"""Ingesta documental idempotente guiada por manifiesto.

Uso típico:

    # 1. Crear un borrador de manifiesto a partir de los archivos de data/
    python backend/scripts/ingesta.py --init-manifest

    # 2. Revisar licencias/procedencia y aprobar los documentos en el JSON
    # 3. Ingerir
    python backend/scripts/ingesta.py

La configuración de chunking (1000/200) es la de la línea base; no se optimiza
en esta fase.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config.settings import (
    EMBEDDING_DIMENSION,
    EMBEDDING_MODEL,
    PG_VECTOR_COLLECTION,
    get_database_url_sync,
)
from app.ingestion.chunking import chunking_configuration
from app.ingestion.hashing import sha256_file
from app.ingestion.index import PostgresVectorIndex, compute_index_version
from app.ingestion.loader import SUPPORTED_EXTENSIONS, detect_file_type
from app.ingestion.manifest import load_manifest, save_manifest
from app.ingestion.models import CorpusManifest, DocumentManifestEntry, IngestionStats
from app.ingestion.pipeline import PIPELINE_VERSION, IngestionPipeline
from app.rag.embeddings import build_embedding_provider

logger = logging.getLogger("ingesta")

# Host: data/ cuelga de la raíz del repo. Contenedor Docker: vive en /app/data.
DATA_DIR = next(
    (
        candidate
        for candidate in (BACKEND_DIR.parent / "data", BACKEND_DIR / "data")
        if (candidate / "manifests").is_dir()
    ),
    BACKEND_DIR.parent / "data",
)
DEFAULT_MANIFEST = DATA_DIR / "manifests" / "corpus.json"


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "documento"


def build_draft_manifest(data_dir: Path, corpus_version: str) -> CorpusManifest:
    """Escanea ``data_dir`` y propone un manifiesto sin aprobar nada.

    Los campos que no pueden verificarse (licencia, publicación, estándar) se
    dejan en ``None``; no se inventan.
    """

    if not data_dir.exists():
        raise FileNotFoundError(f"No existe el directorio de datos: {data_dir}")

    entries: list[DocumentManifestEntry] = []
    used_ids: set[str] = set()
    for path in sorted(p for p in data_dir.rglob("*") if p.is_file()):
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        relative_path = path.relative_to(data_dir).as_posix()
        document_id = _slugify(relative_path)
        if document_id in used_ids:
            document_id = f"{document_id}-{sha256_file(path)[:8]}"
        used_ids.add(document_id)
        entries.append(
            DocumentManifestEntry(
                document_id=document_id,
                title=path.stem,
                retrieval_date=date.today().isoformat(),
                document_hash=sha256_file(path),
                file_type=detect_file_type(path),
                language="C",
                review_status="pending",
                relative_path=relative_path,
                notes=(
                    "Borrador generado automáticamente: revisar procedencia, "
                    "licencia y aprobar antes de ingerir."
                ),
            )
        )

    return CorpusManifest(
        corpus_version=corpus_version,
        description="Borrador generado por --init-manifest; requiere revisión humana.",
        documents=entries,
    )


def _print_stats(stats: IngestionStats, as_json: bool) -> None:
    if as_json:
        print(json.dumps(stats.model_dump(), indent=2, ensure_ascii=False))
        return
    print("== Resultado de la ingesta ==")
    print(f"documentos procesados : {stats.documents_processed}")
    print(f"documentos actualizados: {stats.documents_updated}")
    print(f"documentos omitidos    : {stats.documents_skipped}")
    print(f"documentos fallidos    : {stats.documents_failed}")
    print(f"chunks generados       : {stats.chunks_generated}")
    print(f"chunks upsertados      : {stats.chunks_upserted}")
    print(f"chunks eliminados      : {stats.chunks_deleted}")
    print(f"duplicados detectados  : {stats.duplicates_detected}")
    print(f"registros antes        : {stats.records_before}")
    print(f"registros después      : {stats.records_after}")
    print(f"duración (s)           : {stats.duration_seconds}")
    if stats.errors:
        print("errores:")
        for error in stats.errors:
            print(f"  - {error}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Ingesta documental idempotente del corpus C.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--collection", default=PG_VECTOR_COLLECTION)
    parser.add_argument(
        "--index-manifest",
        type=Path,
        default=None,
        help="Ruta del manifiesto del índice (por defecto data/indexes/<colección>.json).",
    )
    parser.add_argument(
        "--init-manifest",
        action="store_true",
        help="Genera un borrador de manifiesto escaneando --data-dir y termina.",
    )
    parser.add_argument(
        "--prune-removed",
        action="store_true",
        help="Elimina del índice documentos que ya no están en el manifiesto.",
    )
    parser.add_argument(
        "--section-aware",
        action="store_true",
        help="Extrae secciones de HTML por encabezados (no altera la línea base por defecto).",
    )
    parser.add_argument(
        "--clean-boilerplate",
        action="store_true",
        help="Elimina navegación/licencias del HTML antes de fragmentar (conserva el original).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Calcula sin escribir en la base.")
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Ingiere en una colección nueva versionada; no elimina la original.",
    )
    parser.add_argument("--json", action="store_true", help="Salida legible por máquina.")
    parser.add_argument("--log-level", default="INFO")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, str(args.log_level).upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    if args.init_manifest:
        manifest = build_draft_manifest(args.data_dir, corpus_version=f"draft-{date.today().isoformat()}")
        save_manifest(manifest, args.manifest)
        print(f"Manifiesto borrador escrito en {args.manifest}")
        print(f"Documentos propuestos: {len(manifest.documents)} (todos en review_status=pending).")
        print("Revisa licencias y procedencia, y cambia a approved antes de ingerir.")
        return 0

    manifest = load_manifest(args.manifest)
    configuration = chunking_configuration()
    index_version = compute_index_version(
        corpus_version=manifest.corpus_version,
        chunking_configuration=configuration,
        embedding_model=EMBEDDING_MODEL,
        embedding_dimension=EMBEDDING_DIMENSION,
        pipeline_version=PIPELINE_VERSION,
    )
    collection_name = (
        f"{args.collection}__{index_version}" if args.rebuild else args.collection
    )
    if args.rebuild:
        logger.warning(
            "Modo rebuild: se usará la colección nueva %s; la colección %s no se elimina.",
            collection_name,
            args.collection,
        )

    index_manifest_path = args.index_manifest or (
        DATA_DIR / "indexes" / f"{collection_name}.json"
    )

    embedder = build_embedding_provider()
    if hasattr(embedder, "validate"):
        embedder.validate()
    if args.dry_run:
        # Dry-run no debe tocar la base ni exigir configuración de PostgreSQL.
        index: object = SimpleNamespace(
            collection_name=collection_name,
            embedding_model=EMBEDDING_MODEL,
            embedding_dimension=EMBEDDING_DIMENSION,
        )
    else:
        index = PostgresVectorIndex(
            connection=get_database_url_sync(),
            collection_name=collection_name,
            embedding_function=embedder,
            embedding_model=EMBEDDING_MODEL,
            embedding_dimension=EMBEDDING_DIMENSION,
            chunking_configuration=configuration,
            pipeline_version=PIPELINE_VERSION,
        )
    try:
        pipeline = IngestionPipeline(
            manifest=manifest,
            data_dir=args.data_dir,
            index=index,  # type: ignore[arg-type]
            section_aware=args.section_aware,
            clean_boilerplate=args.clean_boilerplate,
            prune_removed=args.prune_removed,
            dry_run=args.dry_run,
            index_manifest_path=index_manifest_path,
        )
        stats = pipeline.run()
    finally:
        close = getattr(index, "close", None)
        if callable(close):
            close()

    _print_stats(stats, as_json=args.json)
    return 1 if stats.documents_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
