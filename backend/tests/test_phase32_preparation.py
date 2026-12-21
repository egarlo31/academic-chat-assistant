"""Preparación offline de la Fase 3.2 (E11): sin descargas ni held-out."""

from __future__ import annotations

from pathlib import Path

import pytest

from evaluation.retrieval.diversity import RankedChunk
from evaluation.retrieval.reranking import (
    OnnxCrossEncoderReranker,
    RerankerUnavailable,
)
from evaluation.runners.reranking_eval import (
    RerankingEvalError,
    assert_dev_dataset,
    evaluate_pool,
    make_reranker,
    reconstruct_chunk_texts,
)


def make_chunk(chunk_id: str, text: str) -> RankedChunk:
    return RankedChunk(
        chunk_id=chunk_id,
        document_id=chunk_id.split(":")[0],
        text=text,
        content_hash=f"hash-{chunk_id}",
    )


class FakeOnnxSession:
    """Doble de sesión ONNX: devuelve scores decrecientes por longitud."""

    def run(self, output_names, input_feed):  # noqa: ANN001 - doble mínimo
        pairs = input_feed["pairs"]
        return [[float(len(text)) for _query, text in pairs]]


def test_onnx_reranker_con_dobles_reordena() -> None:
    reranker = OnnxCrossEncoderReranker(
        session=FakeOnnxSession(),
        tokenize_pairs=lambda pairs: {"pairs": pairs},
    )
    candidates = [
        make_chunk("d:c0001", "corto"),
        make_chunk("d:c0002", "un texto bastante mas largo"),
    ]
    result = reranker.rerank("malloc", candidates, top_k=2)
    assert [item.chunk_id for item in result] == ["d:c0002", "d:c0001"]


def test_onnx_reranker_sin_runtime_falla_sin_descargar() -> None:
    import importlib.util

    if importlib.util.find_spec("onnxruntime") is not None:
        pytest.skip("onnxruntime instalado en este entorno")
    with pytest.raises(RerankerUnavailable):
        OnnxCrossEncoderReranker()


def test_onnx_reranker_rechaza_scores_desajustados() -> None:
    class BadSession:
        def run(self, output_names, input_feed):  # noqa: ANN001
            return [[1.0]]

    reranker = OnnxCrossEncoderReranker(
        session=BadSession(), tokenize_pairs=lambda pairs: {"pairs": pairs}
    )
    candidates = [make_chunk("d:c0001", "uno"), make_chunk("d:c0002", "dos")]
    with pytest.raises(RerankerUnavailable):
        reranker.rerank("q", candidates, top_k=2)


def test_runner_solo_admite_split_dev() -> None:
    assert_dev_dataset(Path("evaluation/datasets/dev.jsonl"))
    with pytest.raises(RerankingEvalError):
        assert_dev_dataset(Path("evaluation/datasets/heldout.jsonl"))


def test_reranker_cross_encoder_bloqueado_en_preparacion() -> None:
    with pytest.raises(RerankingEvalError):
        make_reranker("cross-encoder")
    assert make_reranker("noop").name == "none"
    assert make_reranker("lexical").name == "lexical-overlap"


def test_evaluate_pool_rechaza_chunk_no_reconstruible() -> None:
    texts = {"d:c0001": make_chunk("d:c0001", "malloc y memoria")}
    rows = [
        {
            "task_id": "T1",
            "ranking": ["d:c9999"],
            "relevant_chunk_ids": ["d:c0001"],
        }
    ]
    with pytest.raises(RerankingEvalError):
        evaluate_pool(rows, {"T1": "malloc"}, texts, make_reranker("noop"))


def test_evaluate_pool_lexical_promueve_solapamiento() -> None:
    texts = {
        "d:c0001": make_chunk("d:c0001", "arrays e indices"),
        "d:c0002": make_chunk("d:c0002", "malloc libera memoria con free"),
    }
    rows = [
        {
            "task_id": "T1",
            "ranking": ["d:c0001", "d:c0002"],
            "relevant_chunk_ids": ["d:c0002"],
        }
    ]
    results = evaluate_pool(rows, {"T1": "malloc free"}, texts, make_reranker("lexical"))
    assert results[0]["reranked_chunk_ids"][0] == "d:c0002"
    assert results[0]["hit"]["1"] == 1.0


def test_reconstruccion_corpus_baseline_cubre_el_pool() -> None:
    from app.ingestion.loader import DocumentLoadError

    try:
        texts = reconstruct_chunk_texts()
    except DocumentLoadError:
        pytest.skip("Faltan documentos locales del corpus; ejecuta fetch_demo_corpus.py.")
    assert len(texts) == 360
    assert texts["gnu-c-reference-manual:c0000"].text
