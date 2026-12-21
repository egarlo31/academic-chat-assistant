#!/usr/bin/env python3
"""Obtiene el corpus de demostración desde el manifiesto y verifica su SHA-256.

No descarga en masa: solo los documentos activos declarados en el manifiesto,
uno a uno, y nunca escribe un archivo cuyo hash no coincida.

Uso:
    python scripts/fetch_demo_corpus.py
    python scripts/fetch_demo_corpus.py --force
"""

from __future__ import annotations

import argparse
import logging
import socket
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
# Host (repo): el paquete `app` vive en backend/. Contenedor: vive en la raíz.
for _candidate in (BACKEND_DIR, ROOT_DIR):
    if _candidate.exists() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from app.ingestion.hashing import sha256_bytes, sha256_file
from app.ingestion.manifest import load_manifest, resolve_document_path

logger = logging.getLogger("fetch_corpus")

DATA_DIR = ROOT_DIR / "data"
DEFAULT_MANIFEST = DATA_DIR / "manifests" / "corpus.demo.json"
USER_AGENT = "academic-chat-assistant/0.1 corpus-fetch"


def prefer_ipv4() -> None:
    """Fuerza a intentar IPv4 primero.

    Algunos hosts (p. ej. gnu.org en ciertas redes) aceptan la conexión IPv6 y
    la reinician. ``socket.create_connection`` no reintenta otra familia tras
    un reset, así que se reordena getaddrinfo.
    """

    original = socket.getaddrinfo

    def ipv4_first(host, port, family=0, type=0, proto=0, flags=0):
        results = original(host, port, family, type, proto, flags)
        return sorted(results, key=lambda item: item[0] != socket.AF_INET)

    socket.getaddrinfo = ipv4_first  # type: ignore[assignment]


def download(url: str, timeout: int = 60, attempts: int = 3) -> bytes:
    """Descarga con reintentos acotados; algunos hosts reinician conexiones."""

    last_error: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(1 + attempt)
    raise urllib.error.URLError(f"descarga fallida tras {attempts} intentos: {last_error}")


def fetch_manifest(manifest_path: Path, data_dir: Path, force: bool) -> int:
    manifest = load_manifest(manifest_path)
    downloaded = 0
    skipped = 0
    failed = 0

    for entry in manifest.active_documents():
        if entry.relative_path is None or entry.source_url is None:
            logger.warning("%s no declara relative_path/source_url; se omite.", entry.document_id)
            skipped += 1
            continue
        if entry.document_hash is None:
            logger.error(
                "%s no declara document_hash: no se descarga sin verificación.", entry.document_id
            )
            failed += 1
            continue

        target = resolve_document_path(entry, data_dir)
        if target.exists():
            current = sha256_file(target)
            if current == entry.document_hash and not force:
                logger.info("%s: ya existe y coincide el hash.", entry.document_id)
                skipped += 1
                continue
            if current != entry.document_hash:
                logger.warning(
                    "%s: el archivo local no coincide (esperado %s, obtenido %s).",
                    entry.document_id,
                    entry.document_hash,
                    current,
                )
                if not force:
                    logger.error("Usa --force para volver a descargarlo.")
                    failed += 1
                    continue

        logger.info("Descargando %s desde %s", entry.document_id, entry.source_url)
        try:
            payload = download(entry.source_url)
        except (urllib.error.URLError, TimeoutError) as exc:
            logger.error(
                "%s: fallo de descarga (%s). Si el host resuelve a IPv6, prueba 'curl -4'.",
                entry.document_id,
                exc,
            )
            failed += 1
            continue

        digest = sha256_bytes(payload)
        if digest != entry.document_hash:
            logger.error(
                "%s: hash inesperado (esperado %s, obtenido %s). No se escribe.",
                entry.document_id,
                entry.document_hash,
                digest,
            )
            failed += 1
            continue

        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".part")
        temporary.write_bytes(payload)
        temporary.replace(target)
        logger.info("%s: %d bytes verificados (%s).", entry.document_id, len(payload), digest)
        downloaded += 1

    logger.info(
        "Resumen: descargados=%d, ya presentes=%d, fallidos=%d, corpus=%s",
        downloaded,
        skipped,
        failed,
        manifest.corpus_version,
    )
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--force", action="store_true", help="Redescarga aunque el hash coincida.")
    parser.add_argument(
        "--ipv4",
        action="store_true",
        help="Intenta IPv4 primero (hosts con IPv6 defectuoso, p. ej. gnu.org).",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    if args.ipv4:
        prefer_ipv4()
    return fetch_manifest(args.manifest, args.data_dir, args.force)


if __name__ == "__main__":
    raise SystemExit(main())
