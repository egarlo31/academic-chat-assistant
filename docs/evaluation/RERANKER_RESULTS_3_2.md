# Reranker Results — E11 (Fase 3.2)

- **Protocolo:** `RERANKER_PROTOCOL_3_2.md` (pre-registrado antes de ejecutar el modelo; no modificado).
- **Modelo:** `cross-encoder/ms-marco-MiniLM-L6-v2`, ONNX int8 arm64 (`onnx/model_qint8_arm64.onnx`).
- **Integridad:** SHA-256 `3573b6b9593cb2f75987a31815d409ca3dd8808629118fd20451bb1a5d90cec7`
  (coincide con el OID LFS publicado en Hugging Face). `tokenizer.json` 711 396 bytes.
- **Runtime (entorno de experimento, no dependencia de producción):**
  `onnxruntime 1.32.0`, `tokenizers 1.0.0`, CPU (Apple Silicon). El reranker no se adoptó;
  estas dependencias no entraron en `pyproject.toml`.
- **Artefactos:** `reports/experiments/phase3_2/onnx-minilm/`.

## Comparación primaria (pre-registrada)

Pool top-50 de RRF(10) reordenado por MiniLM frente al mismo pool sin reordenar (noop), n = 64:

| Métrica | noop | MiniLM (pool 50) | Δ pareada [IC95] |
|---|---:|---:|---:|
| Hit@3 (primario) | 0.484 | 0.453 | −0.031 [−0.109, +0.047] |
| Recall@5 | 0.578 | 0.523 | −0.055 [−0.141, +0.023] |
| Hit@1 | 0.266 | 0.281 | — |
| MRR@10 | 0.394 | 0.390 | — |
| nDCG@5 | 0.436 | 0.412 | — |

**Restricciones duras:** la latencia media del reranking sobre 50 candidatos fue
**588 ms** (p95 ≈ 677 ms) solo en el reranking — frente al presupuesto total
p95 ≤ 150 ms. **Incumplida por un orden de magnitud.**

**Veredicto del experimento:** no se adopta. El primario no es significativo
(el IC incluye 0 y el estimador puntual es negativo) y la restricción de
latencia falla. Hipótesis H6: **no sostenida** para este modelo en consultas
en español sobre documentos en inglés con CPU.

## Exploratorio (etiquetado, no adoptable)

- Pool 10 + MiniLM: Hit@3 idéntico al noop (0.484), Recall@5 peor (0.531 vs 0.578),
  ΔHit@3 = 0.0 [−0.078, +0.094]; latencia media 100 ms (p95 126 ms) solo de reranking.
  Reducir el pool arregla la latencia pero no aporta señal.
- E0 dense + MiniLM (pool 50): ΔHit@3 +0.078 [−0.031, +0.188], no significativo.
- Un reranker multilingüe mayor (bge-v2-m3, 2.27 GB, ~25× parámetros) se descartó
  sin ejecutar: con esta señal nula y la latencia ya incumplida en pool 50, su
  coste computacional no está justificado por ninguna hipótesis nueva.

## Conclusión

La configuración final sigue siendo **`C-final-hybrid-rrf10-baseline-chunking`**
(sin reranking), ahora además confirmada frente a la vía de reranking con el
modelo más ligero disponible. El techo del pool (0.781) queda como diagnóstico:
el margen restante está en el retrieval/chunking, no en la reordenación.
