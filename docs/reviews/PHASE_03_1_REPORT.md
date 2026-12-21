# Phase 03.1 Report — Retrieval Refinement

- **Fase:** 3.1 (extensión acotada de la Fase 3)
- **Rama:** `feature/project-completion` (sin commits ni pushes)
- **Fecha:** 2026-12-21
- **Estado:** Completada parcialmente: E11 (cross-encoder) queda bloqueada por falta de autorización de descarga; E12/E13 y la auditoría del pool se completaron.
- **Entregables:** este reporte, `CANDIDATE_RECALL_ANALYSIS.md`, `RERANKER_SELECTION.md`, `CONTEXT_EXPANSION_RESULTS.md`, `FINAL_RETRIEVAL_COMPARISON.md`, `DATASET_CHANGELOG.md`, `FINAL_RETRIEVAL_CONFIGURATION.md`

---

## 1. Resumen

Se auditó el candidate pool (top-50) de E0, RRF(10) y RRF(60); se investigaron y compararon cuatro cross-encoders sin descargar pesos; se implementaron y evaluaron expansión por vecinos y parent-child; se definió la política multi-span y se documentó el dataset v1.1 sin alterar anotaciones; y se aplicó una política explícita de selección que mantiene Hybrid RRF(10) como configuración final, con un margen reconocidamente estrecho frente a Hybrid 1000/0.

No se descargó ningún reranker. No se evaluó held-out. No hubo llamadas a Groq.

## 2. Preservación

- Resultados de Fases 2 y 3 intactos; los nuevos artefactos viven en `reports/experiments/phase3_1/`.
- Corpus `demo-2026-12-20.3`, dataset v1.0.0, E0 y C sin cambios.
- `nomic-embed-text` y su digest sin cambios.
- No se sobreescribió ningún resultado anterior.

## 3. Auditoría del candidate pool

Detalle en `CANDIDATE_RECALL_ANALYSIS.md`. Pool de 50, n=64:

| Config | R@3 | R@5 | R@10 | R@20 | R@50 | Hit@3 | MRR | Techo Hit@3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E0 dense | 0.383 | 0.508 | 0.617 | 0.703 | 0.766 | 0.391 | 0.380 | 0.766 |
| RRF10 | 0.484 | 0.578 | 0.625 | 0.711 | 0.781 | 0.484 | 0.403 | 0.781 |
| RRF60 | 0.469 | 0.547 | 0.656 | 0.727 | 0.781 | 0.469 | 0.411 | 0.781 |

- Fallos top-3 con evidencia en el pool (recuperables por reranking): 19 en RRF10, 20 en RRF60, 24 en E0.
- Fallos sin evidencia en el pool: 14 en RRF10/RRF60, 15 en E0.
- Clasificación de los 14 de RRF10: 5 de frontera de chunk, 6 dentro del documento, 3 de documento ausente (1 limitación de anotación probable: ARR-004).
- **Techo teórico de un reranker ideal sobre el pool: Hit@3 0.781, Recall@5 0.781.** Es una cota, no un resultado alcanzable.

## 4. Selección de cross-encoder

Detalle en `RERANKER_SELECTION.md`. Metadatos verificados (HF API/config, sin pesos):

| Modelo | Licencia | Params | Pesos | Máx. entrada |
|---|---|---:|---:|---:|
| MiniLM-L6-v2 | Apache-2.0 | 22.7 M | 90.9 MB | 512 |
| bge-reranker-base | MIT | 278 M | 1.11 GB | 514 |
| bge-reranker-v2-m3 | Apache-2.0 | 568 M | 2.27 GB | 8194 |
| Qwen3-Reranker-0.6B | Apache-2.0 | 596 M | 1.19 GB | 40960 |

**Seleccionado:** `cross-encoder/ms-marco-MiniLM-L6-v2` (el más ligero, Apache-2.0, ONNX arm64 disponible). Riesgo: orientado a inglés.

**No descargado.** La descarga requiere autorización; no se instaló PyTorch ni ONNX Runtime.

## 5. E11 — Reranking

**No ejecutado.** Sin modelo descargado no hay resultados reales que reportar. No se inventan. La interfaz (`Reranker`, `NoOpReranker`, `LexicalOverlapReranker`, `CrossEncoderReranker`) está implementada y probada con dobles. Plan y requisitos en `RERANKER_SELECTION.md`.

## 6. E12/E13 — Expansión de contexto

Detalle en `CONTEXT_EXPANSION_RESULTS.md`.

| Índice | Estrategia | Cobertura | Tokens | Chunks añadidos |
|---|---|---:|---:|---:|
| baseline | top-3 | 0.3828 | 659 | 0 |
| baseline | vecinos ±1 | 0.3828 | 671 | 0.11 |
| section | top-3 | 0.2969 | 507 | 0 |
| section | vecinos ±1 | **0.4062** | 696 | 1.50 |
| section | vecinos ±2 | 0.3672 | 706 | 1.78 |
| section | parent section | 0.2578 | 667 | 2.09 |

- La expansión por vecinos no mejora el ranking y solo en el índice estructural sube la cobertura (+0.109) a cambio de +190 tokens.
- Parent-child por sección empeora la cobertura (0.258 vs 0.297).
- Latencia de expansión <0.1 ms.
- No se compara Recall@k con cobertura de contexto.

## 7. Ground truth y dataset v1.1

Detalle en `DATASET_CHANGELOG.md`.

- No se modificó ninguna anotación. Cualquier cambio tras observar rankings sesgaría el ground truth.
- v1.0.0 sigue activo.
- El esquema y el validador admiten múltiples spans (probado con 2 spans verificados).
- La política define evidencia alternativa suficiente, complementaria necesaria, parcialmente relevante e irrelevante.
- Una futura v1.1 se revisará de forma independiente, con changelog, y exigirá reejecutar baselines y reportar por versión.

## 8. Comparación final y configuración

Detalle en `FINAL_RETRIEVAL_COMPARISON.md` y `FINAL_RETRIEVAL_CONFIGURATION.md`.

Política explícita:

1. Restricciones duras: DocR@5 ≥ 0.93, p95 ≤ 150 ms, p99 ≤ 300 ms.
2. Primaria: Hit@3 (top-k operativo).
3. Una diferencia solo cuenta si su IC95 pareado excluye 0.
4. En empate, fórmula ponderada: 0.30·Hit@3 + 0.20·R@5 + 0.20·MRR + 0.10·DocR@5 + 0.10·tokens + 0.10·complejidad.

Resultado: **RRF(10), score 0.5595**, frente a c1000o0 (0.5550), RRF60 (0.5524) y E0 (0.5459).

Por qué RRF(10) frente a c1000o0: la ventaja de c1000o0 en Hit@3/R@5 es de **una consulta** y no es significativa; RRF(10) tiene mejor MRR/nDCG y reutiliza el índice baseline. La decisión es marginal y sensible a los pesos: si se prioriza Hit@3 o no se penaliza la complejidad, gana c1000o0. Se documenta, no se oculta.

## 9. Análisis estadístico

- Bootstrap pareado de Fase 3: única mejora significativa de R@5, RRF10 (+0.070, IC [+0.016,+0.141]), sin corrección múltiple.
- En 3.1 no se añadieron pruebas de significancia para cobertura de contexto ni para Hit@3 entre RRF10 y c1000o0. Se declara la limitación.
- Sin held-out.

## 10. Recursos

| Recurso | Valor |
|---|---|
| Índices existentes | 9 colecciones, 181-783 chunks, 1.04-3.36 MB |
| Construcción de índice | 4.89-9.60 s |
| Retrieval dense | ~20-22 ms de media |
| Reranker | No ejecutado |
| Memoria del reranker | No medida |
| Memoria BM25 | No medida |

## 11. Pruebas ejecutadas

```text
uv run pytest -q
136 passed, 8 deselected

TEST_POSTGRES_URL=... uv run pytest -m integration backend/tests/integration
5 passed, 2 deselected

TEST_POSTGRES_URL=... TEST_POSTGRES_REAL_URL=... uv run pytest -m ollama backend/tests/integration
2 passed, 5 deselected

uv run ruff check .        → All checks passed
cd frontend && npm run test:run → 52 passed
npm run lint               → OK
npm run build              → OK
```

## 12. Limitaciones

- E11 no ejecutado; H6 sigue sin evaluar.
- Techo de reranking 0.781: cota irreversible con el pool actual.
- Cobertura de contexto medida contra chunks relevantes, no calidad de respuesta.
- Parent-child solo en una forma (sección).
- Sin validación humana del dataset.
- n=64; IC anchos; múltiples comparaciones sin corregir.
- La elección RRF10 es marginal.
- Corpus de 10 documentos.

## 13. Bloqueos

1. Descarga del cross-encoder: requiere autorización (REM-074).
2. Validación humana del dataset (REM-073).
3. Generación A/B/C con Groq: requiere presupuesto (REM-072).
4. Colección legada y migración histórica (REM-065/066).

## 14. Decisiones pendientes

- Autorizar la descarga de MiniLM (ONNX o PyTorch) y ejecutar E11.
- Aceptar RRF10 como final o cambiar a c1000o0 si se prioriza Hit@3.
- Crear dataset v1.1 con revisión independiente.
- Ampliar biblioteca estándar del corpus.
- Autorizar evaluación de generación.

## 15. Conformidad

- Sin llamadas facturables ni judge remoto.
- Held-out no evaluado.
- Corpus no ampliado.
- `nomic-embed-text` no sustituido.
- Sin migraciones ni borrado de colecciones.
- F5 no iniciada; `main` intacta; sin commits ni pushes.
- Sin resultados inventados: E11/H6 se declaran no ejecutados.
