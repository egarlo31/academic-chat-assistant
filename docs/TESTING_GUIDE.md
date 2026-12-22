# Guía de pruebas

## Comandos (host de desarrollo)

```bash
make test             # unitarias backend + frontend
make test-unit        # igual, explícito, sin marcadores especiales
make test-contract    # contratos LLM/Embedding/API
make test-regression  # regresiones de citas/ingesta/propiedades
make test-integration # PG aislado: requiere TEST_POSTGRES_URL a una BD efímera
make test-e2e         # E2E determinista (LLM fake) sobre el stack Docker
make test-rag         # comparativa de retrieval en dev (HF vs Ollama)
make test-llm         # benchmark C con LLM_PROVIDER (fake por defecto)
make coverage         # pytest-cov + vitest coverage
make audit            # pip-audit + npm audit
make verify           # todo lo determinista anterior + build + compose config
```

Sin herramientas en el host, la CI de cada PR ejecuta lint, unitarias con
cobertura, integración PG aislada, build y auditorías; el E2E con fake
puede lanzarse manualmente con `./scripts/e2e_smoke.sh` (requiere Docker).

## Integración PG aislada

```bash
docker compose exec db psql -U postgres -c "CREATE DATABASE rag_test_contract;"
TEST_POSTGRES_URL=postgresql+psycopg://postgres:<pass>@127.0.0.1:5432/rag_test_contract \
  make test-integration
docker compose exec db psql -U postgres -c "DROP DATABASE rag_test_contract;"
```

Nunca apuntes `TEST_POSTGRES_URL` a la BD de desarrollo con datos reales:
la suite crea y borra su propia colección de prueba (y la BD debe estar
vacía de tablas `langchain_pg_*`: la dimensión vectorial es global por BD).

## Benchmark del tutor de C

```bash
uv run python evaluation/runners/c_benchmark.py --validate-only
uv run python evaluation/runners/c_benchmark.py --provider fake            # pipeline, 106 casos
LOCAL_LLM_BASE_URL=http://127.0.0.1:8091 uv run python evaluation/runners/c_benchmark.py --provider local --limit 20
```
