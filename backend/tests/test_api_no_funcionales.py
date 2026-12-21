"""Pruebas de rendimiento, estrés y automatización de POST /api/v1/chat.

Levantan un servidor HTTP real (uvicorn) con dobles de prueba: miden la capa API, no Groq, PostgreSQL ni Ollama.
"""

from __future__ import annotations

import asyncio
import socket
import threading
import time
from collections.abc import Iterator

import httpx
import pytest
import uvicorn
from conftest import FakeLLMProvider, FakeRetriever
from fastapi import FastAPI

from app.application.chat_service import ChatService
from app.rag.retriever import RetrievedChunk
from app.routes.chat import router

URL = "/api/v1/chat"
PREGUNTA = {"message": "¿Qué es un puntero en C?"}


@pytest.fixture
def base_url(sample_chunks: list[RetrievedChunk]) -> Iterator[str]:
    """Servidor temporal en un puerto libre de la máquina local."""
    app = FastAPI()
    app.include_router(router)
    app.state.chat_service = ChatService(
        FakeLLMProvider(), FakeRetriever(chunks=sample_chunks)
    )

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", lifespan="off"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()

    limite = time.monotonic() + 10
    while not server.started:
        if not thread.is_alive() or time.monotonic() > limite:
            pytest.fail("El servidor de prueba no arrancó.")
        time.sleep(0.01)

    yield f"http://127.0.0.1:{port}"

    server.should_exit = True
    thread.join(timeout=10)
    sock.close()


def cliente(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=30, trust_env=False)


# Rend01
def test_rend01_tiempo_de_respuesta(base_url: str) -> None:
    tiempos = []
    with cliente(base_url) as client:
        for _ in range(100):
            inicio = time.perf_counter()
            response = client.post(URL, json=PREGUNTA)
            tiempos.append(time.perf_counter() - inicio)
            assert response.status_code == 200

    tiempos.sort()
    promedio = sum(tiempos) / len(tiempos)
    print(
        f"\nRend01 promedio={promedio * 1000:.1f} ms "
        f"p95={tiempos[94] * 1000:.1f} ms max={tiempos[-1] * 1000:.1f} ms"
    )
    assert promedio < 3


# Estres01
#
# Clasificación (Fase 1): benchmark de concurrencia dependiente del entorno, no
# prueba funcional. Con 500 conexiones TCP simultáneas en loopback, macOS limita
# la cola de aceptación a kern.ipc.somaxconn=128 y algunas conexiones reciben RST
# (httpx.ConnectError). Evidencia: 100/200 concurrentes pasan; 300/500 fallan de
# forma no determinista (406/500 y 447/500 en corridas distintas). Las aserciones
# originales se conservan; la prueba se ejecuta con `pytest -m stress`.
@pytest.mark.stress
def test_estres01_500_peticiones_concurrentes(base_url: str) -> None:
    async def ejecutar() -> list[tuple[bool, float]]:
        limits = httpx.Limits(max_connections=500)
        async with httpx.AsyncClient(
            base_url=base_url, timeout=30, limits=limits, trust_env=False
        ) as client:

            async def una() -> tuple[bool, float]:
                inicio = time.perf_counter()
                try:
                    response = await client.post(URL, json=PREGUNTA)
                    correcta = (
                        response.status_code == 200
                        and len(response.json()["sources"]) == 2
                    )
                except httpx.HTTPError:
                    correcta = False
                return correcta, time.perf_counter() - inicio

            return await asyncio.gather(*(una() for _ in range(500)))

    resultados = asyncio.run(ejecutar())

    exitos = sum(correcta for correcta, _ in resultados)
    promedio = sum(t for _, t in resultados) / len(resultados)
    maximo = max(t for _, t in resultados)
    print(
        f"\nEstres01 exito={exitos}/500 ({exitos / 5:.1f}%) "
        f"promedio={promedio * 1000:.1f} ms max={maximo * 1000:.1f} ms"
    )
    assert exitos >= 475
    assert promedio < 4
    with cliente(base_url) as client:
        assert client.post(URL, json=PREGUNTA).status_code == 200


# Auto01
def test_auto01_flujo_de_consulta(base_url: str) -> None:
    with cliente(base_url) as client:
        response = client.post(URL, json=PREGUNTA)

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "respuesta simulada"
    assert [s["title"] for s in body["sources"]] == [
        "Punteros en C",
        "Memoria dinámica en C",
    ]


# Auto02
def test_auto02_rechazo_y_correccion(base_url: str) -> None:
    with cliente(base_url) as client:
        rechazada = client.post(URL, json={"message": "   "})
        corregida = client.post(URL, json=PREGUNTA)

    assert rechazada.status_code == 422
    assert corregida.status_code == 200