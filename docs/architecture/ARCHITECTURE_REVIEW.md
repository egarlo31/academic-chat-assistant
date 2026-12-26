# Revisión de arquitectura y estabilización — 2026-12-21

Línea base: `efdd68e` sobre `feature/project-completion`, 164 tests backend
+ 53 frontend en verde, cobertura backend (líneas) 84,33 %.

| ID | Sev. | Hallazgo | Evidencia | Corrección | Regresión | Estado |
|---|---|---|---|---|---|---|
| ACR-01 | High | El validador de citas con regex global `\[(\d+)\]` borraba índices C (`a[10]`) y registraba índices como citas. | `chat_service._CITATION_RE`; casos `matrix[1][2]`, `argv[1]` de la especificación | Segmentación por código (fences/inline intactos) + detección de contexto en prosa | `test_citation_regression.py`, `test_properties.py` | RESOLVED |
| ACR-02 | High | La ingesta re-embebía y re-escribía todo el corpus en cada ejecución (REM-078). | Stats: 2ª pasada `chunks_upserted=360` | Omisión por documento sin cambios y upsert solo de chunks modificados | `test_ingestion_unit.py::test_ingesta_repetida_no_crece` (0 upserts) + integración PG | RESOLVED |
| ACR-03 | Medium | Sin protección frente a ingestas concurrentes (REM-079). | Exit 137 con dos ingestas simultáneas en prueba de interrupción | Advisory lock de sesión por colección en `PostgresVectorIndex` | `test_ingest_pg_contract.py` (lock) | RESOLVED |
| ACR-04 | Medium | Acoplamiento al proveedor Groq en el lifespan; sin alternativa local ni fake reutilizable. | `main` instanciaba `GroqProvider` directamente | `LLMProvider` + factory (`groq`/`local`/`fake`), sin fallback; selección por `LLM_PROVIDER` | `test_llm_contract.py` | RESOLVED |
| ACR-05 | Medium | `/ready` solo comprobaba el retriever: no declaraba la disponibilidad de generación. | `ChatService.ready` previo | Readiness = retriever + `health()` del proveedor (sin llamadas facturables) | `test_llm_contract.py`, suites API | RESOLVED |
| ACR-06 | Medium | Índice BM25 construido una sola vez: quedaba obsoleto tras una re-ingesta en caliente. | `HybridRetriever._ensure_index` sin refresco | Refresco por fingerprint (conteo) con intervalo configurable | `test_final_system.py::test_hybrid_rebuilds_bm25_when_corpus_changes` | RESOLVED |
| ACR-07 | Medium | Sin diagnóstico por herramientas para el código del estudiante. | No existía componente equivalente | Servicio aislado `diagnostics` (gcc `-fsyntax-only`, límites duros) + integración opcional etiquetada | `test_diagnostics.py` + prueba en Docker | RESOLVED |
| ACR-08 | Low | Mensaje 503 genérico/técnico en el frontend. | `chatClient` mostraba el detalle del backend | Mensaje comprensible específico para 503 | `chatClient.test.js`, `useChat.test.jsx` | RESOLVED |
| ACR-09 | Low | `npm audit` con 2 high en `parse5` vía `jsdom@25`. | Auditoría tras añadir coverage | `jsdom@^31` (peer `*` de vitest) | `npm audit` = 0 | RESOLVED |
| ACR-10 | Medium | Sin medición de cobertura ni objetivos en CI. | — | pytest-cov + @vitest/coverage-v8 en CI con artefactos; objetivos documentados en `TESTING_STRATEGY.md` | CI | RESOLVED |
| ACR-11 | Medium | Sin contrato de proveedores intercambiables probado uniformemente. | Suites por proveedor separadas | `test_llm_contract.py` + candidatos parametrizados | Ídem | RESOLVED |
| ACR-12 | Low | Rutas de datos del fetch de corpus rotas en el layout de contenedor. | Error `/data` en el servicio `ingest` | Resolución de candidatos host/contenedor (`scripts/fetch_demo_corpus.py`, `ingesta.py`) | Despliegue Docker-only E2E | RESOLVED |

## No modificado (justificación)

- **RRF(10) e híbrido dense+BM25:** configuración congelada experimentalmente; se conserva.
- **Chunking 1000/200 e IDs deterministas:** base de idempotencia y de los experimentos históricos.
- **Colecciones históricas:** `tutor_c` intacta; la activa es `tutor_c_hf_v15`.
- **Arquitectura por capas existente:** la revisión no encontró dependencias circulares bloqueantes ni causa para sustituir el monolito modular; los cambios son quirúrgicos (proveedores, validador, pipeline, refresco BM25).
- **Mutation testing:** evaluado; se difiere (ver `TECHNICAL_DEBT.md`) tras cubrir con propiedades Hypothesis los módulos críticos señalados.
