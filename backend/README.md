# Backend — Academic Chat Assistant

API FastAPI + RAG sobre PostgreSQL/pgvector, embeddings de Ollama y generación con Groq.

## Requisitos

- **Python 3.12** (`.python-version` en la raíz; rango declarado: `>=3.12,<3.13`).
- [uv](https://docs.astral.sh/uv/) como gestor de entorno y dependencias.
- PostgreSQL con la extensión `pgvector` para el índice documental.
- Ollama con `nomic-embed-text` para embeddings.
- Una `GROQ_API_KEY` válida para generación.

La instalación es multiplataforma (macOS, Linux y Windows). En Windows, los scripts de consola que abren conexiones asíncronas a PostgreSQL usan `asyncio.SelectorEventLoop`, tal como hace el código existente.

## Instalación

Desde la raíz del repositorio:

```sh
uv sync                 # crea .venv e instala el lockfile (incluye dev)
uv run python --version # debe ser 3.12.x
```

Alternativa compatible con el flujo anterior (requiere un entorno virtual activo):

```sh
pip install -r requirements.txt   # export fijado desde uv.lock
```

## Configuración

```sh
cp backend/.env.example backend/.env
```

Edita `backend/.env` con tu `GROQ_API_KEY`, `POSTGRES_PASSWORD` y los parámetros deseados. `.env` está ignorado por Git. El backend también lee variables del proceso con prioridad sobre el archivo.

## Ejecución

```sh
uv run uvicorn main:app --app-dir backend --reload
```

- API: `http://127.0.0.1:8000`
- Salud (liveness): `GET http://127.0.0.1:8000/health`
- Documentación OpenAPI: `http://127.0.0.1:8000/docs`

## Pruebas

```sh
uv run pytest                 # suite hermética por defecto (sin .env ni variables)
uv run pytest -m stress       # benchmark de concurrencia opt-in
./scripts/test_backend.sh     # alternativa con .venv local
```

La suite por defecto excluye `stress`, que mide capacidad de conexiones concurrentes y depende del entorno (en macOS, `kern.ipc.somaxconn`); no es una prueba funcional.

## Ingesta documental

```sh
uv run python backend/scripts/ingesta.py
```

Coloca los documentos en `data/` (ignorado por Git). La ingesta usa el corpus local configurado; el corpus de demostración reproducible se incorporará en una fase posterior.

## Herramientas de calidad

```sh
uv run ruff check .      # lint
uv run ruff format .     # formato (no aplicado globalmente en la Fase 1)
```
