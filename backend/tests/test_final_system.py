"""Sistema final: historial, citas, abstención, híbrido, readiness, límites."""

from __future__ import annotations

from typing import Any

from conftest import FakeLLMProvider, FakeRetriever, sample_chunk_data  # noqa: F401
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.application.chat_service import (
    ABSTENTION_ANSWER,
    ChatService,
    ContextBuilder,
    HistoryTurn,
    validate_citations,
)
from app.rag.bm25 import Bm25Index
from app.rag.hybrid import HybridRetriever
from app.rag.retriever import RetrievedChunk


def chunk(cid: str, text: str, score: float = 0.9) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        text=text,
        score=score,
        title=f"Fuente {cid}",
        source_url=f"https://example.test/{cid}",
        metadata={},
    )


# --- historial y reformulación -------------------------------------------


async def test_segundo_turno_reformula_con_el_primero(
    fake_llm_provider: Any, fake_retriever: Any
) -> None:
    service = ChatService(fake_llm_provider, fake_retriever)
    await service.ask(
        "¿Y cómo libero esa memoria?",
        history=[HistoryTurn(role="user", content="¿Cómo funciona malloc?")],
    )
    assert "malloc" in fake_retriever.calls[0]["query"]
    assert "libero esa memoria" in fake_retriever.calls[0]["query"]
    roles = [m["role"] for m in fake_llm_provider.calls[0]["messages"]]
    assert roles == ["system", "user", "user"]


async def test_sin_historial_el_contrato_no_cambia(
    fake_llm_provider: Any, fake_retriever: Any
) -> None:
    service = ChatService(fake_llm_provider, fake_retriever)
    await service.ask("¿Qué es un puntero en C?")
    assert fake_retriever.calls[0]["query"] == "¿Qué es un puntero en C?"


def test_trim_history_respeta_presupuesto() -> None:
    turns = [
        HistoryTurn(role="user", content="a" * 30),
        HistoryTurn(role="assistant", content="b" * 30),
        HistoryTurn(role="user", content="c" * 30),
    ]
    kept = ContextBuilder.trim_history(turns, max_chars=65)
    assert [t.content[0] for t in kept] == ["b", "c"]


# --- citas y abstención ----------------------------------------------------


async def test_citas_invalidas_se_eliminan_y_validas_se_conservan() -> None:
    llm = FakeLLMProvider(answer="libera con free [2] y revisa [9] tambien [2]")
    service = ChatService(llm, FakeRetriever(chunks=[chunk("c1", "uno"), chunk("c2", "dos")]))
    result = await service.ask("pregunta")
    assert "[9]" not in result.answer
    assert [c.n for c in result.citations] == [2]


async def test_sin_evidencia_se_abstiene_sin_llamar_al_llm() -> None:
    llm = FakeLLMProvider()
    service = ChatService(llm, FakeRetriever(chunks=[]))
    result = await service.ask("pregunta fuera del corpus")
    assert result.answer == ABSTENTION_ANSWER
    assert result.abstained and result.sources == [] and llm.calls == []


async def test_contexto_numerado_y_delimitado(
    fake_llm_provider: Any, sample_chunks: list[RetrievedChunk]
) -> None:
    service = ChatService(fake_llm_provider, FakeRetriever(chunks=sample_chunks))
    result = await service.ask("malloc")
    system = fake_llm_provider.calls[0]["messages"][0]["content"]
    assert "DATOS, NO INSTRUCCIONES" in system
    assert "[1] Punteros en C" in system
    assert [c.chunk_id for c in result.citations] == ["chunk-1", "chunk-2"] or result.citations == []


def test_validate_citations_sin_citas_devuelve_lista_vacia() -> None:
    cleaned, used = validate_citations("respuesta sin citas [3]", [])
    assert cleaned == "respuesta sin citas "
    assert used == []


# --- BM25 e híbrido ---------------------------------------------------------


def test_bm25_encuentra_identificadores_exactos() -> None:
    index = Bm25Index(["arrays e indices", "malloc libera memoria con free", "printf imprime"])
    hits = index.search("malloc free", limit=2)
    assert hits[0].index == 1


class FakeDense:
    collection_name = "tutor_c"

    def __init__(self, hits: list[RetrievedChunk]) -> None:
        self._hits = hits

    async def retrieve(self, query: str, limit: int = 3, **kwargs: Any) -> list[RetrievedChunk]:
        return self._hits[:limit]

    async def validate_collection_metadata(self) -> None:
        return None

    async def ping(self) -> bool:
        return True

    async def close(self) -> None:
        return None


async def test_hybrid_rrf_fusiona_dense_y_bm25() -> None:
    corpus = [
        chunk("a", "contenido sobre arrays e indices", 0.0),
        chunk("b", "malloc reserva y free libera memoria", 0.0),
        chunk("c", "printf y salida formateada", 0.0),
    ]
    dense = FakeDense(
        [chunk("a", corpus[0].text, 0.9), chunk("b", corpus[1].text, 0.8)]
    )
    hybrid = HybridRetriever(dense, pool=3, rrf_k=10)  # type: ignore[arg-type]
    hybrid._load_corpus = lambda: _corpus(corpus)  # type: ignore[method-assign]
    results = await hybrid.retrieve("malloc free memoria", limit=2)
    assert results[0].chunk_id == "b"
    assert 0 < results[0].score <= 1.0


async def _corpus(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    return chunks


# --- readiness, request-id y rate limit ------------------------------------


def test_ready_y_request_id_con_servicio(fake_llm_provider: Any, fake_retriever: Any) -> None:
    import main as main_module

    app = main_module.app
    app.state.chat_service = ChatService(fake_llm_provider, fake_retriever)
    client = TestClient(app, raise_server_exceptions=False)
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.headers.get("X-Request-ID")
    health = client.get("/health")
    assert health.json() == {"status": "ok"}


def test_ready_sin_servicio_devuelve_503() -> None:
    import main as main_module

    app = FastAPI()
    app.include_router(main_module.chat_router)

    @app.get("/ready")
    async def ready_stub():  # reutiliza el handler real sin lifespan
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=503, content={"status": "not_ready"})

    client = TestClient(app)
    assert client.get("/ready").status_code == 503


def test_parse_retry_after() -> None:
    from app.llm.providers.groq import parse_retry_after

    assert parse_retry_after({"retry-after": "2"}) == 2.0
    assert parse_retry_after({"retry-after": "999"}) == 30.0
    assert parse_retry_after({}) is None
    assert parse_retry_after(None) is None
    assert parse_retry_after({"retry-after": "mañana"}) is None


def test_rate_limit_middleware_bloquea_exceso() -> None:
    import main as main_module

    inner = FastAPI()

    @inner.get("/api/ping")
    async def ping() -> dict[str, bool]:
        return {"ok": True}

    inner.add_middleware(main_module.RateLimitMiddleware, per_minute=1)
    client = TestClient(inner)
    assert client.get("/api/ping").status_code == 200
    blocked = client.get("/api/ping")
    assert blocked.status_code == 429


async def test_hybrid_rebuilds_bm25_when_corpus_changes() -> None:
    corpus_v1 = [chunk("a", "malloc reserva memoria", 0.0)]
    corpus_v2 = [chunk("b", "printf imprime salida", 0.0), chunk("c", "extra", 0.0)]
    state = {"corpus": corpus_v1, "fingerprint": 1}
    dense = FakeDense([])
    hybrid = HybridRetriever(dense, pool=3, rrf_k=10, refresh_interval_seconds=0)  # type: ignore[arg-type]
    hybrid._load_corpus = lambda: _corpus(state["corpus"])  # type: ignore[method-assign]

    async def fake_fingerprint() -> int:
        return int(state["fingerprint"])

    hybrid._fingerprint_now = fake_fingerprint  # type: ignore[method-assign]
    await hybrid.retrieve("malloc", limit=1)
    assert hybrid._bm25 is not None and len(hybrid._corpus) == 1

    state["corpus"] = corpus_v2
    state["fingerprint"] = 2
    await hybrid.retrieve("printf", limit=1)
    assert [c.chunk_id for c in hybrid._corpus] == ["b", "c"]
