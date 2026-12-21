# Experiment Registry

- **Run de referencia:** `reports/experiments/phase3/registry.json`
- **Fecha:** 2026-12-21
- **Commit:** `4a83d67` (rama `feature/project-completion`, con cambios sin commit)
- **code_hash:** ver `registry.json` → `run_metadata.code_hash`
- **Dataset:** `evaluation/datasets/dev.jsonl` v1.0.0 (81 casos; 64 answerable evaluados)
- **Corpus:** `demo-2026-12-20.3` (10 documentos activos)
- **Embedding:** `nomic-embed-text`, 768d, digest `0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f`
- **PostgreSQL:** 18 + pgvector 1.0.0, base aislada `rag_test_real` (`127.0.0.1:55433`)
- **Held-out:** no evaluado

## 1. Experimentos

| ID | Descripción | Índice | Modo | n | Estado | Artefacto |
|---|---|---|---|---:|---|---|
| E0 | Baseline dense 1000/200 | baseline | dense | 64 | Ejecutado | `E0/` |
| E1 | Boilerplate removal | clean | dense | 64 | Ejecutado | `E1/` |
| E2 | Chunking estructural | section | dense | 64 | Ejecutado | `E2/` |
| E3-500-100 | Chunking 500/100 | c500o100 | dense | 64 | Ejecutado | `E3-500-100/` |
| E3-750-150 | Chunking 750/150 | c750o150 | dense | 64 | Ejecutado | `E3-750-150/` |
| E3-1000-0 | Chunking 1000/0 | c1000o0 | dense | 64 | Ejecutado | `E3-1000-0/` |
| E3-1000-100 | Chunking 1000/100 | c1000o100 | dense | 64 | Ejecutado | `E3-1000-100/` |
| E3-1000-200 | Control = E0 | baseline | dense | 64 | Ejecutado (idéntico a E0) | `E3-1000-200/` |
| E3-1500-300 | Chunking 1500/300 | c1500o300 | dense | 64 | Ejecutado | `E3-1500-300/` |
| E3-2000-400 | Chunking 2000/400 | c2000o400 | dense | 64 | Ejecutado | `E3-2000-400/` |
| E4 | BM25 | baseline | bm25 | 64 | Ejecutado | `E4/` |
| E5 | Híbrido RRF(60) | baseline | hybrid | 64 | Ejecutado | `E5/` |
| E6 | Cross-encoder reranking | — | rerank | 0 | **No ejecutado** | — |
| E7 | Filtro por compilador | baseline | dense_filter | 64 | Ejecutado | `E7/` |
| E8 | Diversificación | baseline | dense_diversity | 64 | Ejecutado | `E8/` |
| E9-H-rrf10 | Híbrido RRF(10) | baseline | hybrid | 64 | Ejecutado | `E9-H-rrf10/` |
| E9-H-rrf30 | Híbrido RRF(30) | baseline | hybrid | 64 | Ejecutado | `E9-H-rrf30/` |
| E9-H-rrf100 | Híbrido RRF(100) | baseline | hybrid | 64 | Ejecutado | `E9-H-rrf100/` |
| E9-H-c1000o0 | Híbrido sobre 1000/0 | c1000o0 | hybrid | 64 | Ejecutado | `E9-H-c1000o0/` |
| E9-H-clean | Híbrido sobre limpio | clean | hybrid | 64 | Ejecutado | `E9-H-clean/` |
| E9-H-filter | Híbrido + filtro | baseline | hybrid + filter | 64 | Ejecutado | `E9-H-filter/` |
| E9-H-diversity | Híbrido + diversidad | baseline | hybrid + diversity | 64 | Ejecutado | `E9-H-diversity/` |

E6 no se ejecutó porque no hay un modelo cross-encoder local ni autorización para descargarlo. La interfaz está implementada y probada con dobles.

## 2. Índices

| Índice | Colección | Chunks | Construcción (s) | Almacenamiento (B) |
|---|---|---:|---:|---:|
| baseline | `eval_baseline_demo_v1` | 360 | 5.54 | 1,718,845 |
| clean | `p3_clean_1000_200_v2` | 326 | 5.35 | 1,552,641 |
| section | `p3_section_1000_200` | 407 | 6.97 | 1,912,243 |
| c500o100 | `p3_c500_o100` | 783 | 9.60 | 3,356,988 |
| c750o150 | `p3_c750_o150` | 512 | 7.14 | 2,306,556 |
| c1000o0 | `p3_c1000_o0` | 332 | 5.09 | 1,579,002 |
| c1000o100 | `p3_c1000_o100` | 343 | 5.82 | 1,632,263 |
| c1500o300 | `p3_c1500_o300` | 246 | 5.37 | 1,285,477 |
| c2000o400 | `p3_c2000_o400` | 181 | 4.89 | 1,035,524 |

Los tiempos se midieron en colecciones temporales creadas solo para la medición y eliminadas después; los índices experimentales permanecen. Almacenamiento = suma de bytes de documento + vector + metadatos.

## 3. Artefactos

Cada experimento contiene:

```text
reports/experiments/phase3/<ID>/
├── config.json        # configuración, índice y parámetros
├── per_query.jsonl    # resultados por consulta (recuperados, relevantes, métricas, latencias)
├── metrics.json       # agregados globales/por categoría/dificultad + extras
└── skipped.jsonl      # solo si hubo casos no evaluables
```

Globales:

```text
reports/experiments/phase3/
├── indexes.json          # configuración y almacenamiento de índices
├── index_build_times.json
├── registry.json         # metadatos de ejecución + tabla resumen
└── comparisons.json      # bootstrap pareado frente a E0
```

## 4. Reproducción

```sh
# Infraestructura: ver docs/evaluation/EXPERIMENTAL_PROTOCOL.md §5.0
P3_POSTGRES_URL='postgresql+psycopg://postgres@127.0.0.1:55433/rag_test_real' \
  uv run python evaluation/runners/optimization_eval.py

# Un subconjunto:
... --only E0 E5 E9-H-rrf10
```

El runner reutiliza índices existentes y los construye si faltan. Es idempotente.
