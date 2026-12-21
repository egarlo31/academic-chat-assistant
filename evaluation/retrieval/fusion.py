"""Fusión de rankings mediante Reciprocal Rank Fusion (RRF)."""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Optional


def _dedupe(ranking: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in ranking:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def reciprocal_rank_fusion(
    rankings: list[list[str]],
    *,
    k: int = 60,
    weights: Optional[list[float]] = None,
) -> list[tuple[str, float]]:
    """Fusiona rankings: ``score(d) = Σ w_r / (k + rank_r(d))``.

    ``rank`` empieza en 1 y los duplicados dentro de un mismo ranking se
    colapsan. El desempate es por ID para que el resultado sea determinista.
    """

    if k <= 0:
        raise ValueError("La constante RRF k debe ser positiva.")
    if weights is not None and len(weights) != len(rankings):
        raise ValueError("weights debe tener un valor por ranking.")
    if any(weight < 0 for weight in (weights or [])):
        raise ValueError("Los pesos RRF no pueden ser negativos.")

    scores: dict[str, float] = defaultdict(float)
    for position, ranking in enumerate(rankings):
        weight = weights[position] if weights is not None else 1.0
        for rank, document_id in enumerate(_dedupe(ranking), start=1):
            scores[document_id] += weight / (k + rank)

    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
