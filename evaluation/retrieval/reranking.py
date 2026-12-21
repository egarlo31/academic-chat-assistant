"""Interfaz desacoplada de reranking.

E6 no se ejecutó: no hay un modelo cross-encoder local autorizado y descargar
uno requiere informar previamente tamaño, licencia y requisitos. Esta interfaz
permite evaluarlo más adelante sin tocar los endpoints.

Candidatos a evaluar (verificar tamaño/licencia antes de descargar):
- ``cross-encoder/ms-marco-MiniLM-L6-v2`` (ONNX int8: ver Fase 3.2)
- ``BAAI/bge-reranker-base``
- un modelo multilingüe si se prioriza español

No se afirma ningún tamaño ni licencia sin haberlo verificado.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from evaluation.retrieval.bm25 import tokenize
from evaluation.retrieval.diversity import RankedChunk


class RerankerUnavailable(RuntimeError):
    """El modelo o la dependencia del reranker no están disponibles."""


class Reranker(Protocol):
    name: str

    def rerank(
        self, query: str, candidates: list[RankedChunk], top_k: int
    ) -> list[RankedChunk]: ...


class NoOpReranker:
    name = "none"

    def rerank(
        self, query: str, candidates: list[RankedChunk], top_k: int
    ) -> list[RankedChunk]:
        return candidates[:top_k]


class LexicalOverlapReranker:
    """Reranker determinista por solapamiento de tokens (no es cross-encoder).

    Se usa como control experimental de bajo coste: si un cross-encoder no
    supera a este, no justifica su complejidad.
    """

    name = "lexical-overlap"

    def rerank(
        self, query: str, candidates: list[RankedChunk], top_k: int
    ) -> list[RankedChunk]:
        query_tokens = set(tokenize(query))
        scored = [
            (
                len(query_tokens & set(tokenize(candidate.text))) / (len(query_tokens) or 1),
                position,
                candidate,
            )
            for position, candidate in enumerate(candidates)
        ]
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [candidate for _, _, candidate in scored[:top_k]]


class CrossEncoderReranker:
    """Cross-encoder local; requiere ``sentence-transformers`` y el modelo.

    No se instanció en esta fase. Si faltan dependencias o modelo, falla con un
    mensaje explícito en lugar de degradar silenciosamente.
    """

    def __init__(self, model_name: str) -> None:
        try:
            from sentence_transformers import CrossEncoder  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - depende del entorno
            raise RerankerUnavailable(
                "sentence-transformers no está instalado; no se descarga automáticamente."
            ) from exc
        self.name = f"cross-encoder:{model_name}"
        self._model = CrossEncoder(model_name)

    def rerank(
        self, query: str, candidates: list[RankedChunk], top_k: int
    ) -> list[RankedChunk]:
        if not candidates:
            return []
        scores = self._model.predict([(query, candidate.text) for candidate in candidates])
        ordered = sorted(
            zip(scores, candidates), key=lambda item: float(item[0]), reverse=True
        )
        return [candidate for _, candidate in ordered[:top_k]]


class OnnxSession(Protocol):
    """Superficie mínima de una sesión ONNX Runtime (inyectable en tests)."""

    def run(self, output_names: Any, input_feed: dict[str, Any]) -> Any: ...


class OnnxCrossEncoderReranker:
    """Cross-encoder vía ONNX Runtime, sin descargar nada por sí mismo.

    Preparación de la Fase 3.2: la sesión y el tokenizador se inyectan, lo que
    permite probarlo con dobles. Sin inyección exige ``onnxruntime`` y una ruta
    local a un ``model.onnx`` ya presente; en cualquier otro caso falla con
    :class:`RerankerUnavailable` en lugar de descargar el modelo.
    """

    def __init__(
        self,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L6-v2",
        *,
        model_path: str | Path | None = None,
        session: OnnxSession | None = None,
        tokenize_pairs: Callable[[list[tuple[str, str]]], dict[str, Any]] | None = None,
    ) -> None:
        self.name = f"onnx-cross-encoder:{model_name}"
        if session is None or tokenize_pairs is None:
            session, tokenize_pairs = self._load_local_runtime(model_path)
        self._session = session
        self._tokenize_pairs = tokenize_pairs

    @staticmethod
    def _load_local_runtime(
        model_path: str | Path | None,
    ) -> tuple[OnnxSession, Callable[[list[tuple[str, str]]], dict[str, Any]]]:
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as exc:  # pragma: no cover - depende del entorno
            raise RerankerUnavailable(
                "onnxruntime/tokenizers no están instalados; no se descarga nada."
            ) from exc
        if model_path is None or not Path(model_path).exists():
            raise RerankerUnavailable(
                "Se requiere una ruta local a model.onnx; no se descarga el modelo."
            )
        path = Path(model_path)
        tokenizer_path = path.parent / "tokenizer.json"
        if not tokenizer_path.exists():
            raise RerankerUnavailable(
                f"Falta tokenizer.json junto al modelo local: {tokenizer_path}"
            )
        session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        editable = Tokenizer.from_file(str(tokenizer_path))
        from tokenizers import Truncation

        editable.truncation = Truncation(max_length=512)
        tokenizer = editable.compile()

        def tokenize_pairs(pairs: list[tuple[str, str]]) -> dict[str, Any]:
            encodings = tokenizer.encode_batch(list(pairs))
            max_length = max(len(e.ids) for e in encodings)
            input_ids = np.zeros((len(encodings), max_length), dtype=np.int64)
            attention = np.zeros((len(encodings), max_length), dtype=np.int64)
            token_types = np.zeros((len(encodings), max_length), dtype=np.int64)
            for row, encoding in enumerate(encodings):
                length = len(encoding.ids)
                input_ids[row, :length] = encoding.ids
                attention[row, :length] = encoding.attention_mask
                token_types[row, :length] = encoding.type_ids
            return {
                "input_ids": input_ids,
                "attention_mask": attention,
                "token_type_ids": token_types,
            }

        return session, tokenize_pairs  # pragma: no cover - ruta real de E11

    def rerank(
        self, query: str, candidates: list[RankedChunk], top_k: int
    ) -> list[RankedChunk]:
        if not candidates:
            return []
        pairs = [(query, candidate.text) for candidate in candidates]
        outputs = self._session.run(None, self._tokenize_pairs(pairs))
        raw_scores = outputs[0]
        if hasattr(raw_scores, "ravel"):  # numpy (n, 1) desde ONNX real
            raw_scores = raw_scores.ravel()
        scores = [float(value) for value in raw_scores]
        if len(scores) != len(candidates):
            raise RerankerUnavailable(
                f"El reranker devolvió {len(scores)} scores para {len(candidates)} candidatos."
            )
        ordered = sorted(
            zip(scores, candidates, range(len(candidates))),
            key=lambda item: (-item[0], item[2]),
        )
        return [candidate for _, candidate, _ in ordered[:top_k]]
