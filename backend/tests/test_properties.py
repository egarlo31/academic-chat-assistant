"""Propiedades (Hypothesis): invariantes que deben valer para cualquier entrada."""

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.application.chat_service import Citation, validate_citations
from app.rag.bm25 import Bm25Index
from app.rag.embeddings import mean_pool_normalize
from evaluation.retrieval.fusion import reciprocal_rank_fusion

code_snippets = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd", "Po", "Sm", "Zs")),
    min_size=0,
    max_size=40,
)


def _citation(n: int) -> Citation:
    return Citation(n=n, chunk_id=f"c{n}", title="T", url="https://example.com", score=1.0)


@settings(max_examples=60, deadline=None)
@given(code_snippets)
def test_fenced_code_se_preserva_byte_a_byte(snippet: str):
    answer = f"Texto.\n\n```c\n{snippet}\n```\nFin [1]."
    cleaned, used = validate_citations(answer, [_citation(1)])
    assert f"```c\n{snippet}\n```" in cleaned
    assert [c.n for c in used] == [1]


@settings(max_examples=40, deadline=None)
@given(st.lists(st.integers(min_value=0, max_value=20), max_size=6))
def test_rrf_sin_duplicados_y_ordenado(rank_a: list[int]):
    ranked_a = [f"d{i}" for i in rank_a]
    ranked_b = [f"d{i}" for i in reversed(rank_a)]
    fused = reciprocal_rank_fusion([ranked_a, ranked_b], k=10)
    ids = [cid for cid, _ in fused]
    assert len(ids) == len(set(ids))
    scores = [score for _, score in fused]
    assert scores == sorted(scores, reverse=True)


@settings(max_examples=40, deadline=None)
@given(st.integers(min_value=1, max_value=8))
def test_bm25_sin_duplicados(n_docs: int):
    index = Bm25Index([f"documento {i} sobre punteros y memoria" for i in range(n_docs)])
    hits = index.search("punteros memoria", limit=min(3, n_docs))
    indexes = [h.index for h in hits]
    assert len(indexes) == len(set(indexes))
    assert all(0 <= i < n_docs for i in indexes)


@settings(max_examples=40, deadline=None)
@given(st.integers(min_value=1, max_value=6), st.integers(min_value=1, max_value=10))
def test_normalizacion_l2(n_rows: int, seq_len: int):
    rng = np.random.default_rng(42)
    tokens = rng.normal(size=(n_rows, seq_len, 768)).astype(np.float32)
    mask = np.ones((n_rows, seq_len), dtype=int)
    pooled = mean_pool_normalize(tokens, mask)
    assert pooled.shape == (n_rows, 768)
    assert np.allclose(np.linalg.norm(pooled, axis=1), 1.0, atol=1e-5)
