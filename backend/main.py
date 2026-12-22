import asyncio
import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Deque

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.application.chat_service import ChatService
from app.config.settings import install_log_redaction, settings
from app.diagnostics.client import build_diagnostics_client
from app.llm.exceptions import LLMConfigurationError
from app.llm.factory import build_llm_provider
from app.rag.hybrid import HybridRetriever
from app.rag.retriever import PostgresRetriever
from app.routes.chat import router as chat_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
install_log_redaction(settings)

logger = logging.getLogger(__name__)


class RequestIdMiddleware(BaseHTTPMiddleware):
    """ID de correlación por petición; solo se registra método, ruta y latencia."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s -> %s en %.1f ms (request_id=%s)",
            request.method,
            request.url.path,
            response.status_code,
            (time.perf_counter() - started) * 1000,
            request_id,
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Límite fijo por IP si RATE_LIMIT_PER_MINUTE > 0 (0 = desactivado)."""

    def __init__(self, app, *, per_minute: int) -> None:
        super().__init__(app)
        self._per_minute = per_minute
        self._hits: dict[str, Deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if self._per_minute > 0 and request.url.path.startswith("/api/"):
            now = time.monotonic()
            window = self._hits[request.client.host if request.client else "unknown"]
            while window and now - window[0] >= 60:
                window.popleft()
            if len(window) >= self._per_minute:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Demasiadas peticiones. Intenta de nuevo más tarde."},
                )
            window.append(now)
        return await call_next(request)


@asynccontextmanager
async def lifespan(app: FastAPI):
    install_log_redaction(settings)
    provider = None
    retriever = None

    try:
        try:
            provider = build_llm_provider()
        except LLMConfigurationError as e:
            # Proveedor no configurado (p. ej. groq sin clave): la generación
            # no está disponible, pero el proceso arranca en modo degradado:
            # /health responde, /ready devuelve 503 y el chat devuelve 503.
            # Sin fallback automático a otros proveedores.
            logger.warning(
                "Proveedor LLM (%s) no disponible: generación deshabilitada (modo degradado). %s",
                settings.llm_provider,
                e,
            )
            provider = None
        retriever = HybridRetriever(PostgresRetriever())
        if provider is not None:
            app.state.chat_service = ChatService(
                provider, retriever, diagnostics=build_diagnostics_client(settings.c_diagnostics_url)
            )
            logger.info(
                "ChatService inicializado (proveedor LLM: %s).", settings.llm_provider
            )
        else:
            logger.warning(
                "Servicio en modo degradado: chat no disponible hasta configurar el proveedor LLM."
            )
        yield
    except ValueError as e:
        logger.critical("Error fatal de configuración (sin secretos): %s", e)
        raise RuntimeError(
            "No se puede iniciar el servidor sin configuración válida; revise el registro."
        ) from e
    finally:
        if provider is not None:
            try:
                await provider.close()
                logger.info("Cliente del proveedor LLM cerrado.")
            except Exception:
                logger.exception("Error al cerrar el cliente de Groq.")

        if retriever is not None:
            try:
                await retriever.close()
                logger.info("Conexiones del retriever PostgreSQL cerradas.")
            except Exception:
                logger.exception("Error al cerrar el retriever PostgreSQL.")


app = FastAPI(
    title="Academic Chat Assistant",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(RequestIdMiddleware)
app.add_middleware(RateLimitMiddleware, per_minute=settings.rate_limit_per_minute)
_cors_origins = [o.strip() for o in settings.cors_allow_origins.split(",") if o.strip()]
if _cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Request-ID"],
    )

app.include_router(chat_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
async def ready(request: Request):
    service = getattr(request.app.state, "chat_service", None)
    if service is None:
        return JSONResponse(status_code=503, content={"status": "not_ready"})
    try:
        ok = await asyncio.wait_for(service.ready(), timeout=2.0)
    except Exception:
        ok = False
    if not ok:
        return JSONResponse(status_code=503, content={"status": "not_ready"})
    return {"status": "ready"}
