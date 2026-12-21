"""Carga y guardado de manifiestos del corpus."""

from __future__ import annotations

import json
from pathlib import Path

from app.ingestion.models import CorpusManifest, DocumentManifestEntry


class ManifestError(ValueError):
    """El manifiesto no existe, no es válido o referencia rutas incorrectas."""


def load_manifest(path: Path) -> CorpusManifest:
    """Lee y valida un manifiesto JSON."""

    if not path.exists():
        raise ManifestError(
            f"No existe el manifiesto {path}. Crea uno o usa --init-manifest."
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ManifestError(f"El manifiesto {path} no es JSON válido: {exc}") from exc
    return CorpusManifest.model_validate(payload)


def save_manifest(manifest: CorpusManifest, path: Path) -> None:
    """Escribe el manifiesto de forma estable (indentado y con salto final)."""

    path.parent.mkdir(parents=True, exist_ok=True)
    payload = manifest.model_dump(mode="json", exclude_none=False)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def resolve_document_path(entry: DocumentManifestEntry, data_dir: Path) -> Path:
    """Resuelve ``relative_path`` dentro de ``data_dir`` sin permitir escapes."""

    if entry.relative_path is None:
        raise ManifestError(f"{entry.document_id!r} no declara relative_path.")
    base = data_dir.resolve()
    candidate = (base / entry.relative_path).resolve()
    if candidate != base and base not in candidate.parents:
        raise ManifestError(
            f"La ruta de {entry.document_id!r} sale del directorio de datos: {entry.relative_path}"
        )
    return candidate
