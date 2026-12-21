"""Recolección de metadatos de una ejecución experimental.

Incluye commit, estado del árbol, hash del código evaluado (incluido trabajo sin
commit), versiones de software, hardware y digest del modelo de embeddings.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


def _git(args: list[str], root: Path) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip()


def git_state(root: Path) -> dict[str, Any]:
    return {
        "commit": _git(["rev-parse", "HEAD"], root),
        "branch": _git(["rev-parse", "--abbrev-ref", "HEAD"], root),
        "dirty": bool(_git(["status", "--porcelain"], root)),
    }


def code_hash(root: Path) -> str:
    """Hash del diff contra HEAD más el contenido de archivos sin seguimiento.

    Permite identificar exactamente el código evaluado aunque no haya commit.
    """

    digest = hashlib.sha256()
    digest.update(_git(["diff", "HEAD", "--binary"], root).encode("utf-8"))
    untracked = _git(["ls-files", "--others", "--exclude-standard"], root).splitlines()
    for relative in sorted(untracked):
        path = root / relative
        if path.is_file():
            digest.update(relative.encode("utf-8"))
            digest.update(path.read_bytes())
    return digest.hexdigest()


def hardware_info() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or None,
        "cpu_count": __import__("os").cpu_count(),
        "python": sys.version.split()[0],
    }


def software_versions() -> dict[str, Optional[str]]:
    versions: dict[str, Optional[str]] = {"python": platform.python_version()}
    for module_name, key in (
        ("fastapi", "fastapi"),
        ("langchain_core", "langchain_core"),
        ("langchain_postgres", "langchain_postgres"),
        ("langchain_ollama", "langchain_ollama"),
        ("psycopg", "psycopg"),
        ("pgvector", "pgvector"),
        ("sqlalchemy", "sqlalchemy"),
        ("pytest", "pytest"),
    ):
        try:
            module = __import__(module_name)
            versions[key] = getattr(module, "__version__", None)
        except Exception:  # noqa: BLE001 - el metadato es best-effort
            versions[key] = None
    try:
        import importlib.metadata as metadata

        versions["uv"] = metadata.version("uv")
    except Exception:  # noqa: BLE001
        versions["uv"] = None
    return versions


def ollama_model_info(base_url: str, model: str) -> Optional[dict[str, Any]]:
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=3) as response:
            payload = json.loads(response.read())
    except Exception:  # noqa: BLE001 - opcional
        return None
    for item in payload.get("models", []):
        if item.get("name") == model or item.get("name", "").startswith(f"{model}:"):
            return {
                "name": item.get("name"),
                "digest": item.get("digest"),
                "size": item.get("size"),
                "details": item.get("details"),
            }
    return None


def new_run_id(root: Path) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{timestamp}_{code_hash(root)[:8]}"


def build_run_metadata(
    *,
    root: Path,
    dataset_version: str,
    corpus_version: str,
    index_version: Optional[str],
    embedding_model: str,
    embedding_base_url: str,
    retrieval_configuration: dict[str, Any],
    generation_configuration: dict[str, Any],
    seeds: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    return {
        "run_id": new_run_id(root),
        "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "git": git_state(root),
        "code_hash": code_hash(root),
        "dataset_version": dataset_version,
        "corpus_version": corpus_version,
        "index_version": index_version,
        "embedding_model": embedding_model,
        "embedding_model_digest": (
            ollama_model_info(embedding_base_url, embedding_model) or {}
        ).get("digest"),
        "retrieval_configuration": retrieval_configuration,
        "generation_configuration": generation_configuration,
        "hardware": hardware_info(),
        "software_versions": software_versions(),
        "seeds": seeds or {},
    }
