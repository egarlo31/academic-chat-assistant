# Phase 03 Report — Optimización experimental del RAG

- **Fase:** 3 (autorizada; F5 no iniciada)
- **Rama:** `feature/project-completion` (sin commits ni pushes)
- **Fecha:** 2026-12-21
- **Estado:** Completada. Los objetivos de calidad de recuperación **no** se alcanzaron; sí los de latencia y cobertura documental. H6 y H9 no evaluadas.
- **Entregables:** este reporte, `OPTIMIZATION_HYPOTHESES.md`, `EXPERIMENT_REGISTRY.md`, `RETRIEVAL_COMPARISON.md`, `ABLATION_STUDY.md`, `OPTIMIZED_CONFIGURATION.md`, `OPTIMIZATION_ERROR_ANALYSIS.md`, `QUALITY_LATENCY_TRADEOFFS.md`

---

## 1. Resumen

Se reprodujo el baseline E0 con métricas idénticas a la Fase 2 y se ejecutaron 21 configuraciones experimentales sobre el corpus congelado, con PostgreSQL 18 + pgvector 1.0.0 y `nomic-embed-text` reales. La mejor dirección es el **hybrid retrieval dense+BM25 con RRF**, que mejora R@5 de 0.508 a 0.578 (RRF10) con latencia p95 de 39.4 ms. La mejora de R@5 es la única del bloque híbrido cuyo IC95 excluye cero; MRR y nDCG no mejoran significativamente. Ninguna hipótesis de sistema queda confirmada y los objetivos de calidad de chunk (R@5 ≥ 0.70, Hit@5 ≥ 0.75, MRR ≥ 0.55) no se alcanzan.

Held-out no se evaluó. No se hicieron llamadas a Groq.

## 2. Reconciliación metodológica (sin modificar resultados previos)

| Inconsistencia | Verificación |
|---|---|
| Top-K 3 vs métricas @5 | **No hay contradicción:** `RAG_TOP_K=3` es el Top-K operativo de la API. La evaluación recupera hasta k=10 para poder calcular métricas @1, @3, @5 y @10. `BASELINE_RESULTS.md` destaca @5 porque es el punto de comparación de calidad; los valores @1/@3/@10 están en `metrics.json`. |
| 39 fallos vs 64 consultas | 39 son los casos con `hit@3 = 0` de las 64 answerable de dev. Los otros 25 tienen al menos un chunk relevante en top-3. `hit@3 = 25/64 = 0.3906`, coherente con el artefacto. |
| Casos `pending_validation` | Los 13 se inspeccionaron: son 4 ambiguos, 4 de evidencia insuficiente, 2 de documentación contradictoria y 3 de prompt injection, **todos no-answerable**. Por tanto no entraron en las 64 métricas de retrieval. |
| 101 / 84 / 64 | 101 = 81 dev + 20 held-out. 84 answerable = 64 dev + 20 held-out. 81 dev = 64 answerable + 17 no answerable (7 unanswerable, 6 ambiguous, 4 out-of-domain). |

Esta aclaración no cambia ningún resultado original: E0 se reejecutó y reprodujo exactamente R@5 0.508, MRR 0.373, DocR@5 0.953.

## 3. Congelación experimental

Sin cambios en: corpus `demo-2026-12-20.3` (10 documentos activos), hashes documentales, dataset v1.0.0, splits dev/held-out, `nomic-embed-text` (digest `0a109f42…`), chunking 1000/200 de la línea base, prompt y parámetros de generación. Held-out no se usó para seleccionar configuración.

## 4. Experimentos ejecutados

21 configuraciones: E0, E1, E2, E3 (7 variantes, incluida la de control), E4, E5, E7, E8 y E9 (7 variantes). E6 no se ejecutó por falta de modelo cross-encoder local autorizado. Detalle completo en `EXPERIMENT_REGISTRY.md`.

### 4.1 Resultados principales (chunk-level, n=64)

| Configuración | R@5 | Hit@5 | MRR | nDCG@5 | DocR@5 | p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| E0 baseline | 0.508 | 0.516 | 0.373 | 0.391 | 0.953 | 38.8 |
| E1 clean | 0.500 | 0.516 | 0.378 | 0.387 | 0.953 | 34.8 |
| E2 section | 0.398 | 0.453 | 0.345 | 0.318 | 0.938 | 38.1 |
| E3-1000-0 | 0.531 | 0.531 | 0.325 | 0.370 | 0.938 | 36.3 |
| E3-1000-100 | 0.516 | 0.516 | 0.321 | 0.357 | 0.953 | 33.4 |
| E3-2000-400 | 0.422 | 0.438 | 0.280 | 0.294 | 0.922 | 37.8 |
| E4 BM25 | 0.188 | 0.188 | 0.151 | 0.132 | 0.875 | 1.1 |
| E5 hybrid RRF60 | 0.547 | 0.547 | **0.403** | 0.429 | 0.953 | 39.5 |
| E7 filter | 0.523 | 0.531 | 0.374 | 0.397 | 0.953 | 38.8 |
| E8 diversity | 0.391 | 0.406 | 0.336 | 0.345 | 0.922 | 40.1 |
| **E9-H-rrf10** | **0.578** | **0.578** | 0.394 | **0.436** | 0.938 | 39.4 |
| E9-H-c1000o0 | **0.586** | **0.594** | 0.379 | 0.421 | 0.953 | 36.9 |

Tabla completa y comparaciones pareadas: `RETRIEVAL_COMPARISON.md`.

## 5. Análisis estadístico

Bootstrap pareado por consulta, 2000 remuestras, seed 42, IC95, sin corrección por comparaciones múltiples:

- **Mejora con IC que excluye cero:** E9-H-rrf10 en R@5 (+0.070, IC [+0.016, +0.141]).
- **Empeoramientos con IC que excluye cero:** E2 (R@5, nDCG@5), E4 (todas), E8 (R@5, MRR, nDCG@5), E3-1000-0 y E3-1000-100 (MRR), E3-1500-300 y E3-2000-400 (MRR, nDCG@5).
- **Sin diferencia significativa:** E1, E5, E7, E9-H-c1000o0, E9 en general (salvo lo indicado).

Con 20+ comparaciones, un único IC que excluye cero es evidencia **exploratoria**, no confirmatoria.

## 6. Objetivos de ingeniería

| Objetivo | Umbral | C candidata | Estado |
|---|---|---:|---|
| Chunk Recall@5 | ≥ 0.70 | 0.578 | **No alcanzado** |
| Chunk Hit@5 | ≥ 0.75 | 0.578 | **No alcanzado** |
| Chunk MRR | ≥ 0.55 | 0.394 | **No alcanzado** |
| Document Recall@5 | ≥ 0.93 | 0.938 | Alcanzado (margen mínimo) |
| p95 latencia | ≤ 150 ms | 39.4 ms | Alcanzado |
| p99 latencia | ≤ 300 ms | 56.4 ms | Alcanzado |

No se manipuló el dataset ni las condiciones para alcanzar los umbrales.

## 7. Configuración C propuesta

`C-hybrid-rrf10-baseline-chunking`: dense + BM25, RRF k=10, pool 50, chunking baseline 1000/200, top-k operativo 3, sin reranking/filtros/diversidad. Congelada en `OPTIMIZED_CONFIGURATION.md`.

Se elige por mejor R@5 y nDCG@5, complejidad moderada y latencia casi idéntica. **No** se declara superior en generación ni confirmada en retrieval.

## 8. Ablation study

El dense es el componente dominante; BM25 solo es inviable (R@5 0.188) pero aporta +0.070 al fusionarse. RRF k=10 maximiza recall y k≥30 maximiza MRR. Diversificación (−0.094), limpieza (−0.078) y filtro (neutro) no aportan. Detalle en `ABLATION_STUDY.md`.

## 9. Análisis de errores residual

33 fallos con la candidata (vs 39 del baseline): 13 dentro del documento, 9 de ranking, 7 de fronteras, 4 de documento ausente. El híbrido reduce ranking (15→9) pero no los fallos de chunk dentro del documento. Detalle en `OPTIMIZATION_ERROR_ANALYSIS.md`.

## 10. Pruebas ejecutadas

```text
uv run pytest -q
129 passed, 8 deselected

TEST_POSTGRES_URL=... uv run pytest -m integration backend/tests/integration
5 passed, 2 deselected

TEST_POSTGRES_URL=... TEST_POSTGRES_REAL_URL=... uv run pytest -m ollama backend/tests/integration
2 passed, 5 deselected

uv run ruff check .        → All checks passed
cd frontend && npm run test:run → 52 passed
npm run lint               → OK
npm run build              → OK
```

Las dimensiones 8 y 768 se ejecutan en **procesos separados**: `PGVector` fija la dimensión de la tabla en el primer uso del proceso (REM-069).

## 11. Criterios de aceptación

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| 1 | Baseline reproducible | ✅ | E0 = Fase 2 (R@5 0.508, MRR 0.373, DocR@5 0.953) |
| 2 | Inconsistencia Top-K 3/5 resuelta | ✅ | Sección 2 |
| 3 | Corpus congelado | ✅ | `demo-2026-12-20.3` |
| 4 | Dataset versionado | ✅ | v1.0.0 sin cambios |
| 5 | Experimentos controlados | ✅ | 21 configuraciones |
| 6 | Comparación cuantitativa | ✅ | `RETRIEVAL_COMPARISON.md` |
| 7 | Calidad y latencia | ✅ | `QUALITY_LATENCY_TRADEOFFS.md` |
| 8 | Ablation study | ✅ | `ABLATION_STUDY.md` |
| 9 | Análisis estadístico | ✅ | Bootstrap pareado |
| 10 | Configuración C seleccionada y congelada | ✅ | `OPTIMIZED_CONFIGURATION.md` |
| 11 | Held-out preservado | ✅ | No evaluado |
| 12 | Pruebas exitosas | ✅ | 129 + 5 + 2 + 52 |
| 13 | Sin regresiones | ✅ | Suites y build |
| 14 | Tickets actualizados | ✅ | `REMEDIATION_TRACKER.md` |
| 15 | Limitaciones explícitas | ✅ | Secciones 12 y docs |

Los objetivos de calidad de retrieval no forman parte de los 15 criterios de aceptación de proceso, pero se reportan como no alcanzados.

## 12. Limitaciones

- n=64; IC95 anchos; sin corrección por comparaciones múltiples.
- Ground truth sin validación humana y de un solo span por caso.
- Corpus de demostración de 10 documentos; no cubre toda la biblioteca estándar ni ISO C.
- H6 (reranking) no evaluada; H9 (múltiples spans) no evaluada.
- Latencia de una sola corrida local, sujeta a carga.
- No se midió memoria del índice BM25.
- No se evaluó generación ni held-out.

## 13. Bloqueos

1. Modelo cross-encoder: requiere informar tamaño/licencia y autorización de descarga.
2. Validación humana del dataset: requiere una persona.
3. Generación A/B/C: requiere autorización de gasto en Groq.
4. Texto normativo ISO C: restricción de licencia.

## 14. Decisiones pendientes

- ¿Se autoriza descargar un cross-encoder para E6?
- ¿Se prioriza R@5 (RRF10) o MRR (RRF60) como configuración C definitiva?
- ¿Se crea un dataset v1.1 con múltiples spans?
- ¿Se amplía la biblioteca estándar del corpus?
- ¿Se autoriza la evaluación de generación A/B/C?

## 15. Conformidad con restricciones

- Sin llamadas facturables ni judge remoto.
- Held-out no evaluado.
- Corpus no ampliado durante los experimentos.
- Embeddings no sustituidos.
- Sin migración ni eliminación de colecciones existentes.
- F5 no iniciada; `main` intacta (`4a83d67`); sin commits ni pushes.
- Sin resultados inventados: E6/H6/H9 y los objetivos no alcanzados se declaran como tales.
