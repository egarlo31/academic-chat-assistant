"""Validaciones del dataset: duplicados, referencias, spans y metadatos."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from app.ingestion.loader import DocumentLoadError, load_document
from app.ingestion.manifest import ManifestError, resolve_document_path
from app.ingestion.models import CorpusManifest
from evaluation.schema import EvaluationCase

_WHITESPACE = re.compile(r"\s+")


def normalize_text(value: str) -> str:
    return _WHITESPACE.sub(" ", value.strip().lower())


def similarity(first: str, second: str) -> float:
    return difflib.SequenceMatcher(None, normalize_text(first), normalize_text(second)).ratio()


@dataclass
class ValidationIssue:
    level: str  # "error" | "warning"
    code: str
    message: str
    task_id: Optional[str] = None


@dataclass
class ValidationReport:
    issues: list[ValidationIssue] = field(default_factory=list)
    checked_cases: int = 0
    evidence_verified: int = 0
    evidence_unverifiable: int = 0

    @property
    def errors(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.level == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors


def find_near_duplicates(
    cases: list[EvaluationCase], threshold: float = 0.9
) -> list[tuple[str, str, float]]:
    duplicates: list[tuple[str, str, float]] = []
    for index, first in enumerate(cases):
        for second in cases[index + 1 :]:
            score = similarity(first.query, second.query)
            if score >= threshold:
                duplicates.append((first.task_id, second.task_id, round(score, 3)))
    return duplicates


def _quote_in_text(quote: str, text: str) -> bool:
    if quote in text:
        return True
    return normalize_text(quote) in normalize_text(text)


def validate_cases(
    cases: list[EvaluationCase],
    *,
    corpus_manifest: Optional[CorpusManifest] = None,
    data_dir: Optional[Path] = None,
    near_duplicate_threshold: float = 0.9,
) -> ValidationReport:
    report = ValidationReport(checked_cases=len(cases))
    ids = [case.task_id for case in cases]
    duplicated = {item for item in ids if ids.count(item) > 1}
    for task_id in sorted(duplicated):
        report.issues.append(
            ValidationIssue("error", "duplicate-task-id", "task_id duplicado", task_id)
        )

    queries = [case.query for case in cases]
    for index, query in enumerate(queries):
        for other in queries[index + 1 :]:
            if normalize_text(query) == normalize_text(other):
                report.issues.append(
                    ValidationIssue("error", "duplicate-query", f"Pregunta duplicada: {other!r}")
                )

    for first, second, score in find_near_duplicates(cases, near_duplicate_threshold):
        report.issues.append(
            ValidationIssue(
                "warning",
                "near-duplicate-query",
                f"Preguntas casi idénticas ({score}): {first} / {second}",
            )
        )

    development = {case.task_id for case in cases if case.split == "development"}
    heldout = {case.task_id for case in cases if case.split == "heldout"}
    if development and heldout:
        # Un mismo ancla de evidencia en ambos splits contaminaría el held-out.
        anchors: dict[tuple[str, str], set[str]] = {}
        for case in cases:
            for span in case.evidence_spans:
                key = (span.document_id, normalize_text(span.quote)[:120])
                anchors.setdefault(key, set()).add(case.split)
        shared = [key for key, splits in anchors.items() if len(splits) > 1]
        for document_id, quote in shared:
            report.issues.append(
                ValidationIssue(
                    "warning",
                    "split-evidence-overlap",
                    f"Evidencia compartida entre dev y held-out: {document_id} · {quote[:80]}",
                )
            )

    known_documents: Optional[set[str]] = None
    if corpus_manifest is not None:
        known_documents = {entry.document_id for entry in corpus_manifest.active_documents()}

    for case in cases:
        if known_documents is not None:
            for document_id in case.relevant_document_ids:
                if document_id not in known_documents:
                    report.issues.append(
                        ValidationIssue(
                            "error",
                            "unknown-document",
                            f"Documento relevante inexistente en el corpus activo: {document_id}",
                            case.task_id,
                        )
                    )
            for citation in case.expected_citations:
                if citation not in known_documents:
                    report.issues.append(
                        ValidationIssue(
                            "error",
                            "unknown-citation",
                            f"Cita esperada inexistente en el corpus activo: {citation}",
                            case.task_id,
                        )
                    )
            for span in case.evidence_spans:
                if span.document_id not in known_documents:
                    report.issues.append(
                        ValidationIssue(
                            "error",
                            "unknown-span-document",
                            f"evidence_span de documento no activo: {span.document_id}",
                            case.task_id,
                        )
                    )

        if corpus_manifest is None or data_dir is None:
            continue

        entries = {entry.document_id: entry for entry in corpus_manifest.active_documents()}
        for span in case.evidence_spans:
            entry = entries.get(span.document_id)
            if entry is None:
                continue
            try:
                path = resolve_document_path(entry, data_dir)
            except ManifestError as exc:
                report.issues.append(
                    ValidationIssue("error", "span-path", str(exc), case.task_id)
                )
                continue
            if not path.exists():
                report.evidence_unverifiable += 1
                report.issues.append(
                    ValidationIssue(
                        "warning",
                        "span-unverifiable",
                        f"No se puede verificar la evidencia: falta {path.name}",
                        case.task_id,
                    )
                )
                continue
            try:
                loaded = load_document(path)
            except DocumentLoadError as exc:
                report.issues.append(
                    ValidationIssue("error", "span-load", str(exc), case.task_id)
                )
                continue
            texts = [segment.text for segment in loaded.segments]
            if any(_quote_in_text(span.quote, text_value) for text_value in texts):
                report.evidence_verified += 1
            else:
                report.issues.append(
                    ValidationIssue(
                        "error",
                        "span-not-found",
                        f"La cita no aparece en {span.document_id}: {span.quote[:80]!r}",
                        case.task_id,
                    )
                )

    return report
