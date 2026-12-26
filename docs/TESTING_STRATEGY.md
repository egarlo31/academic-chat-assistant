# Estrategia de pruebas

## Pirámide

```mermaid
flowchart TB
    E2E["E2E determinista (fake LLM, stack Docker)"]
    INT["Integración aislada (PG/pgvector efímero, HTTP+servicios)"]
    CON["Contrato (LLM/Embedding/Retriever/API)"]
    REG["Regresión (defecto -> prueba permanente)"]
    PROP["Propiedades (Hypothesis)"]
    UNIT["Unitarias herméticas (backend + frontend)"]
    E2E --> INT --> CON --> REG --> PROP --> UNIT
```

| Nivel | Qué cubre | Comando |
|---|---|---|
| Unitarias | Config, validadores, chunking, BM25, RRF, ContextBuilder, ChatService, historial, citas, abstención, proveedores (mocks), frontend (hooks/componentes/utils) | `make test-unit` |
| Contrato | Todos los proveedores LLM/Embedding superan la misma interfaz; esquemas API/citas/fuentes | `make test-contract` |
| Regresión | Cada defecto corregido conserva su prueba (`test_citation_regression.py`, ingesta sin cambios, refresco BM25, lock de ingesta) | `make test-regression` |
| Propiedades | Preservación de código cercado, invariantes RRF/BM25, normalización L2 (Hypothesis, ejemplos acotados) | incluido en `make test-regression` |
| Integración | Pipeline completo contra PostgreSQL/pgvector **aislado** (BD efímera por suite), sin tocar la BD del usuario | `make test-integration` (requiere `TEST_POSTGRES_URL`) |
| E2E determinista | Stack real vía Nginx con `LLM_PROVIDER=fake`: health, frontend, chat, fuentes/citas, restauración | `make test-e2e` (`scripts/e2e_smoke.sh`) |
| RAG/eval | Comparación en dev entre proveedores, benchmark de C del tutor | `make test-rag`, `make test-llm` |

Caracterización: las pruebas de regresión describen el comportamiento
correcto tras la corrección; ningún defecto conocido se fija como
obligatorio. Lo observado que se preserva (p. ej. abstención sin
evidencia) está cubierto por las unitarias preexistentes.

## Cobertura y objetivos

Medición (sin exclusiones arbitrarias; se excluye solo código no
productivo ya fuera de `backend/app`/`frontend/src`):

| Métrica | Objetivo | Medida inicial | Medida final |
|---|---:|---:|---:|
| Backend line | 85 % | 84,33 % | ver `PERFORMANCE_REPORT.md` (pytest-cov) |
| Backend branch | 80 % | — | idem |
| Frontend line | 80 % | — | ~91 % (vitest coverage) |
| Módulos críticos (citas/RRF/ingesta/contexto) | 90 % líneas | — | idem |

Política: la cobertura no puede bajar en CI sin justificación en el PR;
cobertura alta no equivale a ausencia de defectos (de ahí contratos,
propiedades y regresiones).

## Mutation testing

Evaluado para citas/RRF/validación/abstención/ingesta/contexto: se difiere
su adopción hasta estabilizar la suite (coste; ver `TECHNICAL_DEBT.md`).
Las propiedades de Hypothesis cubren hoy los invariantes que un mutante
rompería en esos módulos.

## CI

Cada PR ejecuta: lint (Ruff/ESLint), unitarias+contrato+regresión con
cobertura y artefacto, benchmark C (validación), integración PG aislada
con servicio pgvector, frontend con cobertura y build, `npm audit` +
`pip-audit`, `docker compose config` y builds de imágenes (incl. el
servicio `diagnostics`). Los trabajos caros (LLM local real, descargas
grandes, carga) son manuales/programados, no bloquean cada PR.
Recomendación de checks obligatorios antes de merge: `backend`,
`integration`, `frontend`, `docker`.
