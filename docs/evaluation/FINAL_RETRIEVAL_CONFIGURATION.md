# Final Retrieval Configuration

- **Configuración:** `C-final-hybrid-rrf10-baseline-chunking`
- **Estado:** congelada tras la revisión de Fase 3.1
- **Fecha:** 2026-12-21
- **Held-out:** preservado, no evaluado
- **Evidencia:** `FINAL_RETRIEVAL_COMPARISON.md`, `CANDIDATE_RECALL_ANALYSIS.md`, `CONTEXT_EXPANSION_RESULTS.md`

---

## 1. Configuración congelada

```json
{
  "configuration_id": "C-final-hybrid-rrf10-baseline-chunking",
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
    "diversity": false,
    "neighbor_expansion": false,
    "parent_child": false
  },
  "final_top_k_operational": 3,
  "evaluation_k": [1, 3, 5, 10, 20, 50]
}
```

## 2. Métricas de la configuración final (dev, n=64)

| Métrica | Valor | Objetivo | Estado |
|---|---:|---:|---|
| Hit@3 | 0.484 | — | — |
| Recall@5 | 0.578 | ≥ 0.70 | No alcanzado |
| Hit@5 | 0.578 | ≥ 0.75 | No alcanzado |
| MRR | 0.394 | ≥ 0.55 | No alcanzado |
| nDCG@5 | 0.436 | — | — |
| Document Recall@5 | 0.938 | ≥ 0.93 | Alcanzado |
| p95 latencia | 39.4 ms | ≤ 150 ms | Alcanzado |
| p99 latencia | 56.4 ms | ≤ 300 ms | Alcanzado |
| Recall@50 (pool) | 0.781 | — | Techo del pool |

## 3. Justificación y sensibilidad

La selección es **marginal**: Hit@3 y R@5 favorecen ligeramente a Hybrid sobre 1000/0, mientras MRR y nDCG favorecen a RRF(10). La política explícita (ver `FINAL_RETRIEVAL_COMPARISON.md` §2) exige diferencias significativas para declarar superioridad; al no haberlas, penaliza la complejidad de un segundo índice y conserva RRF(10).

Si se priorizara Hit@3 puro, la alternativa sería `E9-H-c1000o0`. Si se priorizara MRR, `RRF(60)`. Ambas quedan documentadas, no borradas.

## 4. Qué NO incluye

- Cross-encoder reranking: no ejecutado (modelo no descargado; ver `RERANKER_SELECTION.md`).
- Expansión de vecinos: sin mejora de ranking; cobertura +0.109 solo en el índice estructural a cambio de +190 tokens.
- Parent-child: cobertura peor (0.258 vs 0.297).
- Filtros de metadatos: efecto nulo en híbrido.
- Diversificación: empeora recall.
- Limpieza de boilerplate: sin mejora.

## 5. Por qué se conserva RRF(10)

1. Cumple todas las restricciones duras.
2. Tiene el mejor Hit@3 del híbrido sobre el índice baseline (un caso sobre RRF(60)).
3. Mejor nDCG@5 y buen MRR.
4. Reutiliza el índice baseline: menos configuraciones que mantener.
5. Su ventaja no es significativa: no se presenta como superioridad confirmada.

## 6. Declaraciones

- No se declara superior en generación: A/B/C con Groq no se ha ejecutado.
- No se ha evaluado held-out.
- No se ha validado con usuarios ni con expertos humanos.
- Los objetivos de calidad de chunk no se alcanzaron.

## 7. Control de cambios

Cualquier cambio crea `C-final-v2` con su propio artefacto, medición y justificación. No se modifica retroactivamente.
