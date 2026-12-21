"""BM25 para recuperación léxica de documentación C.

Decisiones de tokenización:
- los identificadores conservan guiones bajos (``size_t``, ``my_var``);
- no hay stemming ni eliminación de stopwords: ``pointer`` y ``pointers`` son
  términos distintos y ``for`` puede ser una keyword relevante;
- los operadores y signos se conservan como tokens (``->``, ``<<``, ``==``).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterable

TOKEN_PATTERN = re.compile(
    r"[A-Za-z_][A-Za-z0-9_]*"  # identificadores y keywords
    r"|\d+(?:\.\d+)?"  # números
    r"|==|!=|<=|>=|->|\+\+|--|<<|>>|&&|\|\|"  # operadores compuestos
    r"|[^\s\w]"  # operadores/puntuación de un carácter
)


def tokenize(text_value: str) -> list[str]:
    """Tokens en minúsculas conservando información relevante de C."""

    return [token.lower() for token in TOKEN_PATTERN.findall(text_value)]


@dataclass(frozen=True)
class BM25Hit:
    document_id: str
    score: float


class BM25Index:
    """Índice BM25 Okapi en memoria sobre un conjunto de textos."""

    def __init__(
        self,
        documents: dict[str, str],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("Parámetros BM25 inválidos: k1 > 0 y 0 <= b <= 1.")
        self._ids = sorted(documents)
        self._k1 = k1
        self._b = b
        self._tokens = {doc_id: tokenize(documents[doc_id]) for doc_id in self._ids}
        self._term_freqs = {
            doc_id: Counter(tokens) for doc_id, tokens in self._tokens.items()
        }
        self._lengths = {doc_id: len(tokens) for doc_id, tokens in self._tokens.items()}
        self._avg_length = (
            sum(self._lengths.values()) / len(self._lengths) if self._lengths else 0.0
        )
        self._document_freq: Counter[str] = Counter()
        for tokens in self._tokens.values():
            self._document_freq.update(set(tokens))

    def idf(self, term: str) -> float:
        total = len(self._ids)
        df = self._document_freq.get(term, 0)
        return math.log(1 + (total - df + 0.5) / (df + 0.5))

    def score(self, document_id: str, query_tokens: Iterable[str]) -> float:
        frequencies = self._term_freqs[document_id]
        length = self._lengths[document_id]
        total = 0.0
        for term in query_tokens:
            term_frequency = frequencies.get(term, 0)
            if not term_frequency:
                continue
            denominator = term_frequency + self._k1 * (
                1 - self._b + self._b * length / (self._avg_length or 1.0)
            )
            total += self.idf(term) * term_frequency * (self._k1 + 1) / denominator
        return total

    def search(self, query: str, k: int = 10) -> list[BM25Hit]:
        query_tokens = tokenize(query)
        if not query_tokens or k <= 0:
            return []
        scored = [
            BM25Hit(document_id=doc_id, score=round(self.score(doc_id, query_tokens), 8))
            for doc_id in self._ids
        ]
        scored.sort(key=lambda hit: (-hit.score, hit.document_id))
        return [hit for hit in scored if hit.score > 0][:k]

    def document_ids(self) -> list[str]:
        return list(self._ids)
