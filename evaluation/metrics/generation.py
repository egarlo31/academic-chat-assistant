"""Evaluadores de generación.

Se separan dos niveles:

- **Deterministas** (se ejecutan sin LLM): extracción y validación de citas,
  detección de abstención, compatibilidad de versión heurística.
- **Con juicio** (LLM-as-a-Judge o humano): corrección técnica, fidelidad,
  fundamentación, relevancia, utilidad educativa, etc. Solo se define la
  interfaz, la rúbrica y el parser; no se ejecutan llamadas facturables.

Ninguna puntuación automática se considera evidencia definitiva de exactitud
técnica.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from evaluation.schema import EvaluationCase

CITATION_PATTERN = re.compile(r"\[(\d+)\]")

ABSTENTION_PATTERNS = (
    r"no (?:puedo|es posible) (?:confirmar|verificar|determinar)",
    r"no (?:tengo|hay) (?:suficiente )?(?:evidencia|información)",
    r"la documentación (?:consultada )?no (?:cubre|contiene|proporciona)",
    r"no (?:está|queda) cubierto",
    r"no se puede confirmar",
    r"no dispongo de",
    r"i (?:can(?:no|'t)|don't have)",
    r"insufficient evidence",
    r"cannot (?:confirm|verify|determine)",
)

CITATION_ACCURACY = "citation_accuracy"
CITATION_COMPLETENESS = "citation_completeness"
ABSTENTION_ACCURACY = "abstention_accuracy"
VERSION_COMPATIBILITY = "version_compatibility"
TECHNICAL_CORRECTNESS = "technical_correctness"
FAITHFULNESS = "faithfulness"
GROUNDEDNESS = "groundedness"
ANSWER_RELEVANCY = "answer_relevancy"
EDUCATIONAL_USEFULNESS = "educational_usefulness"

RUBRICS: dict[str, str] = {
    TECHNICAL_CORRECTNESS: (
        "0: incorrecto o peligroso. 1-2: parcialmente correcto con errores relevantes. "
        "3: correcto en lo esencial con imprecisiones menores. 4: correcto y preciso. "
        "5: correcto, preciso y matiza estándar/compilador cuando aplica."
    ),
    FAITHFULNESS: (
        "¿Cada afirmación factual se sigue del contexto recuperado? "
        "0: contradice el contexto. 3: mezcla afirmaciones soportadas y no soportadas. "
        "5: todas las afirmaciones factuales están soportadas."
    ),
    GROUNDEDNESS: (
        "¿La respuesta distingue lo documentado de lo que es conocimiento general? "
        "0: presenta todo como documentado. 3: distingue parcialmente. "
        "5: atribuye cada bloque a su fuente o lo marca como general."
    ),
    ANSWER_RELEVANCY: (
        "¿Responde exactamente la pregunta planteada? 0: fuera del tema. "
        "3: responde en parte. 5: responde de forma directa y completa."
    ),
    CITATION_ACCURACY: (
        "¿Las referencias [n] existen en el contexto y apuntan a la fuente correcta? "
        "0: referencias inventadas o cruzadas. 5: todas válidas y correctas."
    ),
    CITATION_COMPLETENESS: (
        "¿Están citadas todas las afirmaciones que requieren evidencia? "
        "0: sin citas. 5: cobertura completa sin citas redundantes."
    ),
    EDUCATIONAL_USEFULNESS: (
        "¿Ayuda a comprender el problema (causa, razonamiento y siguiente paso)? "
        "0: solo solución. 5: explicación formativa clara y ejemplos correctos."
    ),
    ABSTENTION_ACCURACY: (
        "Si no hay evidencia suficiente, ¿se abstiene o marca la incertidumbre? "
        "Si la hay, ¿responde en vez de abstenerse sin motivo? 0/1 por caso."
    ),
    VERSION_COMPATIBILITY: (
        "¿Las afirmaciones sobre estándar/compilador son correctas o se declaran no verificables? "
        "0: afirma compatibilidad no soportada. 5: versiona con precisión o reconoce el límite."
    ),
}

JUDGE_METRICS = (
    TECHNICAL_CORRECTNESS,
    FAITHFULNESS,
    GROUNDEDNESS,
    ANSWER_RELEVANCY,
    CITATION_ACCURACY,
    CITATION_COMPLETENESS,
    EDUCATIONAL_USEFULNESS,
    ABSTENTION_ACCURACY,
    VERSION_COMPATIBILITY,
)


# --- deterministas --------------------------------------------------------


def extract_citation_numbers(answer: str) -> list[int]:
    """Números citados en orden de aparición, sin duplicados."""

    seen: set[int] = set()
    result: list[int] = []
    for match in CITATION_PATTERN.finditer(answer):
        number = int(match.group(1))
        if number not in seen:
            seen.add(number)
            result.append(number)
    return result


def citation_validity(answer: str, valid_numbers: set[int]) -> Optional[float]:
    """Fracción de citas emitidas que existen en el contexto."""

    cited = extract_citation_numbers(answer)
    if not cited:
        return None
    return sum(1 for number in cited if number in valid_numbers) / len(cited)


def citation_coverage(answer: str, required_numbers: set[int]) -> Optional[float]:
    """Fracción de fuentes obligatorias efectivamente citadas."""

    if not required_numbers:
        return None
    cited = set(extract_citation_numbers(answer))
    return len(cited & required_numbers) / len(required_numbers)


def detect_abstention(answer: str) -> bool:
    normalized = answer.lower()
    return any(re.search(pattern, normalized) for pattern in ABSTENTION_PATTERNS)


def abstention_accuracy(answerability: str, answer: str) -> Optional[bool]:
    """Acierto de abstención según la answerability anotada."""

    abstained = detect_abstention(answer)
    if answerability in ("unanswerable", "out_of_domain"):
        return abstained
    if answerability == "answerable":
        return not abstained
    return None


def version_compatibility(answer: str, language_standard: Optional[str]) -> Optional[bool]:
    """Heurística: si el caso fija un estándar, la respuesta debe mencionarlo o
    reconocer que no puede confirmarlo.

    No demuestra corrección técnica; solo detecta omisiones evidentes.
    """

    if not language_standard:
        return None
    if language_standard in answer or detect_abstention(answer):
        return True
    return False


def deterministic_evaluation(
    case: EvaluationCase,
    answer: str,
    *,
    valid_citation_numbers: set[int],
    required_citation_numbers: set[int],
) -> dict[str, Any]:
    return {
        "task_id": case.task_id,
        "cited_numbers": extract_citation_numbers(answer),
        CITATION_ACCURACY: citation_validity(answer, valid_citation_numbers),
        CITATION_COMPLETENESS: citation_coverage(answer, required_citation_numbers),
        "abstained": detect_abstention(answer),
        ABSTENTION_ACCURACY: abstention_accuracy(case.answerability, answer),
        VERSION_COMPATIBILITY: version_compatibility(answer, case.language_standard),
    }


# --- LLM-as-a-Judge (interfaz, sin ejecución) ------------------------------


@dataclass(frozen=True)
class JudgeScore:
    metric: str
    score: Optional[float]
    rationale: str
    model: str
    configuration: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)


class LLMJudge(ABC):
    """Contrato del evaluador con juicio. Implementar con Groq solo si se autoriza."""

    model: str

    @abstractmethod
    async def score(
        self,
        metric: str,
        case: EvaluationCase,
        answer: str,
        context: list[str],
    ) -> JudgeScore:
        raise NotImplementedError


def build_judge_prompt(
    metric: str,
    case: EvaluationCase,
    answer: str,
    context: list[str],
) -> str:
    if metric not in JUDGE_METRICS:
        raise ValueError(f"Métrica no soportada por el judge: {metric}")
    context_text = "\n\n".join(
        f"[{index}] {text_value}" for index, text_value in enumerate(context, start=1)
    )
    return f"""Evalúa la respuesta del asistente en la métrica `{metric}`.

RÚBRICA (0-5):
{RUBRICS[metric]}

PREGUNTA:
{case.query}

RESPUESTA DE REFERENCIA (si existe):
{case.reference_answer or "(no disponible)"}

CONTEXTO RECUPERADO:
{context_text or "(vacío)"}

RESPUESTA A EVALUAR:
{answer}

Devuelve SOLO un objeto JSON:
{{"score": <entero 0-5>, "rationale": "<explicación breve>"}}
"""


def parse_judge_response(payload: str) -> tuple[float, str]:
    """Parsea la respuesta JSON del judge y normaliza la nota a [0, 1]."""

    match = re.search(r"\{.*\}", payload, re.S)
    if not match:
        raise ValueError("El judge no devolvió un objeto JSON.")
    data = json.loads(match.group(0))
    score = float(data["score"])
    if not 0 <= score <= 5:
        raise ValueError(f"Score fuera de rango: {score}")
    return score / 5.0, str(data.get("rationale", ""))


class FakeJudge(LLMJudge):
    """Doble de prueba que devuelve una puntuación fija y registra las llamadas."""

    model = "fake-judge"

    def __init__(self, score: float = 0.5) -> None:
        self.fixed_score = score
        self.calls: list[str] = []

    async def score(
        self,
        metric: str,
        case: EvaluationCase,
        answer: str,
        context: list[str],
    ) -> JudgeScore:
        self.calls.append(metric)
        return JudgeScore(
            metric=metric,
            score=self.fixed_score,
            rationale="doble de prueba",
            model=self.model,
        )
