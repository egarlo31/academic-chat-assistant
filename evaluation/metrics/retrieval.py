"""Métricas de evaluación de recuperación documental.

Definiciones (documentadas en ``docs/evaluation/EVALUATION_METHODOLOGY.md``):

- ``retrieved`` es una lista ordenada de IDs (chunks o documentos).
- ``relevant`` es el conjunto de IDs relevantes anotados.
- Los IDs duplicados en ``retrieved`` se colapsan conservando la primera posición.
- ``Precision@k`` usa ``k`` como denominador (no ``len(retrieved)``).
- Si no hay evidencia relevante anotada, las métricas dependientes de ella
  devuelven ``None`` y se excluyen de los agregados; se cuentan aparte.
- ``nDCG@k`` usa ganancias binarias porque el dataset aún no tiene relevancia
  graduada; la limitación se documenta.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from typing import Optional

DEFAULT_K_VALUES: tuple[int, ...] = (1, 3, 5, 10)


def _dedupe(ids: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in ids:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _validate_k(k: int) -> None:
    if k <= 0:
        raise ValueError("k debe ser mayor que cero.")


def precision_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> Optional[float]:
    _validate_k(k)
    relevant_set = set(relevant)
    if not relevant_set:
        return None
    top = _dedupe(retrieved)[:k]
    return len(set(top) & relevant_set) / k


def recall_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> Optional[float]:
    _validate_k(k)
    relevant_set = set(relevant)
    if not relevant_set:
        return None
    top = _dedupe(retrieved)[:k]
    return len(set(top) & relevant_set) / len(relevant_set)


def hit_rate_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> Optional[float]:
    _validate_k(k)
    relevant_set = set(relevant)
    if not relevant_set:
        return None
    return 1.0 if set(_dedupe(retrieved)[:k]) & relevant_set else 0.0


def reciprocal_rank(retrieved: Sequence[str], relevant: Iterable[str]) -> Optional[float]:
    relevant_set = set(relevant)
    if not relevant_set:
        return None
    for rank, item in enumerate(_dedupe(retrieved), start=1):
        if item in relevant_set:
            return 1.0 / rank
    return 0.0


def dcg(gains: Sequence[float]) -> float:
    return sum(gain / math.log2(index + 2) for index, gain in enumerate(gains))


def ndcg_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> Optional[float]:
    """nDCG@k con ganancias binarias (1 si el ID es relevante)."""

    _validate_k(k)
    relevant_set = set(relevant)
    if not relevant_set:
        return None
    top = _dedupe(retrieved)[:k]
    actual = dcg([1.0 if item in relevant_set else 0.0 for item in top])
    ideal = dcg([1.0] * min(len(relevant_set), k))
    return actual / ideal if ideal else None


def evaluate_ranking(
    retrieved: Sequence[str],
    relevant: Iterable[str],
    k_values: Sequence[int] = DEFAULT_K_VALUES,
) -> dict[str, Optional[float]]:
    """Calcula todas las métricas para una consulta."""

    relevant_set = set(relevant)
    result: dict[str, Optional[float]] = {
        "relevant_count": len(relevant_set) if relevant_set else 0,
        "retrieved_count": len(_dedupe(retrieved)),
        "mrr": reciprocal_rank(retrieved, relevant_set),
    }
    for k in k_values:
        result[f"precision@{k}"] = precision_at_k(retrieved, relevant_set, k)
        result[f"recall@{k}"] = recall_at_k(retrieved, relevant_set, k)
        result[f"hit@{k}"] = hit_rate_at_k(retrieved, relevant_set, k)
        result[f"ndcg@{k}"] = ndcg_at_k(retrieved, relevant_set, k)
    return result


def aggregate(values: Sequence[Optional[float]]) -> dict[str, Optional[float]]:
    """Media e intervalo de confianza aproximado al 95 % (normal asintótica).

    Con muestras pequeñas el intervalo es solo indicativo; se documenta.
    """

    clean = [value for value in values if value is not None]
    n = len(clean)
    if n == 0:
        return {"mean": None, "n": 0, "ci95_low": None, "ci95_high": None}
    mean = sum(clean) / n
    if n == 1:
        return {"mean": mean, "n": 1, "ci95_low": None, "ci95_high": None}
    variance = sum((value - mean) ** 2 for value in clean) / (n - 1)
    margin = 1.96 * math.sqrt(variance / n)
    return {
        "mean": mean,
        "n": n,
        "ci95_low": max(0.0, mean - margin),
        "ci95_high": min(1.0, mean + margin),
    }
