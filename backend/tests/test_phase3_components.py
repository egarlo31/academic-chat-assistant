"""Componentes experimentales de Fase 3: BM25, RRF, diversidad y bootstrap."""

from __future__ import annotations

import pytest

from app.ingestion.models import DocumentManifestEntry
from evaluation.metrics.bootstrap import paired_bootstrap
from evaluation.retrieval.bm25 import BM25Index, tokenize
from evaluation.retrieval.diversity import (
    RankedChunk,
    apply_char_budget,
    cap_per_document,
    dedupe_by_content_hash,
    dedupe_near_duplicates,
    diversify,
    jaccard,
)
from evaluation.retrieval.expansion import (
    ChunkNode,
    context_stats,
    expand_neighbors,
    expand_parent_sections,
)
from evaluation.retrieval.filters import compiler_from_query, filter_entries_by_compiler
from evaluation.retrieval.fusion import reciprocal_rank_fusion
from evaluation.retrieval.reranking import (
    CrossEncoderReranker,
    LexicalOverlapReranker,
    NoOpReranker,
    RerankerUnavailable,
)

# --- tokenización y BM25 --------------------------------------------------


def test_tokenizacion_conserva_identificadores_y_operadores() -> None:
    assert tokenize("size_t my_var") == ["size_t", "my_var"]
    tokens = tokenize("int *p = &x; a->b << 2")
    assert {"int", "p", "x", "a", "b", "->", "<<", "2"} <= set(tokens)


def test_bm25_ordena_por_relevancia_lexica() -> None:
    index = BM25Index(
        {
            "d1": "pointer arithmetic and arrays",
            "d2": "malloc and free for dynamic memory",
            "d3": "pointer to pointer declaration",
        }
    )
    assert index.search("pointer")[0].document_id in {"d1", "d3"}
    assert index.search("malloc")[0].document_id == "d2"


def test_bm25_no_aplica_stemming() -> None:
    index = BM25Index({"d1": "pointer arithmetic"})
    assert index.search("pointers") == []
    assert index.search("pointer")


def test_bm25_consulta_vacia_y_limite() -> None:
    index = BM25Index({"d1": "pointer", "d2": "array"})
    assert index.search("") == []
    assert len(index.search("pointer array", k=1)) == 1


def test_bm25_parametros_invalidos() -> None:
    with pytest.raises(ValueError):
        BM25Index({"d1": "x"}, k1=0)
    with pytest.raises(ValueError):
        BM25Index({"d1": "x"}, b=1.5)


# --- RRF ------------------------------------------------------------------


def test_rrf_fusiona_y_desempata_por_id() -> None:
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["b", "a", "d"]], k=60)
    assert [item for item, _ in fused] == ["a", "b", "c", "d"]
    assert fused[0][1] == pytest.approx(1 / 61 + 1 / 62)


def test_rrf_pondera_rankings() -> None:
    fused = reciprocal_rank_fusion([["a", "b"], ["b", "a"]], k=60, weights=[1.0, 0.0])
    assert [item for item, _ in fused] == ["a", "b"]


def test_rrf_colapsa_duplicados_del_mismo_ranking() -> None:
    fused = reciprocal_rank_fusion([["a", "a", "b"]], k=60)
    assert [item for item, _ in fused] == ["a", "b"]
    assert fused[1][1] == pytest.approx(1 / 62)


def test_rrf_parametros_invalidos() -> None:
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"]], k=0)
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([["a"], ["b"]], weights=[1.0])


# --- diversidad -----------------------------------------------------------


def make_chunk(chunk_id: str, document_id: str, text: str, content_hash: str) -> RankedChunk:
    return RankedChunk(
        chunk_id=chunk_id,
        document_id=document_id,
        text=text,
        content_hash=content_hash,
    )


@pytest.fixture
def chunks() -> list[RankedChunk]:
    return [
        make_chunk("c1", "d1", "alpha beta", "h1"),
        make_chunk("c2", "d1", "alpha beta", "h1"),
        make_chunk("c3", "d1", "alpha beta gamma", "h2"),
        make_chunk("c4", "d2", "delta", "h3"),
    ]


def test_dedupe_por_hash(chunks: list[RankedChunk]) -> None:
    assert [item.chunk_id for item in dedupe_by_content_hash(chunks)] == ["c1", "c3", "c4"]


def test_jaccard() -> None:
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0
    assert jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)
    assert jaccard(set(), set()) == 1.0


def test_dedupe_casi_duplicados(chunks: list[RankedChunk]) -> None:
    result = dedupe_near_duplicates(chunks, threshold=0.5)
    assert [item.chunk_id for item in result] == ["c1", "c4"]


def test_cap_por_documento(chunks: list[RankedChunk]) -> None:
    assert [item.chunk_id for item in cap_per_document(chunks, max_per_document=1)] == [
        "c1",
        "c4",
    ]


def test_presupuesto_de_caracteres(chunks: list[RankedChunk]) -> None:
    assert [item.chunk_id for item in apply_char_budget(chunks, max_chars=12)] == ["c1"]


def test_diversify_combina_estrategias(chunks: list[RankedChunk]) -> None:
    result = diversify(
        chunks,
        near_duplicate_threshold=0.5,
        max_per_document=1,
        max_chars=100,
    )
    assert [item.chunk_id for item in result] == ["c1", "c4"]


def test_diversidad_parametros_invalidos(chunks: list[RankedChunk]) -> None:
    with pytest.raises(ValueError):
        dedupe_near_duplicates(chunks, threshold=2)
    with pytest.raises(ValueError):
        cap_per_document(chunks, max_per_document=0)
    with pytest.raises(ValueError):
        apply_char_budget(chunks, max_chars=0)


# --- bootstrap ------------------------------------------------------------


def test_bootstrap_todas_positivas() -> None:
    result = paired_bootstrap([0.1] * 10, n_resamples=200, seed=7)
    assert result["mean_difference"] == pytest.approx(0.1)
    assert result["ci_low"] == pytest.approx(0.1)
    assert result["ci_high"] == pytest.approx(0.1)
    assert result["p_value"] == pytest.approx(1 / 201)


def test_bootstrap_mixto_incluye_cero() -> None:
    result = paired_bootstrap([-0.2, 0.2] * 5, n_resamples=500, seed=7)
    assert result["mean_difference"] == pytest.approx(0.0)
    assert result["ci_low"] <= 0 <= result["ci_high"]
    assert result["p_value"] > 0.5


def test_bootstrap_determinista() -> None:
    differences = [0.1, -0.05, 0.3, 0.0, 0.2]
    assert paired_bootstrap(differences, seed=1) == paired_bootstrap(differences, seed=1)


def test_bootstrap_un_solo_caso() -> None:
    result = paired_bootstrap([0.3])
    assert result["mean_difference"] == 0.3
    assert result["ci_low"] is None
    assert result["p_value"] is None


def test_bootstrap_vacio() -> None:
    with pytest.raises(ValueError):
        paired_bootstrap([])


# --- filtros y reranking ------------------------------------------------


def test_compiler_from_query() -> None:
    assert compiler_from_query("¿Qué opción de GCC selecciona C11?") == "GCC"
    assert compiler_from_query("¿Cómo detecta clang este UB?") == "Clang"
    assert compiler_from_query("¿Qué hace malloc?") is None


def test_filtro_por_compilador() -> None:
    documents = [
        DocumentManifestEntry(
            document_id="gcc-doc", title="GCC", compiler="GCC", relative_path="gcc.html"
        ),
        DocumentManifestEntry(
            document_id="clang-doc", title="Clang", compiler="Clang", relative_path="clang.html"
        ),
    ]
    entries = [{"document_id": "gcc-doc"}, {"document_id": "clang-doc"}]

    filtered, compiler = filter_entries_by_compiler(
        entries, query="¿Qué dice GCC de -std=c11?", documents=documents
    )
    assert compiler == "GCC"
    assert [item["document_id"] for item in filtered] == ["gcc-doc"]

    unchanged, compiler = filter_entries_by_compiler(
        entries, query="¿Qué es malloc?", documents=documents
    )
    assert compiler is None
    assert unchanged == entries


def test_noop_reranker() -> None:
    candidates = [
        make_chunk("c1", "d1", "uno", "h1"),
        make_chunk("c2", "d2", "dos", "h2"),
    ]
    assert NoOpReranker().rerank("q", candidates, top_k=1) == candidates[:1]


def test_reranker_lexico_reordena() -> None:
    candidates = [
        make_chunk("c1", "d1", "array indexing", "h1"),
        make_chunk("c2", "d2", "malloc and free memory", "h2"),
    ]
    result = LexicalOverlapReranker().rerank("malloc free", candidates, top_k=2)
    assert [item.chunk_id for item in result] == ["c2", "c1"]


def test_cross_encoder_no_disponible_falla_explicitamente() -> None:
    import importlib.util

    if importlib.util.find_spec("sentence_transformers") is not None:
        pytest.skip("sentence-transformers instalado: la descarga del modelo no es automática.")
    with pytest.raises(RerankerUnavailable):
        CrossEncoderReranker("cross-encoder/ms-marco-MiniLM-L-6-v2")


# --- expansión de contexto ----------------------------------------------


def make_node(
    chunk_id: str,
    document_id: str,
    chunk_index: int,
    *,
    section: str | None = None,
    version: str | None = "v1",
    content_hash: str | None = None,
) -> ChunkNode:
    return ChunkNode(
        chunk_id=chunk_id,
        document_id=document_id,
        document_version=version,
        chunk_index=chunk_index,
        section=section,
        text=f"texto de {chunk_id}",
        content_hash=content_hash or chunk_id,
    )


def test_vecinos_no_cruzan_documento_ni_version() -> None:
    chunks = [
        make_node("d1:c0", "d1", 0),
        make_node("d1:c1", "d1", 1),
        make_node("d1:c2", "d1", 2),
        make_node("d1v2:c2", "d1", 2, version="v2"),
        make_node("d2:c2", "d2", 2),
    ]
    result = expand_neighbors([chunks[1]], chunks, window=1)
    assert [node.chunk_id for node in result] == ["d1:c1", "d1:c0", "d1:c2"]


def test_vecinos_ventana_dos() -> None:
    chunks = [make_node(f"d1:c{i}", "d1", i) for i in range(5)]
    result = expand_neighbors([chunks[2]], chunks, window=2)
    assert {node.chunk_id for node in result} == {"d1:c0", "d1:c1", "d1:c2", "d1:c3", "d1:c4"}


def test_vecinos_parametro_invalido() -> None:
    with pytest.raises(ValueError):
        expand_neighbors([], [], window=-1)


def test_parent_child_agrupa_por_seccion() -> None:
    chunks = [
        make_node("a0", "d1", 0, section="A"),
        make_node("a1", "d1", 1, section="A"),
        make_node("b2", "d1", 2, section="B"),
        make_node("sin3", "d1", 3, section=None),
    ]
    result = expand_parent_sections([chunks[0], chunks[2], chunks[3]], chunks)
    assert [node.chunk_id for node in result] == ["a0", "a1", "b2", "sin3"]


def test_parent_child_respeta_presupuesto() -> None:
    chunks = [make_node(f"a{i}", "d1", i, section="A") for i in range(3)]
    result = expand_parent_sections([chunks[0]], chunks, max_chars=20)
    assert len(result) == 1


def test_context_stats_redundancia() -> None:
    chunks = [
        make_node("c1", "d1", 0, content_hash="h1"),
        make_node("c2", "d1", 1, content_hash="h1"),
        make_node("c3", "d2", 2, content_hash="h2"),
    ]
    stats = context_stats(chunks)
    assert stats["chunks"] == 3
    assert stats["unique_documents"] == 2
    assert stats["unique_content_hashes"] == 2
    assert stats["redundancy"] == pytest.approx(1 - 2 / 3, abs=1e-4)
    assert context_stats([])["chunks"] == 0
