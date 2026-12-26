"""Proveedor LLM falso y determinista para pruebas y E2E sin red ni claves.

Nunca debe usarse en producción: existe para que los tests de contrato y
los E2E deterministas ejerciten el flujo completo (retrieval → contexto →
validación de citas) sin llamadas externas. La respuesta cita la primera
fuente del contexto cuando hay contexto numerado presente.
"""

from __future__ import annotations

import re
from typing import Any

from app.llm.base import LLMProvider

_CITED_RE = re.compile(r"\[(\d+)\]")


class FakeLLMProvider(LLMProvider):
    name = "fake"

    async def generate(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 800,
    ) -> str:
        system = ""
        last_user = ""
        for message in messages:
            if message.get("role") == "system":
                system = str(message.get("content", ""))
            elif message.get("role") == "user":
                last_user = str(message.get("content", ""))
        cited = _CITED_RE.findall(system)
        if cited:
            return (
                f"Respuesta determinista de prueba para: {last_user}. "
                f"Según la documentación recuperada [1], este es el comportamiento descrito."
            )
        return f"Respuesta determinista de prueba para: {last_user}."

    async def health(self) -> bool:
        return True
