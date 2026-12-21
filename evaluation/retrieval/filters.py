"""Filtros de metadatos sobre resultados de retrieval."""

from __future__ import annotations

from typing import Any, Optional

from app.ingestion.models import DocumentManifestEntry


def compiler_from_query(query: str) -> Optional[str]:
    """Infiere el compilador solo si la consulta lo menciona explícitamente."""

    lowered = query.lower()
    if "gcc" in lowered or "g++" in lowered:
        return "GCC"
    if "clang" in lowered:
        return "Clang"
    return None


def allowed_documents_for_compiler(
    compiler: str, documents: list[DocumentManifestEntry]
) -> set[str]:
    return {
        document.document_id for document in documents if document.compiler == compiler
    }


def filter_entries_by_compiler(
    entries: list[dict[str, Any]],
    *,
    query: str,
    documents: list[DocumentManifestEntry],
) -> tuple[list[dict[str, Any]], Optional[str]]:
    """Filtra por compilador mencionado.

    Devuelve ``(entries_filtradas, compiler)``. Si la consulta no menciona
    compilador, devuelve las entradas sin cambios y ``None``.
    """

    compiler = compiler_from_query(query)
    if compiler is None:
        return entries, None
    allowed = allowed_documents_for_compiler(compiler, documents)
    return [entry for entry in entries if entry.get("document_id") in allowed], compiler
