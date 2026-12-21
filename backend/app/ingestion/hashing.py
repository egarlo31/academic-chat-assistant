"""Funciones de hash usadas para identificar documentos y fragmentos."""

from __future__ import annotations

import hashlib
from pathlib import Path

_BLOCK_SIZE = 1024 * 1024


def sha256_bytes(data: bytes) -> str:
    """SHA-256 hexadecimal en minúsculas de un bloque de bytes."""

    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    """SHA-256 del texto codificado en UTF-8."""

    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path: Path) -> str:
    """SHA-256 del contenido de un archivo, leído por bloques."""

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(_BLOCK_SIZE), b""):
            digest.update(block)
    return digest.hexdigest()
