# Candidate Recall Analysis

- **Fase:** 3.1 (Retrieval Refinement)
- **Fecha:** 2026-12-21
- **Dataset:** dev v1.0.0, 64 casos answerable
- **Índice:** `eval_baseline_demo_v1` (1000/200, nomic-embed-text 768d)
- **Pool auditado:** top-50
- **Artefactos:** `reports/experiments/phase3_1/candidate_recall/{E0-dense,RRF10,RRF60}/per_query.jsonl` y `summary.json`
- **Reranker:** no ejecutado (ver `RERANKER_SELECTION.md`)

---

## 1. Método

Para cada consulta se recuperan 50 candidatos dense y 50 BM25. E0 usa el ranking dense; RRF10/RRF60 fusionan ambos con `k=10`/`k=60` y recortan a 50. `relevant_chunk_ids` se derivan del span de evidencia con la configuración del índice.

## 2. Recall y Hit por profundidad

| Config | R@1 | R@3 | R@5 | R@10 | R@20 | R@50 | H@1 | H@3 | H@5 | H@10 | H@20 | H@50 | MRR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E0 dense | 0.289 | 0.383 | 0.508 | 0.617 | 0.703 | 0.766 | 0.297 | 0.391 | 0.516 | 0.625 | 0.703 | 0.766 | 0.380 |
| RRF10 | 0.258 | 0.484 | 0.578 | 0.625 | 0.711 | 0.781 | 0.266 | 0.484 | 0.578 | 0.625 | 0.719 | 0.781 | 0.403 |
| RRF60 | 0.273 | 0.469 | 0.547 | 0.656 | 0.727 | 0.781 | 0.281 | 0.469 | 0.547 | 0.656 | 0.734 | 0.781 | 0.411 |

Observaciones:

- A partir de k=10 las tres configuraciones se acercan; la diferencia está en la cabeza del ranking.
- RRF10 tiene el mejor Hit@3/Hit@5; RRF60 el mejor MRR y R@10.
- El máximo alcanzable con este pool es 0.781 (50/64 casos tienen al menos un relevante).

## 3. Distribución del rango de la primera evidencia

| Bucket | E0 | RRF10 | RRF60 |
|---|---:|---:|---:|
| 1 | 19 | 17 | 18 |
| 2-3 | 6 | 14 | 12 |
| 4-5 | 8 | 6 | 5 |
| 6-10 | 7 | 3 | 7 |
| 11-20 | 5 | 6 | 5 |
| 21-50 | 4 | 4 | 3 |
| Ausente | 15 | 14 | 14 |

RRF mueve muchos casos de «ausente» a «2-3», que es exactamente la zona que un reranker puede reordenar.

## 4. Clasificación de fallos (top-3)

| Config | Fallos top-3 | Recuperables por reranking (relevante en pool) | Sin evidencia en pool |
|---|---:|---:|---:|
| E0 | 39 | 24 | 15 |
| RRF10 | 33 | 19 | 14 |
| RRF60 | 34 | 20 | 14 |

### 4.1 Clasificación de los 14 casos sin evidencia en el pool (RRF10)

| Causa | Casos | Evidencia |
|---|---:|---|
| Frontera de chunk (hay chunk adyacente en el pool) | 5 | ARR-003, ARR-005, STU-001, OPE-004, DBG-004 |
| Fallo dentro del documento (documento presente, sin chunk relevante ni adyacente) | 6 | PTR-001, PTR-002, PTR-006, ARR-001, PRE-002, UB-003 |
| Documento esperado ausente del pool | 3 | ARR-004, MEM-002, CODE-005 |

De los 3 últimos:

- **ARR-004:** limitación de anotación probable (la sección de arrays recuperada explica índices fuera de límites; el caso cita clang-ubsan).
- **MEM-002 / CODE-005:** no verificados; requieren revisión documental.

Esta clasificación es asistida por IA y heurística; no es validación humana.

## 5. Techo teórico de un reranker ideal

Si un reranker ordenara perfectamente el pool de 50:

| Config | Hit@3 máximo | Recall@5 máximo | MRR máximo |
|---|---:|---:|---:|
| E0 | 0.766 | 0.766 | 0.766 |
| RRF10 | 0.781 | 0.781 | 0.781 |
| RRF60 | 0.781 | 0.781 | 0.781 |

**No es un resultado alcanzable automáticamente.** Es una cota: asume ordenación perfecta y no mide la calidad real del cross-encoder. Un reranker real solo captura una fracción, y su latencia y errores deben medirse.

## 6. Consecuencias

1. Reranking tiene margen teórico para subir Hit@3 de 0.484 a como máximo 0.781, pero no puede resolver los 14 casos sin evidencia en el pool.
2. Mejorar el pool (retrieval/chunking/expansión) es necesario para el resto.
3. La expansión de contexto puede cubrir parte de los 5 casos de frontera (ver `CONTEXT_EXPANSION_RESULTS.md`).
4. Los objetivos de calidad R@5 0.70 / Hit@5 0.75 solo serían alcanzables con un reranker casi ideal; no deben asumirse.
5. H9 (múltiples spans) seguiría afectando a la interpretación de estos fallos.
