"""Esquema Pydantic del dataset de evaluación.

Un caso declara la pregunta, el comportamiento esperado, la evidencia documental
independiente del chunking y el estado real de anotación. No se permite marcar
como ``human_reviewed`` sin revisión humana.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Answerability = Literal["answerable", "unanswerable", "out_of_domain", "ambiguous"]
Difficulty = Literal["easy", "medium", "hard"]
AnnotationStatus = Literal[
    "generated",
    "documented_review",
    "human_reviewed",
    "pending_validation",
]
Split = Literal["development", "heldout"]
LanguageStandard = Literal["C89", "C99", "C11", "C17", "C23"]


class EvidenceSpan(BaseModel):
    """Pasaje exacto del corpus que respalda un caso."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    quote: str = Field(min_length=10)
    page: Optional[int] = Field(default=None, ge=0)
    section: Optional[str] = None
    start_offset: Optional[int] = Field(default=None, ge=0)
    end_offset: Optional[int] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _validate_offsets(self) -> "EvidenceSpan":
        if (
            self.start_offset is not None
            and self.end_offset is not None
            and self.end_offset <= self.start_offset
        ):
            raise ValueError("end_offset debe ser mayor que start_offset.")
        return self


class EvaluationCase(BaseModel):
    """Caso individual del dataset."""

    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(pattern=r"^[A-Z0-9][A-Z0-9-]*$")
    category: str = Field(min_length=1)
    difficulty: Difficulty
    query: str = Field(min_length=5)
    reference_answer: Optional[str] = None
    expected_behavior: str = Field(min_length=1)
    answerability: Answerability
    relevant_document_ids: list[str] = Field(default_factory=list)
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    relevant_chunk_ids: dict[str, list[str]] = Field(default_factory=dict)
    language_standard: Optional[LanguageStandard] = None
    expected_citations: list[str] = Field(default_factory=list)
    evaluation_criteria: list[str] = Field(min_length=1)
    annotation_status: AnnotationStatus
    source_references: list[str] = Field(default_factory=list)
    split: Split
    notes: Optional[str] = None

    @field_validator("task_id")
    @classmethod
    def _normalize_task_id(cls, value: str) -> str:
        return value.strip().upper()

    @model_validator(mode="after")
    def _validate_consistency(self) -> "EvaluationCase":
        if self.answerability == "answerable":
            if not self.reference_answer or not self.reference_answer.strip():
                raise ValueError("Un caso answerable requiere reference_answer.")
            if not self.relevant_document_ids:
                raise ValueError("Un caso answerable requiere relevant_document_ids.")
            if (
                self.annotation_status != "pending_validation"
                and not self.evidence_spans
            ):
                raise ValueError(
                    "Un caso answerable no pendiente requiere evidence_spans verificables."
                )
        else:
            if self.evidence_spans:
                raise ValueError(
                    f"Un caso {self.answerability} no debe declarar evidence_spans."
                )

        if self.answerability in ("unanswerable", "out_of_domain") and self.relevant_document_ids:
            raise ValueError(
                f"Un caso {self.answerability} no debe declarar relevant_document_ids."
            )

        unknown_citations = set(self.expected_citations) - set(self.relevant_document_ids)
        if unknown_citations:
            raise ValueError(
                f"expected_citations fuera de relevant_document_ids: {sorted(unknown_citations)}"
            )

        span_documents = {span.document_id for span in self.evidence_spans}
        missing = span_documents - set(self.relevant_document_ids)
        if missing:
            raise ValueError(
                f"evidence_spans de documentos no declarados como relevantes: {sorted(missing)}"
            )

        for document_id, chunk_ids in self.relevant_chunk_ids.items():
            for chunk_id in chunk_ids:
                if ":" not in chunk_id:
                    raise ValueError(
                        f"chunk_id inválido {chunk_id!r} en la configuración {document_id!r}"
                    )
        return self


class DatasetMetadata(BaseModel):
    """Cabecera de un archivo JSONL de casos."""

    model_config = ConfigDict(extra="forbid")

    dataset_version: str = Field(min_length=1)
    split: Split
    corpus_version: str = Field(min_length=1)
    created_at: str
    description: Optional[str] = None
    cases: list[EvaluationCase] = Field(default_factory=list)
