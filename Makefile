.PHONY: help run _root setup fetch-corpus start stop restart status logs ingest test test-unit test-integration test-contract test-regression test-e2e test-rag test-llm coverage audit verify lint build evaluate benchmark-c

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

ingest: _root ## Ingesta idempotente del corpus demo (host dev; en Docker la hace el servicio ingest)
	@set -a; . ./.env; set +a; uv run python backend/scripts/ingesta.py --manifest data/manifests/corpus.demo.json

test: _root ## Suites por defecto (unitarias herméticas)
	uv run pytest -q
	cd frontend && npm run test:run

test-unit: _root ## Solo unitarias backend + frontend
	uv run pytest -q -m "not integration and not ollama and not stress"
	cd frontend && npm run test:run

test-integration: _root ## Integración PG aislada (TEST_POSTGRES_URL; nunca la BD de usuario a propósito)
	uv run pytest -q -m integration backend/tests/integration/test_ingest_pg_contract.py

test-contract: _root ## Contratos de proveedores/servicios
	uv run pytest -q backend/tests/test_llm_contract.py backend/tests/test_embeddings_provider.py backend/tests/test_routes_chat.py

test-regression: _root ## Regresiones permanentes (citas, ingesta, BM25)
	uv run pytest -q backend/tests/test_citation_regression.py backend/tests/test_ingestion_unit.py backend/tests/test_properties.py

test-e2e: _root ## E2E determinista con LLM fake sobre el stack Docker
	./scripts/e2e_smoke.sh

test-rag: _root ## Comparación de retrieval en dev (HF vs Ollama histórico; solo dev)
	uv run python evaluation/runners/compare_embeddings_dev.py

test-llm: _root ## Benchmark del tutor de C (106 casos; proveedor por LLM_PROVIDER)
	uv run python evaluation/runners/c_benchmark.py --provider $${LLM_PROVIDER:-fake}

coverage: _root ## Cobertura backend (pytest-cov) y frontend (vitest)
	uv run pytest -q --cov=backend/app --cov-branch --cov-report=term --cov-report=json:reports/coverage-backend.json
	cd frontend && npx vitest run --coverage

audit: _root ## Auditorías de dependencias (pip-audit + npm audit)
	uv run pip-audit -r requirements.txt
	npm audit --prefix frontend

benchmark-c: _root ## Valida el benchmark de C y lo ejecuta con el proveedor fake
	uv run python evaluation/runners/c_benchmark.py --validate-only
	uv run python evaluation/runners/c_benchmark.py --provider fake

verify: _root ## Verificación determinista previa a PR (lint + tests + cobertura + auditorías + build)
	$(MAKE) lint
	$(MAKE) test
	$(MAKE) coverage
	$(MAKE) audit
	$(MAKE) build
	docker compose config --quiet

lint: _root ## Ruff + ESLint
	uv run ruff check .
	cd frontend && npm run lint

build: _root ## Build del frontend
	cd frontend && npm run build

evaluate: _root ## Reproduce la auditoría del pool sobre dev (requiere PG de experimentos)
	uv run python evaluation/runners/candidate_recall.py
