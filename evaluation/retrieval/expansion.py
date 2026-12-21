"""Expansión de contexto: vecinos y agrupación padre-hijo.

No cambia el ranking original: produce un conjunto de contexto adicional.
Las métricas de cobertura de evidencia se reportan por separado de Recall@k.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional


@dataclass(frozen=True)
class ChunkNode:
    """Fragmento con la información necesaria para expandir contexto."""

    chunk_id: str
    document_id: str
    document_version: Optional[str]
    chunk_index: int
    section: Optional[str]
    text: str
    content_hash: str

    @property
    def document_key(self) -> tuple[str, Optional[str]]:
        return self.document_id, self.document_version


def _ordered(nodes: Iterable[ChunkNode]) -> list[ChunkNode]:
    return sorted(nodes, key=lambda node: (node.document_id, node.chunk_index))


def expand_neighbors(
    base: list[ChunkNode],
    all_chunks: list[ChunkNode],
    *,
    window: int,
) -> list[ChunkNode]:
    """Añade chunks contiguos del mismo documento y versión (−window..+window)."""

    if window < 0:
        raise ValueError("window no puede ser negativo.")
    by_document: dict[tuple[str, Optional[str]], list[ChunkNode]] = {}
    for node in _ordered(all_chunks):
        by_document.setdefault(node.document_key, []).append(node)

    result: list[ChunkNode] = []
    seen: set[str] = set()

    def add(node: ChunkNode) -> None:
        if node.chunk_id not in seen:
            seen.add(node.chunk_id)
            result.append(node)

    for node in base:
        add(node)
    for node in base:
        siblings = by_document.get(node.document_key, [])
        for sibling in siblings:
            if sibling.chunk_id in seen:
                continue
            if abs(sibling.chunk_index - node.chunk_index) <= window:
                add(sibling)
    return result


def expand_parent_sections(
    base: list[ChunkNode],
    all_chunks: list[ChunkNode],
    *,
    max_chars: Optional[int] = None,
) -> list[ChunkNode]:
    """Sustituye cada hijo por todos los chunks de su sección padre.

    Si un chunk no tiene sección, su padre es él mismo. Se deduplica por
    ``(document_id, document_version, section)``.
    """

    by_parent: dict[tuple[str, Optional[str], Optional[str]], list[ChunkNode]] = {}
    for node in _ordered(all_chunks):
        by_parent.setdefault(
            (node.document_id, node.document_version, node.section), []
        ).append(node)

    selected: list[ChunkNode] = []
    seen_parents: set[tuple[str, Optional[str], Optional[str]]] = set()
    seen_chunks: set[str] = set()
    for node in base:
        key = (node.document_id, node.document_version, node.section)
        if key in seen_parents:
            continue
        seen_parents.add(key)
        for child in by_parent.get(key, [node]):
            if child.chunk_id in seen_chunks:
                continue
            seen_chunks.add(child.chunk_id)
            selected.append(child)
    return apply_context_budget(selected, max_chars=max_chars)


def apply_context_budget(
    chunks: list[ChunkNode], *, max_chars: Optional[int] = None
) -> list[ChunkNode]:
    """Conserva en orden hasta agotar el presupuesto de caracteres."""

    if max_chars is None:
        return chunks
    if max_chars <= 0:
        raise ValueError("max_chars debe ser positivo.")
    total = 0
    result: list[ChunkNode] = []
    for chunk in chunks:
        if total + len(chunk.text) > max_chars:
            continue
        result.append(chunk)
        total += len(chunk.text)
    return result


def context_stats(chunks: list[ChunkNode]) -> dict[str, float]:
    """Tokens aproximados, documentos únicos y redundancia por hash de contenido."""

    if not chunks:
        return {
            "chunks": 0,
            "estimated_tokens": 0,
            "unique_documents": 0,
            "unique_content_hashes": 0,
            "redundancy": 0.0,
        }
    unique_hashes = len({chunk.content_hash for chunk in chunks})
    unique_documents = len({chunk.document_id for chunk in chunks})
    return {
        "chunks": len(chunks),
        "estimated_tokens": sum(max(1, (len(chunk.text) + 3) // 4) for chunk in chunks),
        "unique_documents": unique_documents,
        "unique_content_hashes": unique_hashes,
        "redundancy": round(1 - unique_hashes / len(chunks), 4),
    }
