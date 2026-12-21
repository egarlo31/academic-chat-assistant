"""Pruebas de la ruta POST /api/v1/chat (Fase 2: API y contrato)."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import FakeLLMProvider, FakeRetriever
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.application import chat_service
from app.llm.exceptions import (
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.rag.exceptions import RetrievalError
from app.rag.retriever import RetrievedChunk
from app.routes.chat import router

URL = "/api/v1/chat"
PREGUNTA = {"message": "¿Qué es un puntero en C?"}


@pytest.fixture(autouse=True)
def top_k_fijo(monkeypatch: pytest.MonkeyPatch) -> None:
    """Evita que el .env local altere cuántos chunks se recuperan."""
    monkeypatch.setattr(chat_service, "RAG_TOP_K", 5)


def crear_cliente(llm: Any = None, retriever: Any = None) -> TestClient:
    """App mínima con la ruta real; no ejecuta el lifespan de main.py."""
    app = FastAPI()
    app.include_router(router)
    app.state.chat_service = chat_service.ChatService(
        llm or FakeLLMProvider(),
        retriever or FakeRetriever(),
    )
    return TestClient(app)


# CP-API-001
def test_respuesta_con_answer_y_sources(sample_chunks: list[RetrievedChunk]) -> None:
    client = crear_cliente(retriever=FakeRetriever(chunks=sample_chunks))

    response = client.post(URL, json=PREGUNTA)

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "respuesta simulada"
    assert body["sources"][0] == {
        "title": "Punteros en C",
        "url": "https://example.test/punteros",
        "score": 0.91,
    }


# CP-API-002 (actualizado Fase 7: sin evidencia se abstiene, sin llamar al LLM)
def test_respuesta_sin_resultados_se_abstiene() -> None:
    llm = FakeLLMProvider()
    client = crear_cliente(llm=llm, retriever=FakeRetriever(chunks=[]))

    response = client.post(URL, json=PREGUNTA)

    assert response.status_code == 200
    body = response.json()
    assert body["sources"] == [] and body["citations"] == []
    assert "documentación consultada no cubre" in body["answer"]
    assert llm.calls == []


# CP-API-003
def test_sources_se_propagan_uno_a_uno_y_en_orden() -> None:
    chunks = [
        RetrievedChunk(
            chunk_id=f"c{i}",
            text=f"texto {i}",
            score=round(0.9 - i * 0.1, 2),
            title=f"Fuente {i}",
            source_url=f"https://example.test/{i}",
            metadata={},
        )
        for i in range(5)
    ]
    client = crear_cliente(retriever=FakeRetriever(chunks=chunks))

    response = client.post(URL, json=PREGUNTA)

    assert response.status_code == 200
    assert response.json()["sources"] == [
        {"title": c.title, "url": c.source_url, "score": c.score} for c in chunks
    ]


# CP-API-004 y CP-API-005
@pytest.mark.parametrize(
    "mensaje",
    ["", "a" * 4001],
    ids=["CP-API-004-vacio", "CP-API-005-4001-caracteres"],
)
def test_mensaje_invalido_devuelve_422(mensaje: str) -> None:
    llm = FakeLLMProvider()
    retriever = FakeRetriever()
    client = crear_cliente(llm=llm, retriever=retriever)

    response = client.post(URL, json={"message": mensaje})

    assert response.status_code == 422
    assert llm.calls == []
    assert retriever.calls == []


# CP-API-006, 007, 008 y 010
@pytest.mark.parametrize(
    ("error", "codigo", "detalle"),
    [
        (LLMRateLimitError, 429, "El asistente está ocupado. Intenta de nuevo más tarde."),
        (LLMProviderError, 502, "No fue posible obtener una respuesta del asistente."),
        (LLMConfigurationError, 503, "El asistente no está configurado correctamente."),
        (LLMTimeoutError, 504, "El modelo tardó demasiado en responder."),
    ],
    ids=["CP-API-006", "CP-API-007", "CP-API-008", "CP-API-010"],
)
def test_errores_del_llm_se_mapean_a_http(
    error: type[Exception],
    codigo: int,
    detalle: str,
    sample_chunks: list[RetrievedChunk],
) -> None:
    client = crear_cliente(
        llm=FakeLLMProvider(error=error("secreto interno")),
        retriever=FakeRetriever(chunks=sample_chunks),
    )

    response = client.post(URL, json=PREGUNTA)

    assert response.status_code == codigo
    assert response.json() == {"detail": detalle}


# CP-API-009
def test_error_de_retrieval_devuelve_503_sin_llamar_al_llm() -> None:
    llm = FakeLLMProvider()
    retriever = FakeRetriever(error=RetrievalError("secreto interno"))
    client = crear_cliente(llm=llm, retriever=retriever)

    response = client.post(URL, json=PREGUNTA)

    assert response.status_code == 503
    assert response.json() == {
        "detail": "No fue posible consultar la documentación. Intenta más tarde."
    }
    assert llm.calls == []


# CP-API-011
def test_contrato_de_la_respuesta(sample_chunks: list[RetrievedChunk]) -> None:
    client = crear_cliente(retriever=FakeRetriever(chunks=sample_chunks))

    body = client.post(URL, json=PREGUNTA).json()

    assert set(body) == {"answer", "sources", "citations"}
    assert isinstance(body["answer"], str)
    assert isinstance(body["sources"], list)
    assert len(body["sources"]) == len(sample_chunks)
    for source in body["sources"]:
        assert set(source) == {"title", "url", "score"}
        assert isinstance(source["title"], str)
        assert isinstance(source["url"], str)
        assert isinstance(source["score"], float)


# CP-API-012
def test_sin_chat_service_devuelve_503() -> None:
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    response = client.post(URL, json=PREGUNTA)

    assert response.status_code == 503
    assert response.json() == {"detail": "El servicio de chat no está disponible."}
