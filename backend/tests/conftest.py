from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.llm.base import LLMProvider
from app.rag.retriever import DocumentRetriever, RetrievedChunk


class FakeLLMProvider(LLMProvider):
    """Proveedor LLM controlado para pruebas sin red."""

    def __init__(self, answer: str = "respuesta simulada", error: Exception | None = None) -> None:
        self.answer = answer
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def generate(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 800,
    ) -> str:
        self.calls.append(
            {
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
        )
        if self.error is not None:
            raise self.error
        return self.answer


class FakeRetriever(DocumentRetriever):
    """Retriever controlado que devuelve chunks o un error configurado."""

    def __init__(
        self,
        chunks: list[RetrievedChunk] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.chunks = list(chunks or [])
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def retrieve(self, query: str, limit: int = 3) -> list[RetrievedChunk]:
        self.calls.append({"query": query, "limit": limit})
        if self.error is not None:
            raise self.error
        return self.chunks[:limit]


class FakeDocument:
    """Documento mínimo compatible con el resultado de LangChain."""

    def __init__(self, page_content: str, metadata: dict[str, Any] | None = None) -> None:
        self.page_content = page_content
        self.metadata = metadata or {}


class FakeVectorStore:
    """Vector store falso para probar el mapeo del retriever."""

    def __init__(
        self,
        results: list[tuple[FakeDocument, float]] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.results = list(results or [])
        self.error = error
        self.calls: list[dict[str, Any]] = []

    async def asimilarity_search_with_score(
        self,
        query: str,
        k: int = 4,
    ) -> list[tuple[FakeDocument, float]]:
        self.calls.append({"query": query, "k": k})
        if self.error is not None:
            raise self.error
        return self.results[:k]


def groq_response(content: str) -> SimpleNamespace:
    """Construye una respuesta con la forma que consume GroqProvider."""

    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content),
            )
        ]
    )


class FakeGroqClient:
    """Cliente Groq simulado; no realiza peticiones de red."""

    def __init__(
        self,
        contents: list[str] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.contents = list(contents or ["respuesta simulada"])
        self.error = error
        self.calls: list[dict[str, Any]] = []
        self.closed = False
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create),
        )

    async def _create(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        content = self.contents.pop(0) if len(self.contents) > 1 else self.contents[0]
        return groq_response(content)

    async def close(self) -> None:
        self.closed = True


@pytest.fixture
def sample_chunk_data() -> list[dict[str, Any]]:
    return [
        {
            "chunk_id": "chunk-1",
            "text": "Un puntero almacena la dirección de memoria de otro objeto.",
            "score": 0.91,
            "title": "Punteros en C",
            "source_url": "https://example.test/punteros",
            "metadata": {
                "language": "C",
                "language_standard": "C11",
                "review_status": "reviewed",
            },
        },
        {
            "chunk_id": "chunk-2",
            "text": "malloc reserva memoria dinámica en el heap.",
            "score": 0.72,
            "title": "Memoria dinámica en C",
            "source_url": "https://example.test/malloc",
            "metadata": {
                "language": "C",
                "language_standard": "C11",
                "review_status": "reviewed",
            },
        },
    ]


@pytest.fixture
def sample_chunks(sample_chunk_data: list[dict[str, Any]]) -> list[RetrievedChunk]:
    return [RetrievedChunk(**item) for item in sample_chunk_data]


@pytest.fixture
def sample_chat_response() -> dict[str, str]:
    return {"answer": "respuesta simulada"}


@pytest.fixture
def fake_llm_provider() -> FakeLLMProvider:
    return FakeLLMProvider()


@pytest.fixture
def fake_retriever(sample_chunks: list[RetrievedChunk]) -> FakeRetriever:
    return FakeRetriever(chunks=sample_chunks)


@pytest.fixture
def fake_vector_store(sample_chunk_data: list[dict[str, Any]]) -> FakeVectorStore:
    results = [
        (
            FakeDocument(
                page_content=item["text"],
                metadata={
                    "chunk_id": item["chunk_id"],
                    "title": item["title"],
                    "source": item["source_url"],
                    **item["metadata"],
                },
            ),
            distance,
        )
        for item, distance in zip(sample_chunk_data, (0.09, 0.28))
    ]
    return FakeVectorStore(results=results)


@pytest.fixture
def fake_groq_client() -> FakeGroqClient:
    return FakeGroqClient(contents=["respuesta simulada"])
