"""Pruebas de las métricas de retrieval con resultados matemáticamente conocidos."""

from __future__ import annotations

import math

import pytest

from evaluation.metrics.retrieval import (
    aggregate,
    evaluate_ranking,
    hit_rate_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


def test_precision_recall_hit_con_un_relevante() -> None:
    retrieved = ["a", "b", "c", "d"]
    relevant = {"c"}

    assert precision_at_k(retrieved, relevant, 1) == 0.0
    assert precision_at_k(retrieved, relevant, 2) == 0.0
    assert precision_at_k(retrieved, relevant, 3) == pytest.approx(1 / 3)
    assert recall_at_k(retrieved, relevant, 2) == 0.0
    assert recall_at_k(retrieved, relevant, 3) == 1.0
    assert hit_rate_at_k(retrieved, relevant, 2) == 0.0
    assert hit_rate_at_k(retrieved, relevant, 3) == 1.0
    assert reciprocal_rank(retrieved, relevant) == pytest.approx(1 / 3)


def test_ndcg_binario_caso_conocido() -> None:
    # retrieved = [b, a, c, d], relevantes = {a, d}
    # DCG@4  = 1/log2(3) + 1/log2(5)
    # IDCG@4 = 1/log2(2) + 1/log2(3)
    retrieved = ["b", "a", "c", "d"]
    relevant = {"a", "d"}
    expected = (1 / math.log2(3) + 1 / math.log2(5)) / (1 + 1 / math.log2(3))
    assert ndcg_at_k(retrieved, relevant, 4) == pytest.approx(expected)


def test_ndcg_ideal_es_uno() -> None:
    assert ndcg_at_k(["a", "b", "c"], {"a", "b"}, 3) == pytest.approx(1.0)


def test_duplicados_se_colapsan() -> None:
    assert precision_at_k(["a", "a", "b"], {"a"}, 2) == pytest.approx(0.5)
    assert reciprocal_rank(["a", "a", "b"], {"b"}) == pytest.approx(0.5)


def test_sin_evidencia_devuelve_none() -> None:
    assert precision_at_k(["a"], set(), 1) is None
    assert recall_at_k(["a"], set(), 1) is None
    assert hit_rate_at_k(["a"], set(), 1) is None
    assert reciprocal_rank(["a"], set()) is None
    assert ndcg_at_k(["a"], set(), 1) is None


def test_k_mayor_que_resultados_penaliza_precision() -> None:
    assert precision_at_k(["a"], {"a"}, 10) == pytest.approx(0.1)
    assert recall_at_k(["a"], {"a"}, 10) == 1.0


def test_k_invalido() -> None:
    with pytest.raises(ValueError):
        precision_at_k(["a"], {"a"}, 0)


def test_evaluate_ranking_incluye_todas_las_metricas() -> None:
    result = evaluate_ranking(["a", "b"], {"b"}, k_values=(1, 2))
    assert set(result) == {
        "relevant_count",
        "retrieved_count",
        "mrr",
        "precision@1",
        "recall@1",
        "hit@1",
        "ndcg@1",
        "precision@2",
        "recall@2",
        "hit@2",
        "ndcg@2",
    }
    assert result["mrr"] == 0.5


def test_aggregate_ignora_none_y_calcula_media() -> None:
    result = aggregate([1.0, 0.0, None, 0.5])
    assert result["n"] == 3
    assert result["mean"] == pytest.approx(0.5)
    assert result["ci95_low"] is not None
    assert result["ci95_low"] <= result["mean"] <= result["ci95_high"]

    empty = aggregate([None, None])
    assert empty == {"mean": None, "n": 0, "ci95_low": None, "ci95_high": None}
