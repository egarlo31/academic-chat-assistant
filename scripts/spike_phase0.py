#!/usr/bin/env python3
"""Comprobaciones experimentales de Fase 0.

No modifica producción. Ejecuta:
    .venv/bin/python scripts/spike_phase0.py

Los resultados se imprimen en stdout y el script termina con código 0
aunque alguna comprobación falle, porque su objetivo es observar, no bloquear.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

SPIKE_PASSWORD = "spike-only-password"


def configure_environment() -> None:
    os.environ["POSTGRES_PASSWORD"] = SPIKE_PASSWORD
    os.environ.setdefault("POSTGRES_HOST", "127.0.0.1")
    os.environ.setdefault("POSTGRES_PORT", "5432")
    os.environ.setdefault("POSTGRES_DB", "rag_db")
    os.environ.setdefault("POSTGRES_USER", "postgres")
    os.environ.setdefault("GROQ_API_KEY", "spike-only-key")


def check_engine_creation() -> str:
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.config.settings import get_database_url_async

    url = get_database_url_async()
    try:
        engine = create_async_engine(url)

        async def dispose() -> None:
            await engine.dispose()

        asyncio.run(dispose())
        return f"OK dialect={engine.dialect.name} driver={engine.dialect.driver}"
    except Exception as exc:  # noqa: BLE001 - el spike debe reportar cualquier fallo
        return f"ERROR {type(exc).__name__}: {exc}"


def check_startup_with_real_retriever() -> tuple[str, str]:
    from fastapi.testclient import TestClient

    import main

    log_stream = io.StringIO()
    handler = logging.StreamHandler(log_stream)
    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)

    try:
        with TestClient(main.app) as client:
            status = client.get("/health").status_code
        return f"OK health={status}", log_stream.getvalue()
    except Exception as exc:  # noqa: BLE001 - el spike debe reportar cualquier fallo
        return f"ERROR {type(exc).__name__}: {exc}", log_stream.getvalue()
    finally:
        root_logger.removeHandler(handler)


def check_startup_with_failing_retriever() -> str:
    from fastapi.testclient import TestClient

    import main

    class BoomRetriever:
        def __init__(self, *args: object, **kwargs: object) -> None:
            raise RuntimeError("retriever no disponible (spike)")

    original = main.PostgresRetriever
    main.PostgresRetriever = BoomRetriever
    try:
        with TestClient(main.app) as client:
            return f"OK inesperado health={client.get('/health').status_code}"
    except Exception as exc:  # noqa: BLE001 - el spike debe reportar cualquier fallo
        return f"ERROR {type(exc).__name__}: {exc}"
    finally:
        main.PostgresRetriever = original


def main_spike() -> int:
    configure_environment()

    print("== Fase 0: spike experimental ==")
    print("1. Creación del motor async con la URL actual:")
    print(f"   {check_engine_creation()}")

    print("2. Arranque con PostgreSQL no disponible (retriever real):")
    startup_result, logs = check_startup_with_real_retriever()
    print(f"   {startup_result}")
    print(f"   logs contienen la contraseña: {SPIKE_PASSWORD in logs}")

    print("3. Arranque con fallo en la construcción del retriever:")
    print(f"   {check_startup_with_failing_retriever()}")

    print("4. La URL construida contiene la contraseña:")
    from app.config.settings import get_database_url_async

    url = get_database_url_async()
    print(f"   {SPIKE_PASSWORD in url} (no implica que se registre en logs)")

    print("== Fin del spike ==")
    return 0


if __name__ == "__main__":
    raise SystemExit(main_spike())
