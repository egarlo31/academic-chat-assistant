.PHONY: help run _root setup fetch-corpus start stop restart status logs ingest test lint build evaluate

help: ## Muestra esta ayuda
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

_root:
	@test -f docker-compose.yml && test -f backend/main.py && test -f pyproject.toml || { \
		echo "ERROR: no estás en la raíz del repositorio (cwd: $$(pwd))." >&2; \
		echo "Regresa con:  cd $$(git rev-parse --show-toplevel 2>/dev/null || echo /ruta/a/academic-chat-assistant)" >&2; \
		echo "y ejecuta:    make run" >&2; exit 1; }

run: _root ## Arranque completo con un solo comando (deps, corpus, BD, ingesta, app)
	@./scripts/run.sh

setup: _root ## Entorno reproducible local (uv + npm)
	uv sync --frozen
	cd frontend && npm ci

fetch-corpus: _root ## Descarga verificada del corpus demo (SHA-256; sin forzar si ya está)
	uv run python scripts/fetch_demo_corpus.py --ipv4

start: _root ## Levanta db + backend + frontend con Docker Compose (primer plano)
	docker compose up --build

restart: _root ## Reinicia la app sin re-descargar corpus ni reingerir
	@./scripts/run.sh --no-ingest

stop: _root ## Detiene los servicios (conserva los datos)
	docker compose down

status: _root ## Estado de servicios, /health, /ready, frontend y Ollama
	@./scripts/run.sh --status

logs: _root ## Logs en vivo (make logs SERVICE=backend)
	docker compose logs -f $(SERVICE)

ingest: _root ## Ingesta idempotente del corpus demo (requiere PG + Ollama locales)
	@set -a; . ./.env; set +a; uv run python backend/scripts/ingesta.py --manifest data/manifests/corpus.demo.json --collection $${PG_VECTOR_COLLECTION:-tutor_c}

test: _root ## Suites por defecto (unitarias herméticas)
	uv run pytest -q
	cd frontend && npm run test:run

lint: _root ## Ruff + ESLint
	uv run ruff check .
	cd frontend && npm run lint

build: _root ## Build del frontend
	cd frontend && npm run build

evaluate: _root ## Reproduce la auditoría del pool sobre dev (requiere PG de experimentos)
	uv run python evaluation/runners/candidate_recall.py
