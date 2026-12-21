# Error Analysis — Baseline de Retrieval (dev)

- **Ejecución:** `reports/experiments/baseline_dev_v1` (`run_id=20261221T061445Z_bb0d8bd0`)
- **Commit:** `4a83d67` + cambios sin commit; `code_hash` en `run_metadata.json`
- **Dataset:** `evaluation/datasets/dev.jsonl` v1.0.0 (81 casos; 64 evaluables, 17 sin evidencia)
- **Corpus:** `demo-2026-12-20.3` · **Índice:** `218ee8da1fdf`
- **Embeddings:** `nomic-embed-text` (768d, digest `0a109f42…`), Ollama real
- **Retrieval:** dense, cosine, top-k=10 para evaluación, chunking baseline 1000/200
- **Fecha:** 2026-12-21

---

## 1. Resultado global

| Nivel | recall@5 | hit@5 | MRR | precisión@1 |
|---|---:|---:|---:|---:|
| Chunk | 0.508 | 0.516 | 0.373 | 0.297 |
| Documento (deduplicado) | **0.953** | **0.953** | **0.854** | — |

Latencia de retrieval: media 20.3 ms · p50 18.9 ms · p95 27.0 ms · p99 41.4 ms (n=64).

**Hallazgo principal:** el documento correcto se recupera casi siempre, pero el fragmento exacto que contiene la evidencia falla la mitad de las veces. Es un problema de granularidad/ranking dentro del documento, no de cobertura del corpus.

## 2. Método de clasificación

Para cada caso con `hit@3 = 0` se calcularon: rango del primer chunk relevante, rango del primer chunk del documento esperado, si se recuperó un chunk adyacente al relevante (|índice| ≤ 1) y una vista previa del top-1. La etiqueta primaria se asigna con esta regla y revisión manual:

1. Documento esperado ausente del top-10 → `missing_document`.
2. Documento presente y primer relevante en rank > 3 → `ranking_failure`.
3. Sin chunk relevante pero con chunk adyacente → `incorrect_chunk_boundaries`.
4. Sin chunk relevante ni adyacente, documento presente → `within_document_retrieval_failure`.
5. Evidencia alternativa válida no anotada → `annotation_coverage_limitation`.

Las categorías no son mutuamente excluyentes; se registra una primaria y se anotan factores secundarios. Es una revisión asistida por IA, no una validación humana.

## 3. Frecuencia de errores (39 fallos sobre 64 casos)

| Categoría | Frecuencia | % de fallos | Casos |
|---|---:|---:|---|
| `ranking_failure` | 15 | 38.5 % | FUN-002, MEM-001, LIB-002, LIB-005, CMP-001, CMP-003, CMP-004, STD-002, STD-004, STD-005, EXT-001, EXT-002, CODE-001, CODE-002, DBG-002 |
| `within_document_retrieval_failure` | 13 | 33.3 % | PTR-001, PTR-002, PTR-005, PTR-006, ARR-001, ARR-005, STU-002, OPE-001, PRE-002, PRE-004, UB-002, UB-003, DBG-001 |
| `incorrect_chunk_boundaries` | 8 | 20.5 % | ARR-003, STU-001, STU-003, OPE-002, OPE-004, FUN-001, CMP-002, DBG-004 |
| `missing_document` | 2 | 5.1 % | MEM-002, CODE-005 |
| `annotation_coverage_limitation` | 1 | 2.6 % | ARR-004 |

## 4. Análisis por categoría

### 4.1 `ranking_failure` (15)

- **Evidencia:** el chunk relevante está en el top-10 pero fuera del top-3; p. ej. FUN-002 en rank 4, LIB-002 en rank 10, CMP-004 en rank 8, CODE-002 en rank 10. El documento esperado suele estar en rank 1-2.
- **Impacto:** con `RAG_TOP_K=3` de producción, la evidencia no llegaría al prompt; con top-10 sí, pero en una posición tardía.
- **Causa probable:** ranking denso sin señal léxica ni reranking; chunks grandes y heterogéneos con muchos temas en un mismo vector.
- **Hipótesis de solución (F3):** reranking cross-encoder, hybrid BM25+dense con RRF, deduplicación y presupuesto de contexto por diversidad.

### 4.2 `within_document_retrieval_failure` (13)

- **Evidencia:** el documento correcto está en rank 1 (o 2) y, sin embargo, ningún chunk relevante entra en top-10. Ejemplos: PTR-001 con top-1 del preprocesador; PTR-002 con una página de traducción; STU-002 con el texto de licencia; PRE-002 con licencia; DBG-001 con un índice.
- **Impacto:** el LLM recibiría contexto del documento correcto pero no la evidencia necesaria.
- **Causa probable:** el documento es un manual enorme; el embedding de la consulta se parece más a secciones genéricas que al pasaje exacto. Contribuye el ruido de navegación/licencia dentro del texto indexado.
- **Hipótesis:** chunking por secciones (modo `--section-aware`, ya implementado), eliminación de boilerplate, hybrid retrieval y reranking.

### 4.3 `incorrect_chunk_boundaries` (8)

- **Evidencia:** el chunk relevante no aparece, pero sí un chunk contiguo (|índice| ≤ 1): ARR-003, STU-001, STU-003, OPE-002, OPE-004, FUN-001, CMP-002, DBG-004.
- **Impacto:** la evidencia está partida entre dos chunks; uno de ellos contiene la mayor parte del span.
- **Causa probable:** `RecursiveCharacterTextSplitter` corta por caracteres sin respetar secciones ni bloques de código.
- **Hipótesis:** chunking por secciones/estructura y solapamiento justificado; evaluar en F3 con las mismas métricas.

### 4.4 `missing_document` (2)

- **Evidencia:** MEM-002 (malloc de cadena) recuperó el manual GNU, no glibc; CODE-005 (acceso fuera de límites) recuperó un chunk de operadores bit a bit.
- **Impacto:** no hay evidencia del documento anotado en el top-10.
- **Causa probable:** consulta corta y genérica; un único documento anotado cuando el tema aparece en varios.
- **Hipótesis:** hybrid retrieval, filtros por metadatos de tema y ampliación de anotaciones.

### 4.5 `annotation_coverage_limitation` (1)

- **Evidencia:** ARR-004 esperaba `clang-ubsan` pero el top-1 fue la sección de arreglos del manual GNU, que también explica índices fuera de límites.
- **Impacto:** el sistema puede ser penalizado por recuperar una fuente válida no anotada.
- **Causa:** anotación de una sola fuente por caso.
- **Hipótesis:** permitir múltiples spans/fuentes por caso en dataset v1.1, con revisión; no modificar el dataset tras ver resultados sin documentarlo.

## 5. Factor secundario: ruido de navegación y licencias

En **9 de los 39 fallos** el top-1 es un chunk de navegación, licencia o índice en lugar de contenido técnico (PTR-002, PTR-006, STU-002, PRE-002, CODE-001, DBG-001, CMP-001, MEM-001, DBG-002). Es una observación cualitativa verificable en `per_query.jsonl`.

- **Impacto:** desplaza evidencia y contamina embeddings.
- **Hipótesis:** extracción de contenido principal (readability), modo `--section-aware`, filtros de boilerplate por heurísticas y revisión del corpus.

## 6. Categorías con peor rendimiento

`recall@5` por categoría (n entre paréntesis): pointers 0.00 (4), arrays 0.00 (4), debugging 0.00 (3), structs_unions 0.125 (4), operators 0.25 (4), compilation_linking 0.20 (5). Las mejores: compiler_extensions 1.0 (3), data_types 1.0 (3), standards_compatibility 0.83 (6), standard_library 0.80 (5).

Las consultas con identificadores muy distintivos (`-std=c11`, `extern`) recuperan mejor que las conceptuales genéricas («¿qué es un puntero?»), coherente con un retrieval puramente denso.

## 7. Limitaciones

- n=64; los intervalos de confianza al 95 % son anchos (p. ej. recall@5 ∈ [0.385, 0.630]). No permiten conclusiones finas entre configuraciones.
- Anotación de una sola fuente/pasaje por caso; puede penalizar alternativas válidas.
- Clasificación de errores asistida por IA, sin revisión humana.
- Los embeddings de los documentos y de la consulta usan el mismo modelo, pero el corpus es una muestra pequeña y heterogénea.
- No se midió generación de respuestas (requiere Groq, no autorizado).

## 8. Hipótesis priorizadas para Fase 3

| ID | Hipótesis | Métrica esperada | Coste |
|---|---|---|---|
| H1 | Chunking por secciones reduce `incorrect_chunk_boundaries` | recall@5 chunk-level ↑ | Medio (reindexar) |
| H2 | Hybrid BM25 + dense + RRF mejora consultas con identificadores | MRR ↑, hit@3 ↑ | Medio |
| H3 | Reranking cross-encoder mejora `ranking_failure` | nDCG@5 ↑, MRR ↑ | Alto (latencia) |
| H4 | Filtros por metadatos (documento/tema/estándar) reducen ruido | precision@5 ↑ | Bajo-medio |
| H5 | Limpieza de boilerplate en ingesta | recall@5 ↑ en manual GNU | Bajo |
| H6 | Ampliar anotaciones a múltiples spans | reducción de falsos fallos | Bajo (revisión) |
| H7 | Presupuesto de contexto por diversidad de documentos | calidad de generación ↑ | Medio (depende de F5) |

Cada hipótesis deberá evaluarse sobre el split de desarrollo con la misma metodología y confirmarse (o no) en held-out solo al final.
