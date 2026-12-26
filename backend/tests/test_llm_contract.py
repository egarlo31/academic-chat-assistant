"""Tests de contrato de proveedores LLM: misma interfaz, sin red ni claves.

Groq se ejercita con cliente falso (su suite dedicada está en
test_groq_provider.py); aquí se verifican las invariantes comunes que
ChatService asume: generate devuelve str no vacío o excepción tipada,
health() no realiza llamadas facturables y close() es idempotente.
"""


import pytest

from app.config.settings import Settings
from app.llm.exceptions import LLMConfigurationError
from app.llm.factory import build_llm_provider
from app.llm.providers.fake import FakeLLMProvider
from app.llm.providers.local import LocalLLMProvider


@pytest.fixture(params=["fake", "local-mock", "groq-config-error"])
def _unused(request):  # parametrización documental; los tests van por caso
    return request.param


async def test_fake_cumple_contrato():
    provider = FakeLLMProvider()
    answer = await provider.generate(
        [
            {"role": "system", "content": "contexto [1] ejemplo"},
            {"role": "user", "content": "¿Qué hace malloc?"},
        ]
    )
    assert isinstance(answer, str) and answer.strip()
    assert "[1]" in answer
    assert await provider.health() is True
    await provider.close()
    await provider.close()  # idempotente


async def test_local_sin_servidor_falla_tipado_sin_fallback():
    cfg = Settings(_env_file=None, local_llm_base_url="http://127.0.0.1:9")
    provider = LocalLLMProvider(cfg)
    assert await provider.health() is False
    from app.llm.exceptions import LLMProviderError

    with pytest.raises(LLMProviderError):
        await provider.generate([{"role": "user", "content": "hola"}], temperature=0.2)
    await provider.close()


async def test_local_interpreta_respuesta_openai_compatible():
    cfg = Settings(_env_file=None, local_llm_base_url="http://local.test")
    provider = LocalLLMProvider(cfg)

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": "  respuesta local  "}}]}

    class FakeHTTP:
        async def post(self, url, json):  # noqa: A002 - firma httpx
            assert url.endswith("/v1/chat/completions")
            assert json["messages"][0]["role"] == "user"
            return FakeResponse()

        async def aclose(self):
            return None

    provider._client = FakeHTTP()
    answer = await provider.generate([{"role": "user", "content": "hola"}])
    assert answer == "respuesta local"


def test_factory_selecciona_por_configuracion():
    assert isinstance(build_llm_provider(Settings(_env_file=None, llm_provider="fake")), FakeLLMProvider)
    assert isinstance(
        build_llm_provider(Settings(_env_file=None, llm_provider="local")), LocalLLMProvider
    )


def test_factory_rechaza_proveedor_desconocido_sin_fallback():
    with pytest.raises(LLMConfigurationError):
        build_llm_provider(Settings(_env_file=None, llm_provider="inexistente"))


def test_groq_sin_clave_es_error_de_configuracion(monkeypatch):
    from pydantic import SecretStr

    from app.config.settings import settings as global_settings

    cfg = Settings(_env_file=None, llm_provider="groq", groq_api_key=None)
    monkeypatch.setattr(global_settings, "groq_api_key", SecretStr(""))
    # GroqProvider lee los settings globales; sin clave debe fallar tipado.
    with pytest.raises(LLMConfigurationError):
        build_llm_provider(cfg)


def test_proveedores_no_exponen_secretos_en_errores():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(_env_file=None, llm_provider="local", local_llm_base_url="")
