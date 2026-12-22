"""Diagnóstico C: sintaxis verificada con el compilador del sistema.

Estas pruebas usan el compilador real del host (gcc/clang); si no hubiera,
se omiten en vez de fallar (en Docker el servicio lleva gcc incluido).
"""

import shutil

import pytest

from app.application.chat_service import ChatService
from app.diagnostics.cdiag import diagnose_c
from app.diagnostics.client import HttpDiagnosticsClient

pytestmark = pytest.mark.skipif(
    shutil.which("gcc") is None and shutil.which("clang") is None,
    reason="sin compilador C en el entorno",
)


def test_codigo_correcto_compila():
    result = diagnose_c("#include <stdio.h>\nint main(void){return 0;}\n")
    assert result.ok is True
    assert result.diagnostics == []


def test_error_sintactico_devuelve_diagnostico():
    result = diagnose_c("int main(void){ return a[0] }\n")
    assert result.ok is False
    assert any(d.severity == "error" for d in result.diagnostics)


def test_entrada_demasiado_grande_se_rechaza():
    result = diagnose_c("x" * 20_000)
    assert result.ok is False
    assert result.error is not None and "grande" in result.error


class _FakeDiagnostics:
    def __init__(self, fail: bool = False) -> None:
        self._fail = fail

    async def diagnose(self, source: str):
        if self._fail:
            raise RuntimeError("servicio caído")
        return diagnose_c(source)


async def test_chat_inyecta_diagnostico_verificado(fake_retriever, fake_llm_provider=None):
    from app.llm.providers.fake import FakeLLMProvider

    captured = {}

    class CapturingProvider(FakeLLMProvider):
        async def generate(self, messages, **kwargs):
            captured["system"] = messages[0]["content"]
            return await super().generate(messages, **kwargs)

    service = ChatService(CapturingProvider(), fake_retriever, diagnostics=_FakeDiagnostics())
    await service.ask("¿Por qué falla?\n```c\nint main(void){ return a[0] }\n```")
    assert "DIAGNÓSTICO VERIFICADO" in captured["system"]
    assert "NO compila" in captured["system"]


async def test_chat_continua_si_diagnostico_falla(fake_retriever):
    from app.llm.providers.fake import FakeLLMProvider

    service = ChatService(FakeLLMProvider(), fake_retriever, diagnostics=_FakeDiagnostics(fail=True))
    result = await service.ask("¿Por qué falla?\n```c\nint main(void){return 0;}\n```")
    assert result.answer.strip()


def test_cliente_http_sin_servidor_es_no_disponible():
    import asyncio

    client = HttpDiagnosticsClient("http://127.0.0.1:9", timeout=0.5)

    async def run():
        from app.diagnostics.client import DiagnosticsUnavailable

        with pytest.raises(DiagnosticsUnavailable):
            await client.diagnose("int main(void){return 0;}")

    asyncio.run(run())
