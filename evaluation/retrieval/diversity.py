"""Estrategias de diversificación y deduplicación de contexto."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from evaluation.retrieval.bm25 import tokenize


@dataclass(frozen=True)
class RankedChunk:
    """Vista mínima de un chunk recuperado para experimentos de contexto."""

    chunk_id: str
    document_id: str
    text: str
    content_hash: str
    score: float = 0.0


def jaccard(first: set[str], second: set[str]) -> float:
    if not first and not second:
        return 1.0
    union = first | second
    return len(first & second) / len(union) if union else 0.0


def dedupe_by_content_hash(items: list[RankedChunk]) -> list[RankedChunk]:
    seen: set[str] = set()
    result: list[RankedChunk] = []
    for item in items:
        if item.content_hash in seen:
            continue
        seen.add(item.content_hash)
        result.append(item)
    return result


def dedupe_near_duplicates(
    items: list[RankedChunk],
    *,
    threshold: float = 0.85,
    tokenizer: Callable[[str], list[str]] = tokenize,
) -> list[RankedChunk]:
    if not 0 <= threshold <= 1:
        raise ValueError("threshold debe estar en [0, 1].")
    kept: list[RankedChunk] = []
    kept_tokens: list[set[str]] = []
    for item in items:
        tokens = set(tokenizer(item.text))
        if any(jaccard(tokens, previous) >= threshold for previous in kept_tokens):
            continue
        kept.append(item)
        kept_tokens.append(tokens)
    return kept


def cap_per_document(
    items: list[RankedChunk], *, max_per_document: int = 2
) -> list[RankedChunk]:
    if max_per_document <= 0:
        raise ValueError("max_per_document debe ser positivo.")
    counts: dict[str, int] = {}
    result: list[RankedChunk] = []
    for item in items:
        used = counts.get(item.document_id, 0)
        if used >= max_per_document:
            continue
        counts[item.document_id] = used + 1
        result.append(item)
    return result


def apply_char_budget(items: list[RankedChunk], *, max_chars: int) -> list[RankedChunk]:
    """Conserva en orden hasta agotar el presupuesto de caracteres."""

    if max_chars <= 0:
        raise ValueError("max_chars debe ser positivo.")
    total = 0
    result: list[RankedChunk] = []
    for item in items:
        if total + len(item.text) > max_chars:
            continue
        result.append(item)
        total += len(item.text)
    return result


def diversify(
    items: list[RankedChunk],
    *,
    near_duplicate_threshold: Optional[float] = None,
    max_per_document: Optional[int] = None,
    max_chars: Optional[int] = None,
) -> list[RankedChunk]:
    """Aplica deduplicación por hash y las estrategias configuradas."""

    result = dedupe_by_content_hash(items)
    if near_duplicate_threshold is not None:
        result = dedupe_near_duplicates(result, threshold=near_duplicate_threshold)
    if max_per_document is not None:
        result = cap_per_document(result, max_per_document=max_per_document)
    if max_chars is not None:
        result = apply_char_budget(result, max_chars=max_chars)
    return result
