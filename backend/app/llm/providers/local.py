"""Proveedor LLM local: servidor llama.cpp (API compatible OpenAI).

Sin claves externas y sin fallback: si el servidor local no responde,
se lanzan las excepciones tipadas del subsistema. La cancelación de la
corrutina del llamante cancela la petición HTTP (httpx).
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config.settings import Settings
from app.config.settings import settings as default_settings
from app.llm.base import LLMProvider
from app.llm.exceptions import (
    LLMConfigurationError,
    LLMProviderError,
    LLMTimeoutError,
)

logger = logging.getLogger(__name__)


class LocalLLMProvider(LLMProvider):
    def __init__(self, cfg: Settings | None = None) -> None:
        cfg = cfg or default_settings
        base = (cfg.local_llm_base_url or "").strip().rstrip("/")
        if not base:
            raise LLMConfigurationError("LOCAL_LLM_BASE_URL vacía: configura el servidor llama.cpp.")
        self._base_url = base
        self._model = cfg.local_llm_model
        self._timeout = cfg.local_llm_timeout_seconds
        self._default_max_tokens = cfg.local_llm_max_tokens
        self._client: httpx.AsyncClient | None = None

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def health(self) -> bool:
        try:
            response = await self._http().get(f"{self._base_url}/health", timeout=3.0)
            return response.status_code == 200
        except Exception:  # red caída: degradado, no excepción en readiness
            return False

    async def generate(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 800,
    ) -> str:
        try:
            response = await self._http().post(
                f"{self._base_url}/v1/chat/completions",
                json={
                    "model": self._model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": min(max_tokens, self._default_max_tokens),
                    "stream": False,
                },
            )
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("El modelo local tardó demasiado en responder.") from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError("Fallo de conexión con el modelo local.") from exc
        if response.status_code != 200:
            logger.warning("LLM local respondió HTTP %s", response.status_code)
            raise LLMProviderError(
                f"El modelo local devolvió un error (HTTP {response.status_code})."
            )
        try:
            payload = response.json()
            content = payload["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError("La respuesta del modelo local no es válida.") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError("El modelo local devolvió una respuesta vacía.")
        return content.strip()

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
