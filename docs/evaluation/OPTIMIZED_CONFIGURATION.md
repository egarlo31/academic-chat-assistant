# Optimized Configuration (Candidata C)

- **Configuración:** `C-hybrid-rrf10-baseline-chunking`
- **Estado:** congelada para la futura evaluación A/B/C. No evaluada en held-out.
- **Fecha:** 2026-12-21
- **Evidencia:** `reports/experiments/phase3/E9-H-rrf10/`, `ABLATION_STUDY.md`, `RETRIEVAL_COMPARISON.md`.

---

## 1. Configuración congelada

```json
{
  "configuration_id": "C-hybrid-rrf10-baseline-chunking",
  "corpus_version": "demo-2026-12-20.3",
  "collection": "eval_baseline_demo_v1",
  "index_version": "218ee8da1fdf",
  "embedding": {
    "model": "nomic-embed-text",
    "dimension": 768,
    "digest": "0a109f422b47e3a30ba2b10eca18548e944e8a23073ee3f3e947efcf3c45e59f"
  },
  "chunking": {
    "strategy": "recursive-character",
    "size": 1000,
    "overlap": 200,
    "section_aware": false,
    "cleaning": "none"
  },
  "dense_retrieval": {
    "enabled": true,
    "distance": "cosine",
    "candidate_pool": 50,
    "min_score": null,
    "filters": null
  },
  "sparse_retrieval": {
    "enabled": true,
    "algorithm": "bm25-okapi",
    "k1": 1.5,
    "b": 0.75,
    "tokenizer": "c-identifiers-no-stemming",
    "candidate_pool": 50
  },
  "fusion": {
    "method": "reciprocal-rank-fusion",
    "k": 10,
    "weights": [1.0, 1.0]
  },
  "postprocessing": {
    "reranking": false,
    "metadata_filter": false,
    "diversity": false
  },
  "final_top_k_operational": 3,
  "evaluation_k": [1, 3, 5, 10]
}
```

## 2. Justificación

| Criterio | Evaluación |
|---|---|
| Calidad | Mejor R@5 (0.578) y mejor nDCG@5 (0.436) del conjunto; única mejora de R@5 con IC95 que excluye cero. |
| Cobertura documental | DocR@5 0.938, ligeramente por debajo de E0 (0.953) y del objetivo 0.93 (lo cumple por poco). |
| Latencia | p95 39.4 ms, p99 56.4 ms: muy por debajo de los objetivos 150/300 ms. |
| Complejidad | Densa + BM25 en memoria + fusión RRF: moderada; sin modelos ni servicios nuevos. |
| Reproducibilidad | Índice y configuración registrados; BM25 determinista. |
| Memoria | No medida; el índice BM25 escala con los chunks. |
| Mantenibilidad | Dos rankings y una fusión probada con tests; menor que un reranker o un servicio extra. |
| Presupuesto de contexto | top-k operativo 3; tokens ≈ 2,197 en top-10 de evaluación. |

**Alternativa considerada:** RRF(60) tiene mejor MRR (0.403) y DocR@5 (0.953), pero menor R@5 (0.547). Se descarta como primaria porque el objetivo de recuperación prioriza evidencia exacta (R@5/Hit@5); queda registrada por si se prioriza ranking fino.

**Alternativa con mejor R@5 puntual:** híbrido sobre chunking 1000/0 (0.586), pero su MRR 0.379 no mejora y el IC95 de R@5 cruza cero. Además exige reindexar y debilita la comparabilidad con la línea base. No se elige, aunque se documenta.

## 3. Objetivos de ingeniería

| Objetivo | Umbral | C | ¿Cumple? |
|---|---|---:|---|
| Chunk Recall@5 | ≥ 0.70 | 0.578 | **No** |
| Chunk Hit@5 | ≥ 0.75 | 0.578 | **No** |
| Chunk MRR | ≥ 0.55 | 0.394 | **No** |
| Document Recall@5 | ≥ 0.93 | 0.938 | Sí (margen mínimo) |
| Retrieval latency p95 | ≤ 150 ms | 39.4 ms | Sí |
| Retrieval latency p99 | ≤ 300 ms | 56.4 ms | Sí |

No se alcanzaron los objetivos de calidad de chunk. No se manipuló ninguna condición para lograrlo.

## 4. Qué NO declara esta configuración

- No se declara superior en **generación**: A/B/C con Groq no se ha ejecutado.
- No se declara superior de forma confirmatoria en retrieval: el resultado es exploratorio y sin corrección múltiple.
- No se ha evaluado en **held-out**; el conjunto sigue preservado.
- No incorpora reranking ni filtros, que no aportaron (o no se evaluaron).
- No cambia embeddings, chunking, prompt ni parámetros de generación del baseline.

## 5. Uso previsto

La configuración C se usará en la futura evaluación A/B/C de generación, con el mismo modelo, prompt, dataset y procedimiento de judge que A y B. Hasta entonces, su estado es **congelada, no validada en generación**.

## 6. Control de cambios

Cualquier cambio en esta configuración debe crear una versión nueva (`C2`, …) con su propio artefacto, justificación y medición. No se modifica esta definición retroactivamente.
