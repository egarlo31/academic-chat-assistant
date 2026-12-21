# Baseline Retrieval Results

- **Ejecución:** `reports/experiments/baseline_dev_v1`
- **run_id:** `20261221T061445Z_bb0d8bd0`
- **Fecha:** 2026-12-21
- **Commit:** `4a83d67` (rama `feature/project-completion`, working tree con cambios sin commit)
- **code_hash:** `bb0d8bd017270235f9fd5deb8ae1a27d449a829d3ced96941b6aab0bdc73f70c`
- **Dataset:** `evaluation/datasets/dev.jsonl` v1.0.0 (81 casos; 64 answerable evaluados, 17 omitidos)
- **Corpus:** `demo-2026-12-20.3` (10 documentos activos, 360 chunks)
- **Índice:** `eval_baseline_demo_v1`, `index_version=218ee8da1fdf`
- **Embeddings:** `nomic-embed-text` 768d, digest `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f`
- **Configuración:** chunking baseline 1000/200, dense retrieval coseno, top-k=10 para evaluación, sin filtros, sin reranking, `min_score=null`
- **Entorno:** macOS arm64, 10 CPUs, Python 3.12.13, PostgreSQL 18 + pgvector 1.0.0, Ollama local
- **Held-out:** **no evaluado** (reservado para la configuración final)

---

## 1. Construcción del índice (embeddings reales)

| Ejecución | Documentos | Chunks | Registros antes | Registros después | Duración |
|---|---:|---:|---:|---:|---:|
| Primera ingesta | 10 | 360 | 0 | 360 | 6.297 s |
| Segunda ingesta idéntica | 10 | 360 | 360 | 360 | 5.463 s |

Sin duplicados ni errores. Confirma idempotencia con `nomic-embed-text` real.

## 2. Métricas de retrieval

### 2.1 Nivel chunk (n=64)

| Métrica | Media | IC95 |
|---|---:|---|
| Precision@1 | 0.2969 | [0.184, 0.410] |
| Recall@1 | 0.2891 | [0.178, 0.400] |
| Hit Rate@1 | 0.2969 | [0.184, 0.410] |
| MRR | 0.3731 | [0.269, 0.477] |
| Precision@3 | 0.1302 | [0.090, 0.170] |
| Recall@3 | 0.3828 | [0.264, 0.502] |
| Hit Rate@3 | 0.3906 | [0.270, 0.511] |
| nDCG@3 | 0.3398 | [0.230, 0.449] |
| Precision@5 | 0.1031 | [0.078, 0.128] |
| Recall@5 | 0.5078 | [0.385, 0.630] |
| Hit Rate@5 | 0.5156 | [0.392, 0.639] |
| nDCG@5 | 0.3908 | [0.286, 0.496] |
| Precision@10 | 0.0641 | [0.051, 0.077] |
| Recall@10 | 0.6172 | [0.498, 0.736] |
| Hit Rate@10 | 0.6250 | [0.505, 0.745] |
| nDCG@10 | 0.4267 | [0.326, 0.527] |

### 2.2 Nivel documento (deduplicado, n=64)

| Métrica | Media |
|---|---:|
| Precision@5 | 0.1906 |
| Recall@5 | **0.9531** |
| Hit Rate@5 | **0.9531** |
| MRR | **0.8542** |

`Precision@5` a nivel documento está acotada a 0.2 porque cada caso tiene normalmente un solo documento relevante y k=5; no debe interpretarse como baja calidad.

### 2.3 Latencia de retrieval (n=64)

| Métrica | Valor |
|---|---:|
| Media | 20.282 ms |
| p50 | 18.863 ms |
| p95 | 26.955 ms |
| p99 | 41.449 ms |
| Máximo | 56.717 ms |

Incluye embedding de la consulta en Ollama + búsqueda pgvector. No incluye generación.

## 3. Resultados por categoría (chunk-level)

| Categoría | n | Recall@5 | Hit@5 |
|---|---:|---:|---:|
| compiler_extensions | 3 | 1.000 | 1.000 |
| data_types | 3 | 1.000 | 1.000 |
| contradictory_documentation | 1 | 1.000 | 1.000 |
| control_flow | 2 | 1.000 | 1.000 |
| standards_compatibility | 6 | 0.833 | 0.833 |
| standard_library | 5 | 0.800 | 0.800 |
| dynamic_memory | 4 | 0.750 | 0.750 |
| functions | 3 | 0.667 | 0.667 |
| undefined_behavior | 5 | 0.600 | 0.600 |
| preprocessor | 4 | 0.500 | 0.500 |
| code_interpretation | 4 | 0.500 | 0.500 |
| operators | 4 | 0.250 | 0.250 |
| structs_unions | 4 | 0.125 | 0.250 |
| compilation_linking | 5 | 0.200 | 0.200 |
| pointers | 4 | 0.000 | 0.000 |
| arrays | 4 | 0.000 | 0.000 |
| debugging | 3 | 0.000 | 0.000 |

## 4. Casos fallidos

39 de 64 casos no aciertan ningún chunk relevante en top-3. El análisis completo por categoría de error está en `docs/evaluation/ERROR_ANALYSIS.md`.

Ejemplos verificables:

| Caso | Esperado | Top-1 real | Problema |
|---|---|---|---|
| PTR-001 | gnu-c-reference-manual | gnu-c-reference-manual (chunk de preprocesador) | Documento correcto, chunk incorrecto |
| MEM-002 | glibc-basic-allocation | gnu-c-reference-manual | Documento esperado ausente del top-10 |
| ARR-004 | clang-ubsan | gnu-c-reference-manual (sección de arrays) | Evidencia alternativa no anotada |
| CMP-004 | gcc-c-dialect-options | gcc-standards | Documento esperado en rank 2; relevante en rank 8 |

## 5. Interpretación

1. **La cobertura documental es buena:** en 95.3 % de los casos el documento correcto aparece en top-5, con MRR 0.854. El corpus contiene material del tema.
2. **La selección de chunk es el cuello de botella:** recall@5 chunk-level cae a 0.508 y top-1 acierta solo 29.7 %. El problema no es «no encontrar el documento», sino «no encontrar el pasaje».
3. Las categorías conceptuales amplias (pointers, arrays, debugging, structs) rinden peor que las que usan identificadores distintivos (`-std=`, `extern`, `malloc`).
4. Hay ruido de navegación/licencia en varios top-1 (ver análisis de errores), lo que sugiere mejorar la extracción de contenido.
5. La longitud del manual GNU (191k caracteres, 239 chunks) diluye la evidencia en un mar de texto: hipótesis para chunking por secciones.

## 6. Limitaciones

- n=64; IC95 anchos (p. ej. recall@5 ∈ [0.385, 0.630]).
- Anotación de un solo span/fuente por caso; puede haber falsos negativos.
- Revisión asistida por IA, sin validación humana.
- Corpus de demostración (10 documentos), no el corpus histórico.
- Embeddings de documentos y consulta con el mismo modelo, pero el corpus es pequeño y heterogéneo.
- No se midió generación ni calidad de respuesta (requiere Groq, no autorizado).
- Held-out no se evaluó.

## 7. Reproducción

Ver `docs/evaluation/EXPERIMENTAL_PROTOCOL.md` y los comandos de `docs/reviews/PHASE_02_REPORT.md`. Los artefactos crudos están en `reports/experiments/baseline_dev_v1/`.
