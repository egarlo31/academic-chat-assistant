"""Pruebas del dataset de evaluación y de sus validaciones."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.ingestion.hashing import sha256_file
from app.ingestion.models import CorpusManifest, DocumentManifestEntry
from evaluation.dataset.evidence import locate_partial_span
from evaluation.dataset.loader import load_cases, save_cases
from evaluation.dataset.validation import find_near_duplicates, validate_cases
from evaluation.schema import EvaluationCase, EvidenceSpan

ROOT = Path(__file__).resolve().parents[2]
DATASETS = ROOT / "evaluation" / "datasets"
CORPUS_MANIFEST = ROOT / "data" / "manifests" / "corpus.demo.json"
CORPUS_DATA = ROOT / "data"

QUOTE = "Un puntero almacena una dirección."


def make_manifest(tmp_path: Path, text: str = QUOTE) -> CorpusManifest:
    document = tmp_path / "doc.txt"
    document.write_text(text, encoding="utf-8")
    return CorpusManifest(
        corpus_version="test",
        documents=[
            DocumentManifestEntry(
                document_id="d1",
                title="Doc",
                relative_path="doc.txt",
                document_hash=sha256_file(document),
                file_type="text",
                review_status="approved",
                license="CC0-1.0",
            )
        ],
    )


def make_case(
    task_id: str = "T-001",
    query: str = "¿Qué es un puntero en C?",
    *,
    document_id: str = "d1",
    quote: str = QUOTE,
    split: str = "development",
    answerability: str = "answerable",
) -> EvaluationCase:
    return EvaluationCase(
        task_id=task_id,
        category="pointers",
        difficulty="easy",
        query=query,
        reference_answer="Almacena una dirección." if answerability == "answerable" else None,
        expected_behavior="Responder con evidencia.",
        answerability=answerability,
        relevant_document_ids=[document_id],
        evidence_spans=[EvidenceSpan(document_id=document_id, quote=quote)],
        expected_citations=[document_id],
        evaluation_criteria=["technical_correctness"],
        annotation_status="documented_review",
        source_references=[],
        split=split,
    )


def test_dataset_real_carga_y_separa_splits() -> None:
    development = load_cases(DATASETS / "dev.jsonl")
    heldout = load_cases(DATASETS / "heldout.jsonl")

    assert len(development) + len(heldout) == 101
    assert len(heldout) == 20
    assert {case.split for case in development} == {"development"}
    assert {case.split for case in heldout} == {"heldout"}
    assert not {case.task_id for case in development} & {case.task_id for case in heldout}


def test_dataset_real_evidencia_verificable() -> None:
    if not CORPUS_MANIFEST.exists():
        pytest.skip("No existe el manifiesto del corpus.")
    entries = __import__("json").loads(CORPUS_MANIFEST.read_text(encoding="utf-8"))["documents"]
    if any(
        entry.get("active") and entry.get("relative_path") and not (CORPUS_DATA / entry["relative_path"]).exists()
        for entry in entries
    ):
        pytest.skip("Faltan documentos locales del corpus; ejecuta fetch_demo_corpus.py.")

    from app.ingestion.manifest import load_manifest

    manifest = load_manifest(CORPUS_MANIFEST)
    cases = load_cases(DATASETS / "dev.jsonl") + load_cases(DATASETS / "heldout.jsonl")
    report = validate_cases(cases, corpus_manifest=manifest, data_dir=CORPUS_DATA)

    assert report.ok, [issue.message for issue in report.errors]
    assert report.evidence_verified == sum(1 for case in cases if case.evidence_spans)
    assert report.evidence_unverifiable == 0


def test_validador_detecta_documento_inexistente(tmp_path: Path) -> None:
    manifest = make_manifest(tmp_path)
    case = make_case().model_copy(update={"relevant_document_ids": ["nope"]})
    report = validate_cases([case], corpus_manifest=manifest, data_dir=tmp_path)

    assert not report.ok
    assert any(issue.code == "unknown-document" for issue in report.errors)


def test_validador_detecta_span_que_no_aparece(tmp_path: Path) -> None:
    manifest = make_manifest(tmp_path)
    case = make_case(quote="Esta cita no está en el documento.")
    report = validate_cases([case], corpus_manifest=manifest, data_dir=tmp_path)

    assert not report.ok
    assert any(issue.code == "span-not-found" for issue in report.errors)


def test_validador_detecta_task_id_duplicado(tmp_path: Path) -> None:
    manifest = make_manifest(tmp_path)
    report = validate_cases(
        [make_case(), make_case(query="Otra pregunta distinta sobre C")],
        corpus_manifest=manifest,
        data_dir=tmp_path,
    )

    assert any(issue.code == "duplicate-task-id" for issue in report.errors)


def test_validador_detecta_preguntas_casi_duplicadas(tmp_path: Path) -> None:
    manifest = make_manifest(tmp_path)
    first = make_case("T-001", "¿Qué hace malloc cuando no hay memoria?")
    second = make_case("T-002", "¿Qué hace malloc cuando no hay memoria disponible?")
    report = validate_cases(
        [first, second],
        corpus_manifest=manifest,
        data_dir=tmp_path,
        near_duplicate_threshold=0.8,
    )

    assert any(issue.code == "near-duplicate-query" for issue in report.warnings)
    assert find_near_duplicates([first, second], threshold=0.8)


def test_validador_avisa_evidencia_compartida_entre_splits(tmp_path: Path) -> None:
    manifest = make_manifest(tmp_path)
    first = make_case("T-001", "¿Qué es un puntero?", split="development")
    second = make_case("T-002", "¿Cómo se declara un puntero?", split="heldout")
    report = validate_cases([first, second], corpus_manifest=manifest, data_dir=tmp_path)

    assert any(issue.code == "split-evidence-overlap" for issue in report.warnings)


def test_schema_rechaza_answerable_sin_evidencia() -> None:
    with pytest.raises(ValidationError, match="evidence_spans"):
        EvaluationCase(
            task_id="T-001",
            category="pointers",
            difficulty="easy",
            query="¿Qué es un puntero?",
            reference_answer="Una dirección.",
            expected_behavior="Responder.",
            answerability="answerable",
            relevant_document_ids=["d1"],
            evidence_spans=[],
            expected_citations=["d1"],
            evaluation_criteria=["technical_correctness"],
            annotation_status="documented_review",
            source_references=[],
            split="development",
        )


def test_schema_rechaza_cita_fuera_de_relevantes() -> None:
    with pytest.raises(ValidationError, match="expected_citations"):
        EvaluationCase(
            task_id="T-001",
            category="pointers",
            difficulty="easy",
            query="¿Qué es un puntero?",
            reference_answer="Una dirección.",
            expected_behavior="Responder.",
            answerability="answerable",
            relevant_document_ids=["d1"],
            evidence_spans=[EvidenceSpan(document_id="d1", quote=QUOTE)],
            expected_citations=["d2"],
            evaluation_criteria=["technical_correctness"],
            annotation_status="documented_review",
            source_references=[],
            split="development",
        )


def test_loader_roundtrip(tmp_path: Path) -> None:
    cases = [make_case()]
    path = tmp_path / "cases.jsonl"
    save_cases(cases, path)

    assert load_cases(path) == cases


def test_locate_partial_span_para_citas_entre_bloques() -> None:
    segment = "x" * 10 + "A" * 50 + "B" * 50
    quote = "A" * 50 + "C" * 50
    assert locate_partial_span(segment, quote) == (10, 60)

    # Coincidencia demasiado corta: no se acepta.
    assert locate_partial_span("texto corto común", "otro texto común distinto", minimum_length=40) is None

    # Coincidencia exacta: se devuelve el rango exacto.
    assert locate_partial_span("hola mundo", "mundo") == (5, 10)


def test_multiples_spans_son_validos_y_verificables(tmp_path: Path) -> None:
    manifest = make_manifest(tmp_path, text="Primera evidencia. Segunda evidencia.")
    case = make_case(quote="Primera evidencia.").model_copy(
        update={
            "evidence_spans": [
                EvidenceSpan(document_id="d1", quote="Primera evidencia."),
                EvidenceSpan(document_id="d1", quote="Segunda evidencia."),
            ]
        }
    )
    report = validate_cases([case], corpus_manifest=manifest, data_dir=tmp_path)

    assert report.ok
    assert report.evidence_verified == 2
