.PHONY: setup start stop ingest test lint build evaluate fetch-corpus

setup: ## Entorno reproducible local (uv + npm)
	uv sync --frozen
	cd frontend && npm ci

fetch-corpus: ## Descarga verificada del corpus demo (SHA-256)
	uv run python scripts/fetch_demo_corpus.py --force --ipv4

start: ## Levanta db + backend + frontend con Docker Compose
	docker compose up --build

stop: ## Detiene los servicios
	docker compose down

ingest: ## Ingesta idempotente del corpus demo (requiere PG + Ollama locales)
	uv run python backend/scripts/ingesta.py --manifest data/manifests/corpus.demo.json

test: ## Suites por defecto (unitarias herméticas)
	uv run pytest -q
	cd frontend && npm run test:run

lint: ## Ruff + ESLint
	uv run ruff check .
	cd frontend && npm run lint

build: ## Build del frontend
	cd frontend && npm run build

evaluate: ## Reproduce la auditoría del pool sobre dev (requiere PG de experimentos)
	uv run python evaluation/runners/candidate_recall.py
