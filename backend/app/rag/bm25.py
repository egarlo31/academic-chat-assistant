"""BM25-Okapi mínimo para el corpus de demostración (Fase 8).

Tokenizador conservador para C: conserva identificadores completos
(`malloc`, `free`, `std_including`...) sin stemming, igual que el índice de
evaluación de la Fase 3. Sin dependencias externas: el corpus es pequeño y
el índice se construye una vez por proceso desde PostgreSQL.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

_TOKEN_RE = re.compile(r"[a-z0-9_][a-z0-9_+\-]*", re.IGNORECASE)


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


@dataclass(frozen=True)
class Bm25Hit:
    index: int
    score: float


class Bm25Index:
    def __init__(self, documents: list[str], *, k1: float = 1.5, b: float = 0.75) -> None:
        self._k1 = k1
        self._b = b
        self._tokenized = [tokenize(doc) for doc in documents]
        self._doc_len = [len(tokens) for tokens in self._tokenized]
        self._avg_len = sum(self._doc_len) / len(self._doc_len) if self._doc_len else 0.0
        self._freqs = [Counter(tokens) for tokens in self._tokenized]
        df: Counter[str] = Counter()
        for freq in self._freqs:
            df.update(freq.keys())
        n_docs = len(documents)
        self._idf = {
            term: math.log(1.0 + (n_docs - count + 0.5) / (count + 0.5))
            for term, count in df.items()
        }

    def search(self, query: str, *, limit: int) -> list[Bm25Hit]:
        if not self._tokenized or self._avg_len == 0:
            return []
        scores = [0.0] * len(self._tokenized)
        for term in set(tokenize(query)):
            idf = self._idf.get(term)
            if idf is None:
                continue
            for idx, freq in enumerate(self._freqs):
                tf = freq.get(term, 0)
                if not tf:
                    continue
                denom = tf + self._k1 * (
                    1.0 - self._b + self._b * self._doc_len[idx] / self._avg_len
                )
                scores[idx] += idf * (tf * (self._k1 + 1.0)) / denom
        hits = [Bm25Hit(index=i, score=s) for i, s in enumerate(scores) if s > 0]
        hits.sort(key=lambda hit: (-hit.score, hit.index))
        return hits[:limit]
