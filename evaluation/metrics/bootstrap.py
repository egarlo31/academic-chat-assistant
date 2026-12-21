"""Bootstrap pareado para comparar configuraciones sobre las mismas consultas."""

from __future__ import annotations

import random
from typing import Optional


def percentile(sorted_values: list[float], fraction: float) -> float:
    if not sorted_values:
        raise ValueError("Lista vacía.")
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(sorted_values) - 1)
    weight = position - low
    return sorted_values[low] * (1 - weight) + sorted_values[high] * weight


def paired_bootstrap(
    differences: list[float],
    *,
    n_resamples: int = 2000,
    seed: int = 42,
    confidence: float = 0.95,
) -> dict[str, Optional[float]]:
    """Media de diferencias pareadas con IC bootstrap y probabilidad de signo.

    ``differences`` es ``métrica_nueva - métrica_baseline`` por consulta.
    El ``p_value`` es una aproximación de dos colas a partir de la proporción de
    remuestras al otro lado de cero; no sustituye a una prueba formal.
    """

    if not differences:
        raise ValueError("Se requiere al menos una diferencia.")
    if n_resamples <= 0:
        raise ValueError("n_resamples debe ser positivo.")
    if not 0 < confidence < 1:
        raise ValueError("confidence debe estar en (0, 1).")

    observed = sum(differences) / len(differences)
    if len(differences) == 1:
        return {
            "mean_difference": observed,
            "ci_low": None,
            "ci_high": None,
            "p_value": None,
            "n": 1,
        }

    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_resamples):
        sample = [differences[rng.randrange(len(differences))] for _ in differences]
        means.append(sum(sample) / len(sample))
    means.sort()

    alpha = (1 - confidence) / 2
    below_or_zero = sum(1 for value in means if value <= 0) / n_resamples
    above_or_zero = sum(1 for value in means if value >= 0) / n_resamples
    p_value = min(1.0, 2 * min(below_or_zero, above_or_zero))
    p_value = max(p_value, 1 / (n_resamples + 1))

    return {
        "mean_difference": observed,
        "ci_low": percentile(means, alpha),
        "ci_high": percentile(means, 1 - alpha),
        "p_value": p_value,
        "n": len(differences),
    }
