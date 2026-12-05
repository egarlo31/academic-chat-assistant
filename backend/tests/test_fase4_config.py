import logging
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config.settings import SensitiveDataFilter, Settings
from app.rag.retriever import RetrievalError
from main import app


def test_configuracion_valida_e_invalida(monkeypatch):
    # Configuración válida
    cfg = Settings(
        _env_file=None,
        GROQ_API_KEY="gsk_test_12345",
        POSTGRES_PASSWORD="super_secret_pg_password",
        GROQ_TIMEOUT_SECONDS=15,
        GROQ_MAX_RETRIES=2,
    )
    assert cfg.require_groq_api_key() == "gsk_test_12345"
    assert cfg.require_postgres_password() == "super_secret_pg_password"

    # Configuración inválida (timeout <= 0 y puerto fuera de rango)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, GROQ_TIMEOUT_SECONDS=0)

    with pytest.raises(ValidationError):
        Settings(_env_file=None, POSTGRES_PORT=99999)

    # Credenciales faltantes (limpiando variables previas del entorno)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    empty_cfg = Settings(_env_file=None)
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        empty_cfg.require_groq_api_key()
    with pytest.raises(ValueError, match="POSTGRES_PASSWORD"):
        empty_cfg.require_postgres_password()


def test_arranque_con_dependencia_caida_devuelve_503(monkeypatch):
    # Documenta el comportamiento esperado del spike:
    # La app arranca (/health -> 200) y /api/v1/chat responde 503 si PostgreSQL/Ollama caen.
    monkeypatch.setenv("POSTGRES_PASSWORD", "dummy_password")

    with (
        patch("main.GroqProvider") as mock_provider_cls,
        patch("app.rag.retriever.OllamaEmbeddings"),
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


def test_logs_y_representacion_sin_contrasena(caplog):
    secreto_pg = "MiPasswordUltraSecreta2026!"
    secreto_groq = "gsk_clave_privada_98765"

    cfg = Settings(
        _env_file=None,
        GROQ_API_KEY=secreto_groq,
        POSTGRES_PASSWORD=secreto_pg,
    )

    # SecretStr evita fugas al imprimir o serializar Settings
    assert secreto_pg not in repr(cfg)
    assert secreto_pg not in str(cfg)
    assert secreto_groq not in repr(cfg)

    # SensitiveDataFilter enmascara credenciales en logs
    test_logger = logging.getLogger("test.security")
    test_logger.setLevel(logging.ERROR)
    log_filter = SensitiveDataFilter(cfg)
    test_logger.addFilter(log_filter)

    with caplog.at_level(logging.ERROR, logger="test.security"):
        test_logger.error(
            "Fallo conectando a postgresql+psycopg_async://postgres:%s@localhost:5432/rag_db con key %s",
            secreto_pg,
            secreto_groq,
        )

    assert secreto_pg not in caplog.text
    assert secreto_groq not in caplog.text
    assert "***" in caplog.text