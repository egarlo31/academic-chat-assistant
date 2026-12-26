# Matriz de trazabilidad

Estados: `VERIFIED` = probado con evidencia ejecutada; `IMPLEMENTED` = código presente, verificación parcial; `BLOCKED` = requiere recurso/credencial externa.

| Req. | Componente | Implementación | Contrato | Unit. | Integración | Regresión | E2E | Estado | Evidencia |
|---|---|---|---|---|---|---|---|---|---|
| Chat RAG con citas | ChatService | `backend/app/application/chat_service.py` | API/citas | ✅ | ✅ (PG) | ✅ citas | ✅ fake | VERIFIED | suites + e2e fake |
| Abstención sin evidencia | ChatService | idem | — | ✅ | — | ✅ | — | VERIFIED | unitarias |
| Preservar código C en citas (ACR-01) | Validador | `validate_citations` | citas | ✅ | — | ✅ (`test_citation_regression.py`) | — | VERIFIED | 6 casos + propiedades |
| Ingesta incremental idempotente (ACR-02) | Pipeline | `backend/app/ingestion/pipeline.py` | índice | ✅ | ✅ PG aislado | ✅ 0 upserts | ✅ Docker | VERIFIED | test_ingestion_unit + contract |
| Lock de ingesta única (ACR-03) | PostgresVectorIndex | `backend/app/ingestion/index.py` | — | — | ✅ | ✅ lock | — | VERIFIED | test_ingest_pg_contract |
| Retrieval híbrido RRF(10) | HybridRetriever | `backend/app/rag/hybrid.py` | DocumentRetriever | ✅ | ✅ | ✅ refresco BM25 | ✅ | VERIFIED | suites + comparación dev |
| Embeddings HF por defecto | EmbeddingProvider | `backend/app/rag/embeddings.py` | EmbeddingProvider | ✅ | ✅ | — | ✅ stack | VERIFIED | provider + dev eval |
| Proveedor LLM intercambiable | Factory LLM | `backend/app/llm/factory.py` | LLMProvider | ✅ | — | ✅ | ✅ fake | VERIFIED | test_llm_contract |
| Generación Groq real | GroqProvider | `backend/app/llm/providers/groq.py` | LLMProvider | ✅ mock | — | — | — | BLOCKED | REM-072 (sin clave/presupuesto) |
| Generación local llama.cpp | LocalLLMProvider + perfil `local-llm` | `providers/local.py`, compose | LLMProvider | ✅ mock HTTP | ✅ | — | ⚠️ subconjunto | IMPLEMENTED | health + smoke + benchmark parcial (ver LOCAL_LLM.md) |
| Diagnóstico C verificado | Servicio `diagnostics` | `backend/app/diagnostics/` | HTTP propia | ✅ | ✅ Docker | ✅ | — | VERIFIED | test_diagnostics + curl Docker |
| Readiness degradado correcto | main/ChatService | `backend/main.py`, `ready()` | /health /ready | ✅ | — | — | ✅ | VERIFIED | suites API + stack |
| Benchmark tutor C (106 casos) | evaluation/benchmark_c | `generate_cases.py`, `c_benchmark.py` | esquema casos | ✅ validación | — | — | — | IMPLEMENTED | validación OK; ejecución completa con LLM real pendiente |
| Despliegue Docker-only | Compose | `docker-compose.yml` | — | — | ✅ | — | ✅ | VERIFIED | up idempotente, healthchecks |
| Seguridad/auditorías | CI + revisión | `.github/workflows/ci.yml` | — | ✅ | — | — | — | VERIFIED | pip-audit/npm audit = 0 |

## Cobertura de la matriz

- VERIFIED: comportamiento ejercitado por suites ejecutadas en esta pasada.
- IMPLEMENTED: implementado y parcialmente ejercitado (LLM local, benchmark completo).
- BLOCKED: REM-072 (Groq real). Sin credenciales reales en ningún caso.
