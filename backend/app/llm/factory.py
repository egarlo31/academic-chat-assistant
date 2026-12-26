"""Factory de proveedores LLM según configuración (sin fallback entre proveedores)."""

from __future__ import annotations

from app.config.settings import Settings
from app.config.settings import settings as default_settings
from app.llm.base import LLMProvider
from app.llm.exceptions import LLMConfigurationError
from app.llm.providers.fake import FakeLLMProvider
from app.llm.providers.groq import GroqProvider
from app.llm.providers.local import LocalLLMProvider


def build_llm_provider(cfg: Settings | None = None) -> LLMProvider:
    """Construye el proveedor configurado en `LLM_PROVIDER`.

    `groq` (defecto) exige GROQ_API_KEY; `local` usa llama.cpp sin claves;
    `fake` es determinista para pruebas/E2E. No hay fallback automático:
    un error de configuración se propaga como `LLMConfigurationError`.
    """
    cfg = cfg or default_settings
    name = cfg.llm_provider.strip().lower()
    if name == "groq":
        return GroqProvider()
    if name == "local":
        return LocalLLMProvider(cfg)
    if name == "fake":
        return FakeLLMProvider()
    raise LLMConfigurationError(
        f"LLM_PROVIDER={name!r} no soportado (usa 'groq', 'local' o 'fake')."
    )
