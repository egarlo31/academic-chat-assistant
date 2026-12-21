"""Unit tests del proveedor de embeddings (sin descargar el modelo real)."""

from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.config.settings import Settings
from app.rag.embeddings import (
    DOCUMENT_PREFIX,
    QUERY_PREFIX,
    EmbeddingProviderError,
    HuggingFaceOnnxEmbeddings,
    build_embedding_provider,
    mean_pool_normalize,
)


def test_mean_pool_normalize_dimensiones_y_normas():
    rng = np.random.default_rng(0)
    tokens = rng.normal(size=(2, 5, 768)).astype(np.float32)
    mask = np.array([[1, 1, 1, 0, 0], [1, 1, 0, 0, 0]])
    pooled = mean_pool_normalize(tokens, mask)
    assert pooled.shape == (2, 768)
    assert np.allclose(np.linalg.norm(pooled, axis=1), 1.0, atol=1e-5)


def test_mean_pool_normalize_rechaza_dimension_incorrecta():
    tokens = np.zeros((1, 3, 128), dtype=np.float32)
    with pytest.raises(EmbeddingProviderError):
        mean_pool_normalize(tokens, np.ones((1, 3)))


def test_prefijos_de_tarea():
    assert QUERY_PREFIX == "search_query: "
    assert DOCUMENT_PREFIX == "search_document: "


def test_factory_hf_por_defecto_es_perezoso():
    cfg = Settings(_env_file=None, hf_cache_dir="/tmp/hf-cache-test")
    provider = build_embedding_provider(cfg)
    assert isinstance(provider, HuggingFaceOnnxEmbeddings)
    assert provider.model_id == "nomic-ai/nomic-embed-text-v1.5@" + cfg.hf_embedding_revision
    assert provider.dimension == 768
    assert provider._session is None  # no descarga al construir


def test_factory_ollama_opcional():
    cfg = Settings(_env_file=None)
    with patch("langchain_ollama.OllamaEmbeddings"):
        provider = build_embedding_provider(cfg, provider="ollama")
    assert provider.model_id == cfg.ollama_embedding_model


def test_resolucion_coleccion_hf_no_sobrescribe_historica():
    cfg_hf = Settings(_env_file=None, pg_vector_collection="tutor_c")
    assert cfg_hf.resolve_collection_name() == "tutor_c_hf_v15"
    cfg_ollama = Settings(
        _env_file=None, embedding_provider="ollama", pg_vector_collection="tutor_c"
    )
    assert cfg_ollama.resolve_collection_name() == "tutor_c"


def test_modelo_efectivo_incluye_revision_fijada():
    cfg = Settings(_env_file=None)
    assert cfg.effective_embedding_model.endswith("@" + cfg.hf_embedding_revision)
    assert cfg.effective_embedding_dimension == 768


def test_hf_embed_con_sesion_mock():
    provider = HuggingFaceOnnxEmbeddings(
        model="nomic-ai/nomic-embed-text-v1.5", revision="r", cache_dir="/tmp/x", batch_size=2
    )
    session = MagicMock()
    session.run.return_value = [np.random.default_rng(1).normal(size=(2, 3, 768)).astype(np.float32)]
    tokenizer = MagicMock()
    encoding = MagicMock()
    encoding.ids = [101, 5, 102]
    tokenizer.encode_batch.return_value = [encoding, encoding]
    provider._session = session
    provider._tokenizer = tokenizer

    docs = provider.embed_documents(["a", "b"])
    assert len(docs) == 2 and len(docs[0]) == 768
    sent = tokenizer.encode_batch.call_args[0][0]
    assert all(t.startswith(DOCUMENT_PREFIX) for t in sent)

    session.run.return_value = [np.random.default_rng(2).normal(size=(1, 3, 768)).astype(np.float32)]
    tokenizer.encode_batch.return_value = [encoding]
    query = provider.embed_query("hola")
    assert len(query) == 768
    assert tokenizer.encode_batch.call_args[0][0][0].startswith(QUERY_PREFIX)
