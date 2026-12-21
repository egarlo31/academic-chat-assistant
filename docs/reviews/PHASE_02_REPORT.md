# Phase 02 Report — Framework de evaluación de RAG y LLMs

- **Fase:** 2 (autorizada; F3 no iniciada)
- **Rama:** `feature/project-completion` (sin commits ni pushes)
- **Fecha:** 2026-12-21
- **Estado:** Completada con criterios pendientes de inferencia remota o revisión humana
- **Entregables:** este reporte, `EVALUATION_METHODOLOGY.md`, `DATASET_SPECIFICATION.md`, `ANNOTATION_GUIDELINES.md`, `EXPERIMENTAL_PROTOCOL.md`, `CORPUS_COVERAGE.md`, `BASELINE_RESULTS.md`, `ERROR_ANALYSIS.md`

---

## 1. Resumen

Se cerraron los bloqueos de la Fase 4 con embeddings reales (`nomic-embed-text`, 768d), se amplió el corpus a 10 documentos oficiales con licencias verificadas, se construyó un dataset de 101 casos con 84 spans verificados contra el corpus, se implementaron métricas de retrieval y evaluadores de generación, y se ejecutó la evaluación baseline de retrieval sobre el split de desarrollo con PostgreSQL, pgvector y Ollama reales.

Resultado principal: el documento correcto se recupera en el 95.3 % de los casos (top-5), pero el chunk exacto con la evidencia solo en el 50.8 %. La brecha entre ambos niveles es el hallazgo que guía la Fase 3.

No se ejecutaron llamadas facturables a Groq. Held-out no se evaluó.

## 2. Cierre de bloqueos de Fase 4

| Verificación | Resultado |
|---|---|
| Modelo | `nomic-embed-text:latest` |
| Digest | `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f` |
| Tamaño | 274,302,450 bytes |
| Detalles | familia `nomic-bert`, 137M, F16, contexto 2048, `embedding_length=768` |
| Dimensión real | 768 |
| Valores finitos | Sí |
| Norma de la consulta | 1.0 |
| `embed_documents` | 2 × 768, finitos |
| Almacenamiento/recuperación pgvector | Verificado en `rag_test_real` (Vector(768)) con `vector_dims` y `similarity_search` |
| Ingesta idempotente real | 3 chunks → 3 filas → 3 filas tras la segunda ingesta |

Pruebas: `pytest -m ollama` → **2 passed**. El ticket REM-060 pasa a `VERIFIED`.

También se descubrió que `PGVector` mantiene el tipo/dimensión de la tabla de embeddings por proceso: mezclar dimensiones en un mismo proceso reutiliza la primera. Se documenta como limitación operativa (una dimensión por proceso/despliegue) y como ticket abierto REM-069.

## 3. Ampliación controlada del corpus

- Corpus `demo-2026-12-20.3`: **10 documentos activos + 1 referencia restringida**, 592,352 bytes, **360 chunks** baseline.
- Fuentes: GNU C Reference Manual, GCC (standards, dialect options, link options), Clang UBSan, glibc (basic allocation, malloc examples, freeing, string length, formatted output).
- Licencias: GFDL-1.3+ (GNU), Apache-2.0 WITH LLVM-exception (Clang). POSIX queda como referencia no indexada; ISO C no se descarga por restricciones.
- Obtención reproducible: `scripts/fetch_demo_corpus.py --ipv4`, verificación SHA-256; se descargaron 10/10.
- Matriz de 17 dominios y huecos: `docs/evaluation/CORPUS_COVERAGE.md`.
- Huecos principales: biblioteca estándar incompleta, texto normativo ISO ausente, diagnósticos de compilador y C23 poco cubiertos.

El corpus se congela como `demo-2026-12-20.3` para los experimentos.

## 4. Dataset de evaluación

| Métrica | Valor |
|---|---:|
| Casos | 101 |
| Development | 81 |
| Held-out | 20 |
| Answerable | 84 |
| Unanswerable / ambiguous / out-of-domain | 7 / 6 / 4 |
| `documented_review` | 88 |
| `pending_validation` | 13 |
| Spans verificados | 84 |
| Spans no verificables | 0 |

- 21 categorías, incluidas factuales, conceptuales, interpretación de código, debugging, memoria, UB, estándares, ambiguas, fuera de dominio, evidencia insuficiente, documentación contradictoria y prompt injection.
- Validaciones: IDs duplicados, referencias inexistentes, spans inválidos, preguntas duplicadas/casi duplicadas, metadatos incompatibles y solapamiento de evidencia entre splits.
- **Calidad del ground truth (declaración honesta):** las respuestas se contrastaron con los spans documentales. **No hay validación por experto humano**; no se usa `human_reviewed`. Los 13 casos pendientes se excluyen de conclusiones.

## 5. Métricas y pruebas

Implementadas en `evaluation/metrics/`:

- Retrieval: Precision@k, Recall@k, Hit@k, MRR, nDCG@k (ganancias binarias), agregados con IC95.
- Generación determinista: validez/cobertura de citas, abstención, compatibilidad de versión heurística.
- Judge: rúbricas 0-5 para 9 métricas e interfaz `LLMJudge`; no ejecutado.
- Documento vs chunk: la comparación de chunking usa document-level como primaria para no favorecer granularidades.

Pruebas unitarias: **9 de métricas de retrieval + 10 de dataset/validación + 11 de generación = 30** con resultados matemáticamente conocidos.

## 6. Baseline de retrieval (dev, n=64)

| Nivel | Recall@5 | Hit@5 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|
| Chunk | 0.508 | 0.516 | 0.373 | 0.427 |
| Documento | **0.953** | **0.953** | **0.854** | — |

Latencia: media 20.3 ms, p50 18.9 ms, p95 27.0 ms, p99 41.4 ms.

Detalle por categoría y por k en `docs/evaluation/BASELINE_RESULTS.md`.

## 7. Análisis de errores

39 fallos sobre 64 casos:

| Categoría | Frecuencia |
|---|---:|
| `ranking_failure` | 15 |
| `within_document_retrieval_failure` | 13 |
| `incorrect_chunk_boundaries` | 8 |
| `missing_document` | 2 |
| `annotation_coverage_limitation` | 1 |

En 9 de los 39 el top-1 fue navegación/licencia/índice. Hipótesis para F3: chunking por secciones, hybrid retrieval, reranking, filtros y limpieza de boilerplate. Detalle en `docs/evaluation/ERROR_ANALYSIS.md`.

## 8. Framework de generación y presupuesto

- `evaluation/metrics/generation.py`: evaluadores deterministas y rúbricas.
- `evaluation/runners/generation_eval.py`: estimación de prompts y presupuesto; `--execute` existe pero **no se ejecutó**.
- Presupuesto estimado sobre 64 casos dev: **130,135 tokens** de generación + **670,185** del judge (9 métricas) = **800,320 tokens**.
- Es una aproximación `ceil(caracteres/4)`, no el tokenizer real. El coste monetario requiere la tarifa vigente de Groq y no se inventa.

## 9. Protocolo A/B/C

- **A (sin RAG):** preparado, no ejecutado.
- **B (RAG original):** retrieval ejecutado sobre corpus reconstruido. Se documenta como reproducción de la configuración, no del sistema histórico.
- **C (RAG optimizado):** planificado para F3; no ejecutado.

Condiciones constantes y reglas de decisión en `docs/evaluation/EXPERIMENTAL_PROTOCOL.md`.

## 10. Pruebas ejecutadas

```text
uv run pytest -q
99 passed, 8 deselected

uv run pytest -m integration backend/tests/integration -q   (TEST_POSTGRES_URL)
6 passed, 1 skipped

uv run pytest -m ollama backend/tests/integration -q         (TEST_POSTGRES_REAL_URL)
2 passed

uv run ruff check .
All checks passed!

cd frontend && npm run test:run
52 passed (6 archivos)

npm run lint        → OK
npm run build       → OK
```

Las 8 deseleccionadas: 1 benchmark de estrés, 5 de integración y 2 de Ollama (opt-in). No se ejecutaron groq real, e2e ni held-out.

## 11. Criterios de aceptación

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| 1 | Generación real de embeddings | ✅ | 768d, finitos, digest; 2 tests Ollama |
| 2 | Integración real PostgreSQL/pgvector | ✅ | 6 integration (incluye dimensión Ollama) + ingesta real de 768d |
| 3 | Corpus versionado y reproducible | ✅ | `corpus.demo.json` + fetch 10/10 verificado |
| 4 | Cobertura documental evaluada | ✅ | `CORPUS_COVERAGE.md` |
| 5 | Dataset con referencias verificables | ✅ (con salvedad) | 84 spans verificados; sin revisión humana |
| 6 | Separación development/held-out | ✅ | 81/20 por familia; validador sin avisos |
| 7 | Métricas de retrieval correctas | ✅ | 9 tests con valores conocidos |
| 8 | Pruebas unitarias de métricas | ✅ | 30 pruebas del framework |
| 9 | Evaluación reproducible del baseline | ✅ | `run_metadata.json`, `code_hash`, config, per-query |
| 10 | Resultados reales de retrieval | ✅ | `BASELINE_RESULTS.md` |
| 11 | Análisis de errores | ✅ | `ERROR_ANALYSIS.md` |
| 12 | Protocolo experimental A/B/C | ✅ | Configs + protocolo; B ejecutado en retrieval |
| 13 | Framework preparado para generación | ✅ preparado, no verificado | Runner y rúbricas; sin ejecución Groq |
| 14 | Ausencia de regresiones | ✅ | 99 backend, 52 frontend, build |
| 15 | Tickets actualizados con evidencia | ✅ | `REMEDIATION_TRACKER.md` |

**No se declara PASS completo:** el criterio 13 no está verificado con ejecución real y el ground truth no tiene validación humana.

## 12. Riesgos residuales

| ID | Riesgo | Nivel |
|---|---|---|
| P2-R1 | Ground truth sin validación humana | Alto |
| P2-R2 | n=64 answerable en dev; IC anchos | Alto |
| P2-R3 | Anotación de un solo span puede penalizar alternativas válidas | Medio |
| P2-R4 | Cobertura del corpus limitada (biblioteca estándar, ISO) | Alto |
| P2-R5 | Judge sin concordancia humana | Medio |
| P2-R6 | Sin generación real ni e2e | Alto |
| P2-R7 | Dimensión de embeddings cacheada por proceso | Bajo |
| P2-R8 | Held-out de 20 casos: poca potencia estadística | Medio |

## 13. Bloqueos

1. Generación y judge: requieren autorización de gasto en Groq.
2. Validación humana del dataset: requiere una persona.
3. Texto normativo ISO C: restricción de licencia.
4. Pruebas e2e reales: requieren backend/frontend levantados y servicios.

## 14. Decisiones pendientes

- Autorizar la ejecución de generación A/B y del judge (presupuesto de tokens ya estimado).
- Definir si se ampliará la biblioteca estándar del corpus.
- Confirmar si se acepta el dataset con `documented_review` como evidencia provisional.
- Decidir política de múltiples spans por caso para dataset v1.1.

## 15. Conformidad con restricciones

- F3 no iniciada.
- Retrieval no optimizado: parámetros del baseline intactos.
- Embeddings no sustituidos (se usó `nomic-embed-text`).
- Sin llamadas facturables.
- Sin commits ni pushes; `main` intacta.
- Sin métricas ni anotaciones inventadas; los casos no verificables y las limitaciones se declaran.
