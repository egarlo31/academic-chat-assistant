import io
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from main import app
from pydantic import SecretStr, ValidationError

from app.config.settings import RedactingFormatter, Settings, settings
from app.rag.exceptions import RetrievalError


def test_configuracion_valida_e_invalida():
    cfg_valida = Settings(
        _env_file=None,
        groq_api_key="gsk_test_123",
        postgres_password="secret_password",
        postgres_port=5432,
        groq_timeout_seconds=15.0,
    )
    assert cfg_valida.require_groq_api_key() == "gsk_test_123"
    assert cfg_valida.require_postgres_password() == "secret_password"

    with pytest.raises(ValidationError):
        Settings(_env_file=None, groq_timeout_seconds=0)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, postgres_port=99999)

    # Se pasan explícitamente None para no depender de variables del entorno:
    # pydantic-settings leería GROQ_API_KEY/POSTGRES_PASSWORD del proceso y el
    # resultado del test cambiaría según la máquina.
    cfg_sin_secretos = Settings(
        _env_file=None,
        groq_api_key=None,
        postgres_password=None,
    )
    with pytest.raises(ValueError):
        cfg_sin_secretos.require_groq_api_key()
    with pytest.raises(ValueError):
        cfg_sin_secretos.require_postgres_password()


def test_arranque_con_dependencia_caida_devuelve_503(monkeypatch):
    # `settings` se instancia al importar el módulo; modificar os.environ en el
    # test no se relee. Se aísla el valor en el objeto compartido que usa el
    # retriever, sin depender de backend/.env ni de variables exportadas.
    monkeypatch.setattr(settings, "postgres_password", SecretStr("dummy_password"))

    with (
        patch("main.build_llm_provider") as mock_provider_cls,
        patch("app.rag.retriever.build_embedding_provider"),
        patch("app.rag.retriever.create_async_engine"),
        patch("app.rag.retriever.PGVector"),
        patch(
            "app.rag.retriever.PostgresRetriever.retrieve",
            new=AsyncMock(side_effect=RetrievalError("PostgreSQL no disponible")),
        ),
        patch(
            "app.rag.retriever.PostgresRetriever.close",
            new=AsyncMock(),
        ),
    ):
        mock_provider = MagicMock()
        mock_provider.close = AsyncMock()
        mock_provider_cls.return_value = mock_provider

        with TestClient(app) as client:
            health_resp = client.get("/health")
            assert health_resp.status_code == 200

            chat_resp = client.post(
                "/api/v1/chat", json={"message": "¿Qué es un puntero en C?"}
            )
            assert chat_resp.status_code == 503


def test_logs_y_representacion_sin_contrasena():
    secreto_bd = "MiPasswordUltraSecreta2026!"
    secreto_groq = "gsk_clave_privada_98765"

    cfg = Settings(
        _env_file=None,
        groq_api_key=secreto_groq,
        postgres_password=secreto_bd,
    )

    assert secreto_bd not in repr(cfg)
    assert secreto_groq not in repr(cfg)
    assert secreto_bd not in str(cfg)
    assert secreto_groq not in str(cfg)

    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(
        RedactingFormatter(
            logging.Formatter("%(levelname)s:%(name)s:%(message)s"),
            [secreto_bd, secreto_groq],
        )
    )

    test_logger = logging.getLogger("test.redaccion.seguridad")
    test_logger.handlers = [handler]
    test_logger.setLevel(logging.ERROR)
    test_logger.propagate = False

    try:
        raise RuntimeError(
            f"Fallo de conexión: postgresql://postgres:{secreto_bd}@localhost:5432/rag_db"
        )
    except RuntimeError as exc:
        test_logger.error("Error pasando excepción como argumento: %s", exc)
        test_logger.exception("Error con traceback completo usando key=%s", secreto_groq)

    salida_log = stream.getvalue()
    assert secreto_bd not in salida_log
    assert secreto_groq not in salida_log
    assert "***" in salida_log