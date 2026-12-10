"""Pruebas de GroqProvider (Fase 5). No realizan peticiones de red."""

from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import SecretStr
from groq import APIConnectionError, APIStatusError, APITimeoutError, RateLimitError

from app.config.settings import settings
from app.llm.exceptions import (
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMTimeoutError,
)
from app.llm.providers import groq as groq_module
from conftest import groq_response

MENSAJES = [{"role": "user", "content": "¿Qué es un puntero en C?"}]
PETICION = httpx.Request("POST", "https://example.test/chat")


def error_http(clase: type[Exception], codigo: int) -> Exception:
    respuesta = httpx.Response(codigo, request=PETICION)
    return clase("error simulado", response=respuesta, body=None)


@pytest.fixture
def cliente(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Sustituye AsyncGroq por un cliente falso."""
    falso = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock())),
        close=AsyncMock(),
    )
    monkeypatch.setattr(settings, "groq_api_key", SecretStr("clave-de-prueba"))
    monkeypatch.setattr(groq_module, "AsyncGroq", lambda **kwargs: falso)
    return falso


@pytest.fixture
def espera(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Evita esperar de verdad durante el backoff."""
    falsa = AsyncMock()
    monkeypatch.setattr(groq_module.asyncio, "sleep", falsa)
    return falsa


@pytest.fixture
def proveedor(cliente: SimpleNamespace) -> groq_module.GroqProvider:
    provider = groq_module.GroqProvider()
    provider.max_retries = 2
    return provider


# CP-LLM-001
async def test_exito_devuelve_texto_sin_espacios(proveedor, cliente, espera) -> None:
    cliente.chat.completions.create.return_value = groq_response("  respuesta  ")

    assert await proveedor.generate(MENSAJES) == "respuesta"
    assert cliente.chat.completions.create.await_count == 1
    espera.assert_not_awaited()


# CP-LLM-002
async def test_429_y_luego_exito(proveedor, cliente, espera) -> None:
    cliente.chat.completions.create.side_effect = [
        error_http(RateLimitError, 429),
        groq_response("OK"),
    ]

    assert await proveedor.generate(MENSAJES) == "OK"
    assert cliente.chat.completions.create.await_count == 2
    assert espera.await_count == 1


# CP-LLM-003, 004, 006 y 012
@pytest.mark.parametrize(
    ("error", "esperada"),
    [
        (error_http(RateLimitError, 429), LLMRateLimitError),
        (error_http(APIStatusError, 500), LLMProviderError),
        (APITimeoutError(request=PETICION), LLMTimeoutError),
        (APIConnectionError(request=PETICION), LLMProviderError),
    ],
    ids=["CP-LLM-003", "CP-LLM-004", "CP-LLM-006", "CP-LLM-012"],
)
async def test_error_persistente_agota_reintentos(
    proveedor, cliente, espera, error, esperada
) -> None:
    cliente.chat.completions.create.side_effect = error

    with pytest.raises(esperada):
        await proveedor.generate(MENSAJES)

    assert cliente.chat.completions.create.await_count == 3
    assert espera.await_count == 2


# CP-LLM-005
async def test_error_400_no_se_reintenta(proveedor, cliente, espera) -> None:
    cliente.chat.completions.create.side_effect = error_http(APIStatusError, 400)

    with pytest.raises(LLMProviderError):
        await proveedor.generate(MENSAJES)

    assert cliente.chat.completions.create.await_count == 1
    espera.assert_not_awaited()


# CP-LLM-007, 008 y 009
@pytest.mark.parametrize(
    "respuesta",
    [SimpleNamespace(choices=[]), groq_response(""), groq_response(None)],
    ids=["CP-LLM-007", "CP-LLM-008", "CP-LLM-009"],
)
async def test_respuesta_invalida(proveedor, cliente, espera, respuesta) -> None:
    cliente.chat.completions.create.return_value = respuesta

    with pytest.raises(LLMProviderError):
        await proveedor.generate(MENSAJES)

    assert cliente.chat.completions.create.await_count == 1
    espera.assert_not_awaited()


# CP-LLM-010
async def test_close_cierra_el_cliente_una_vez(proveedor, cliente) -> None:
    await proveedor.close()

    cliente.close.assert_awaited_once()


# CP-LLM-011
def test_sin_api_key_falla_la_configuracion(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "groq_api_key", None)

    with pytest.raises(LLMConfigurationError):
        groq_module.GroqProvider()


# Rend01-LLM
async def test_rend01_llm_sobrecarga_del_proveedor(proveedor, cliente) -> None:
    cliente.chat.completions.create.return_value = groq_response("OK")

    inicio = time.perf_counter()
    for _ in range(100):
        await proveedor.generate(MENSAJES)
    promedio = (time.perf_counter() - inicio) / 100

    print(f"\nRend01-LLM promedio={promedio * 1000:.3f} ms")
    assert promedio < 3


# Estres01-LLM
async def test_estres01_llm_500_llamadas_concurrentes(proveedor, cliente) -> None:
    cliente.chat.completions.create.return_value = groq_response("OK")

    inicio = time.perf_counter()
    resultados = await asyncio.gather(
        *(proveedor.generate(MENSAJES) for _ in range(500)),
        return_exceptions=True,
    )
    total = time.perf_counter() - inicio

    exitos = resultados.count("OK")
    print(f"\nEstres01-LLM exito={exitos}/500 total={total * 1000:.1f} ms")
    assert exitos >= 475
    assert total < 4


# Auto01-LLM
async def test_auto01_llm_recuperacion_y_cierre(proveedor, cliente, espera) -> None:
    cliente.chat.completions.create.side_effect = [
        APITimeoutError(request=PETICION),
        error_http(APIStatusError, 503),
        groq_response("recuperado"),
    ]

    assert await proveedor.generate(MENSAJES) == "recuperado"
    await proveedor.close()

    assert espera.await_count == 2
    cliente.close.assert_awaited_once()
