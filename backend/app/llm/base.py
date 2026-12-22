from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    """Contrato común para proveedores de modelos de lenguaje."""

    @abstractmethod
    async def generate(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 800,
    ) -> str:
        """Genera una respuesta y devuelve únicamente el texto."""
        raise NotImplementedError

    async def health(self) -> bool:
        """Disponibilidad sin llamadas facturables (defecto: disponible)."""
        return True

    async def close(self) -> None:
        """Libera recursos del proveedor (defecto: nada que liberar)."""
        return None