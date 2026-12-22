"""Cliente HTTP del servicio aislado de diagnóstico C (opcional)."""

from __future__ import annotations

import logging
from typing import Optional

import httpx

from app.diagnostics.cdiag import Diagnostic, DiagnosticsResult

logger = logging.getLogger(__name__)


class DiagnosticsUnavailable(RuntimeError):
    """El servicio de diagnóstico no está configurado o no responde."""


class HttpDiagnosticsClient:
    """Habla con el servicio `diagnostics` de Docker; nunca lanza al chat."""

    def __init__(self, base_url: str, *, timeout: float = 3.0) -> None:
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    async def diagnose(self, source: str) -> DiagnosticsResult:
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._base}/diagnose", json={"source_code": source}
                )
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # red/timeout/HTTP: el chat continúa sin evidencia
            raise DiagnosticsUnavailable(str(exc.__class__.__name__)) from exc
        diagnostics = [
            Diagnostic(
                severity=str(item.get("severity", "error")),
                message=str(item.get("message", ""))[:300],
                line=item.get("line"),
                column=item.get("column"),
            )
            for item in payload.get("diagnostics", [])
            if isinstance(item, dict)
        ]
        return DiagnosticsResult(
            ok=bool(payload.get("ok", False)),
            compiler=str(payload.get("compiler", "")),
            diagnostics=diagnostics,
        )


def build_diagnostics_client(base_url: Optional[str]):
    if not base_url or not base_url.strip():
        return None
    return HttpDiagnosticsClient(base_url.strip())
