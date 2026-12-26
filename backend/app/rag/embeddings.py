"""Proveedores de embeddings intercambiables (Hugging Face por defecto).

- ``HuggingFaceOnnxEmbeddings``: modelo de pesos abiertos
  ``nomic-ai/nomic-embed-text-v1.5`` (revisión fijada) servido con ONNX
  Runtime en CPU. Sin servicios en el host: los pesos se descargan una
  vez a la caché persistente (``HF_HOME``/volumen Docker) y se reutilizan.
  Aplica los prefijos de tarea del modelo (``search_query:`` /
  ``search_document:``), pooling medio por máscara de atención y
  normalización L2. Dimensión esperada: 768.
- ``OllamaEmbeddingsProvider``: proveedor opcional histórico (Ollama en
  el host), conservado para compatibilidad y experimentos previos.

Ambos cumplen la interfaz ``langchain_core.embeddings.Embeddings``
(``embed_documents``/``embed_query`` y variantes async), por lo que la
ingesta y el retriever no dependen del proveedor concreto.
"""

from __future__ import annotations

import asyncio
import logging
import os
import threading
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
from langchain_core.embeddings import Embeddings

from app.config.settings import Settings
from app.config.settings import settings as default_settings

logger = logging.getLogger(__name__)

QUERY_PREFIX = "search_query: "
DOCUMENT_PREFIX = "search_document: "
EXPECTED_DIMENSION = 768
MAX_LENGTH = 512


class EmbeddingProviderError(RuntimeError):
    """El proveedor de embeddings no está disponible o no valida."""


def mean_pool_normalize(
    token_embeddings: np.ndarray, attention_mask: np.ndarray, *, expected_dim: int = EXPECTED_DIMENSION
) -> np.ndarray:
    """Pooling medio con máscara + normalización L2, con validación de dimensión."""
    if token_embeddings.ndim != 3:
        raise EmbeddingProviderError(f"Salida inesperada del modelo: shape={token_embeddings.shape}")
    if token_embeddings.shape[-1] != expected_dim:
        raise EmbeddingProviderError(
            f"Dimensión deembedding {token_embeddings.shape[-1]} != esperada {expected_dim}"
        )
    mask = attention_mask.astype(np.float32)[..., None]
    summed = (token_embeddings * mask).sum(axis=1)
    counts = mask.sum(axis=1)
    if np.any(counts == 0):
        raise EmbeddingProviderError("Secuencia sin tokens tras la tokenización.")
    pooled = summed / counts
    norms = np.linalg.norm(pooled, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise EmbeddingProviderError("Vector de embeddings nulo.")
    return (pooled / norms).astype(np.float32)


class EmbeddingProvider(Embeddings):
    """Contrato común: documentos con prefijo de documento, consultas con el de query."""

    model_id: str
    dimension: int


class HuggingFaceOnnxEmbeddings(EmbeddingProvider):
    """nomic-embed-text-v1.5 (ONNX, CPU) con sesión perezosa y caché persistente."""

    def __init__(
        self,
        *,
        model: str,
        revision: str,
        cache_dir: str,
        dimension: int = EXPECTED_DIMENSION,
        batch_size: int = 32,
    ) -> None:
        self._model = model
        self._revision = revision
        self._cache_dir = cache_dir
        self.model_id = f"{model}@{revision}"
        self.dimension = dimension
        self._batch_size = batch_size
        self._session = None
        self._tokenizer = None
        self._lock = threading.Lock()

    # -- carga perezosa (la primera llamada descarga a la caché si falta) --
    def _ensure_loaded(self) -> None:
        if self._session is not None:
            return
        with self._lock:
            if self._session is not None:
                return
            try:
                import onnxruntime as ort
                from huggingface_hub import hf_hub_download
                from tokenizers import Tokenizer
            except ImportError as exc:  # pragma: no cover - dependencia de despliegue
                raise EmbeddingProviderError(
                    "Faltan dependencias ONNX/HF (onnxruntime, tokenizers, huggingface-hub)."
                ) from exc
            cache_dir = os.environ.get("HF_HOME") or self._cache_dir
            Path(cache_dir).mkdir(parents=True, exist_ok=True)
            repo = self._model
            tokenizer_path = hf_hub_download(
                repo_id=repo, filename="tokenizer.json", revision=self._revision,
                cache_dir=cache_dir,
            )
            model_path = hf_hub_download(
                repo_id=repo, filename="onnx/model.onnx", revision=self._revision,
                cache_dir=cache_dir,
            )
            tokenizer = Tokenizer.from_file(tokenizer_path)
            tokenizer.enable_truncation(max_length=MAX_LENGTH)
            session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
            self._tokenizer = tokenizer
            self._session = session
            logger.info("Embeddings HF cargados: %s (caché en %s)", self.model_id, cache_dir)

    def _embed_prefixed(self, texts: Sequence[str], prefix: str) -> list[list[float]]:
        self._ensure_loaded()
        assert self._session is not None and self._tokenizer is not None
        results: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = list(texts[start : start + self._batch_size])
            encodings = self._tokenizer.encode_batch([prefix + t for t in batch])
            sequences = [enc.ids for enc in encodings]
            max_len = max(len(s) for s in sequences)
            input_ids = np.zeros((len(sequences), max_len), dtype=np.int64)
            attention = np.zeros_like(input_ids)
            for row, seq in enumerate(sequences):
                input_ids[row, : len(seq)] = seq
                attention[row, : len(seq)] = 1
            outputs = self._session.run(
                None,
                {
                    "input_ids": input_ids,
                    "token_type_ids": np.zeros_like(input_ids),
                    "attention_mask": attention,
                },
            )
            pooled = mean_pool_normalize(outputs[0], attention, expected_dim=self.dimension)
            norms = np.linalg.norm(pooled, axis=1)
            if not np.allclose(norms, 1.0, atol=1e-4):
                raise EmbeddingProviderError(f"Normalización L2 inválida (normas={norms}).")
            results.extend(pooled.tolist())
        return results

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return self._embed_prefixed(texts, DOCUMENT_PREFIX)

    def embed_query(self, text: str) -> list[float]:
        return self._embed_prefixed([text], QUERY_PREFIX)[0]

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        return await asyncio.to_thread(self.embed_documents, texts)

    async def aembed_query(self, text: str) -> list[float]:
        return await asyncio.to_thread(self.embed_query, text)

    def validate(self) -> None:
        """Sonda de arranque: descarga/carga y comprueba dimensión y normalización."""
        vector = self.embed_query("comprobación de embeddings")
        if len(vector) != self.dimension:
            raise EmbeddingProviderError(
                f"Dimensión {len(vector)} != esperada {self.dimension} para {self.model_id}"
            )
        norm = float(np.linalg.norm(np.asarray(vector, dtype=np.float32)))
        if abs(norm - 1.0) > 1e-3:
            raise EmbeddingProviderError(f"Vector no normalizado (norma={norm}).")


class OllamaEmbeddingsProvider(EmbeddingProvider):
    """Proveedor opcional histórico basado en Ollama (host)."""

    def __init__(self, *, model: str, base_url: str, dimension: int = EXPECTED_DIMENSION) -> None:
        from langchain_ollama import OllamaEmbeddings

        self._delegate = OllamaEmbeddings(model=model, base_url=base_url)
        self.model_id = model
        self.dimension = dimension

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._delegate.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._delegate.embed_query(text)

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._delegate.aembed_documents(texts)

    async def aembed_query(self, text: str) -> list[float]:
        return await self._delegate.aembed_query(text)


def build_embedding_provider(
    cfg: Optional[Settings] = None,
    *,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    ollama_base_url: Optional[str] = None,
) -> EmbeddingProvider:
    """Factory según configuración; Hugging Face es el proveedor por defecto."""
    cfg = cfg or default_settings
    name = (provider or cfg.embedding_provider).strip().lower()
    if name == "ollama":
        return OllamaEmbeddingsProvider(
            model=model or cfg.ollama_embedding_model,
            base_url=ollama_base_url or cfg.ollama_base_url,
            dimension=cfg.ollama_embedding_dimension,
        )
    if name in {"huggingface", "hf"}:
        return HuggingFaceOnnxEmbeddings(
            model=cfg.hf_embedding_model,
            revision=cfg.hf_embedding_revision,
            cache_dir=cfg.hf_cache_dir,
            dimension=cfg.hf_embedding_dimension,
            batch_size=cfg.embedding_batch_size,
        )
    raise EmbeddingProviderError(
        f"Proveedor de embeddings desconocido: {name!r} (usa 'huggingface' u 'ollama')."
    )
