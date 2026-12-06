from __future__ import annotations

from typing import Any

import pytest

from app.application.chat_service import ChatService
from app.config.settings import RAG_TOP_K
from app.llm.providers.groq import GroqProvider
from app.rag.retriever import PostgresRetriever, RetrievedChunk


async def test_fake_llm_provider_cumple_el_contrato(fake_llm_provider: Any) -> None:
    answer = await fake_llm_provider.generate([{"role": "user", "content": "hola"}])

    assert answer == "respuesta simulada"
    assert fake_llm_provider.calls[0]["messages"] == [{"role": "user", "content": "hola"}]


async def test_fake_retriever_devuelve_chunks(
    fake_retriever: Any,
    sample_chunks: list[RetrievedChunk],
) -> None:
    chunks = await fake_retriever.retrieve("punteros", limit=2)

    assert chunks == sample_chunks
    assert fake_retriever.calls == [{"query": "punteros", "limit": 2}]


async def test_chat_service_funciona_con_dobles(
    fake_llm_provider: Any,
    fake_retriever: Any,
    sample_chunks: list[RetrievedChunk],
) -> None:
    service = ChatService(fake_llm_provider, fake_retriever)

    answer = await service.ask("¿Qué es un puntero?")

    assert answer.answer == "respuesta simulada"
    assert fake_retriever.calls == [
        {"query": "¿Qué es un puntero?", "limit": RAG_TOP_K}
    ]
    system_message = fake_llm_provider.calls[0]["messages"][0]["content"]
    assert sample_chunks[0].text in system_message


async def test_postgres_retriever_mapea_y_ordena_resultados(
    fake_vector_store,
) -> None:
    retriever = object.__new__(PostgresRetriever)
    retriever.vector_store = fake_vector_store

    chunks = await retriever.retrieve("memoria", limit=2)

    assert [chunk.chunk_id for chunk in chunks] == ["chunk-1", "chunk-2"]
    assert [chunk.score for chunk in chunks] == [0.91, 0.72]
    assert fake_vector_store.calls == [{"query": "memoria", "k": 2}]


async def test_groq_provider_usa_cliente_simulado(
    fake_groq_client: Any,
) -> None:
    provider = object.__new__(GroqProvider)
    provider.client = fake_groq_client
    provider.model = "modelo-de-prueba"
    provider.max_retries = 0

    answer = await provider.generate([{"role": "user", "content": "hola"}])

    assert answer == "respuesta simulada"
    assert fake_groq_client.calls[0]["model"] == "modelo-de-prueba"
    assert fake_groq_client.calls[0]["messages"] == [{"role": "user", "content": "hola"}]


async def test_groq_provider_cierra_el_cliente_simulado(
    fake_groq_client: Any,
) -> None:
    provider = object.__new__(GroqProvider)
    provider.client = fake_groq_client

    await provider.close()

    assert fake_groq_client.closed is True


@pytest.mark.smoke
def test_schemas_validan_mensaje() -> None:
    from app.schemas.chat import ChatRequest

    request = ChatRequest(message="  hola  ")

    assert request.message == "hola"
