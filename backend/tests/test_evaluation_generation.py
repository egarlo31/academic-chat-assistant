"""Pruebas de los evaluadores de generación deterministas y del judge."""

from __future__ import annotations

import pytest

from evaluation.metrics.generation import (
    FakeJudge,
    abstention_accuracy,
    build_judge_prompt,
    citation_coverage,
    citation_validity,
    detect_abstention,
    deterministic_evaluation,
    extract_citation_numbers,
    parse_judge_response,
    version_compatibility,
)
from evaluation.schema import EvaluationCase, EvidenceSpan


def make_case(answerability: str = "answerable", standard: str | None = None) -> EvaluationCase:
    return EvaluationCase(
        task_id="T-001",
        category="pointers",
        difficulty="easy",
        query="¿Qué es un puntero en C?",
        reference_answer="Almacena una dirección." if answerability == "answerable" else None,
        expected_behavior="Responder.",
        answerability=answerability,
        relevant_document_ids=["d1"] if answerability == "answerable" else [],
        evidence_spans=(
            [EvidenceSpan(document_id="d1", quote="Un puntero almacena una dirección.")]
            if answerability == "answerable"
            else []
        ),
        expected_citations=["d1"] if answerability == "answerable" else [],
        language_standard=standard,
        evaluation_criteria=["technical_correctness"],
        annotation_status="documented_review",
        source_references=[],
        split="development",
    )


def test_extraccion_de_citas_sin_duplicados() -> None:
    assert extract_citation_numbers("Texto [1], más [2] y otra vez [1].") == [1, 2]
    assert extract_citation_numbers("Sin citas.") == []


def test_validez_de_citas() -> None:
    assert citation_validity("A [1] y B [2].", {1, 2}) == 1.0
    assert citation_validity("A [1] y B [3].", {1, 2}) == pytest.approx(0.5)
    assert citation_validity("Sin citas.", {1}) is None


def test_cobertura_de_citas() -> None:
    assert citation_coverage("Solo [1].", {1, 2}) == pytest.approx(0.5)
    assert citation_coverage("Nada citado.", {1, 2}) == 0.0
    assert citation_coverage("Solo [1].", set()) is None


def test_deteccion_de_abstencion() -> None:
    assert detect_abstention("La documentación consultada no cubre esto.")
    assert detect_abstention("No puedo confirmar la versión del compilador.")
    assert not detect_abstention("malloc reserva memoria en el heap.")


def test_exactitud_de_abstencion() -> None:
    assert abstention_accuracy("unanswerable", "No tengo evidencia suficiente.") is True
    assert abstention_accuracy("unanswerable", "malloc reserva memoria.") is False
    assert abstention_accuracy("answerable", "malloc reserva memoria.") is True
    assert abstention_accuracy("answerable", "No puedo confirmarlo.") is False
    assert abstention_accuracy("ambiguous", "¿A qué te refieres?") is None


def test_compatibilidad_de_version_heuristica() -> None:
    assert version_compatibility("En C11 esto es válido.", "C11") is True
    assert version_compatibility("No puedo confirmarlo.", "C11") is True
    assert version_compatibility("Esto es válido.", "C11") is False
    assert version_compatibility("Esto es válido.", None) is None


def test_evaluacion_determinista_devuelve_el_contrato() -> None:
    result = deterministic_evaluation(
        make_case(),
        "Un puntero almacena una dirección [1].",
        valid_citation_numbers={1},
        required_citation_numbers={1},
    )
    assert result["task_id"] == "T-001"
    assert result["cited_numbers"] == [1]
    assert result["citation_accuracy"] == 1.0
    assert result["citation_completeness"] == 1.0
    assert result["abstained"] is False
    assert result["abstention_accuracy"] is True


def test_prompt_del_judge_incluye_rubrica_y_contexto_numerado() -> None:
    prompt = build_judge_prompt("groundedness", make_case(), "Respuesta [1].", ["ctx uno", "ctx dos"])
    assert "groundedness" in prompt
    assert "RÚBRICA" in prompt
    assert "[1] ctx uno" in prompt
    assert "[2] ctx dos" in prompt
    assert "¿Qué es un puntero en C?" in prompt


def test_prompt_del_judge_rechaza_metrica_desconocida() -> None:
    with pytest.raises(ValueError):
        build_judge_prompt("metrica_inventada", make_case(), "x", [])


def test_parseo_de_respuesta_del_judge() -> None:
    score, rationale = parse_judge_response('{"score": 3, "rationale": "ok"}')
    assert score == pytest.approx(0.6)
    assert rationale == "ok"

    with pytest.raises(ValueError):
        parse_judge_response("sin json")
    with pytest.raises(ValueError):
        parse_judge_response('{"score": 9, "rationale": "fuera"}')


async def test_fake_judge_registra_llamadas() -> None:
    judge = FakeJudge(score=0.8)
    result = await judge.score("faithfulness", make_case(), "respuesta", ["ctx"])
    assert result.score == 0.8
    assert result.model == "fake-judge"
    assert judge.calls == ["faithfulness"]
