# Retrieval Comparison

- **Run:** `reports/experiments/phase3/registry.json`
- **Dataset:** dev v1.0.0, n=64 answerable
- **Corpus:** `demo-2026-12-20.3`
- **Embeddings:** `nomic-embed-text` 768d
- **Métricas chunk-level salvo indicación; `Doc` = document-level deduplicado.**
- **Valores de k:** 1, 3, 5, 10. El **Top-K operativo** del sistema es 3 (`RAG_TOP_K`); @5/@10 son valores de medición para evaluar retrieval, no el valor que usa la API.

## 1. Tabla comparativa

| Experimento | n | R@5 | H@5 | MRR | nDCG@5 | DocR@5 | DocMRR | p95 (ms) | p99 (ms) | Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E0 baseline | 64 | 0.508 | 0.516 | 0.373 | 0.391 | 0.953 | 0.854 | 38.8 | 55.8 | 2146 |
| E1 clean | 64 | 0.500 | 0.516 | 0.378 | 0.387 | 0.953 | 0.868 | 34.8 | 38.7 | 2116 |
| E2 section | 64 | 0.398 | 0.453 | 0.345 | 0.318 | 0.938 | 0.826 | 38.1 | 40.9 | 1710 |
| E3-500-100 | 64 | 0.430 | 0.438 | 0.314 | 0.325 | 0.938 | 0.831 | 42.4 | 73.5 | 963 |
| E3-750-150 | 64 | 0.414 | 0.438 | 0.343 | 0.339 | 0.922 | 0.805 | 39.8 | 49.4 | 1476 |
| E3-1000-0 | 64 | 0.531 | 0.531 | 0.325 | 0.370 | 0.938 | 0.836 | 36.3 | 52.3 | 2147 |
| E3-1000-100 | 64 | 0.516 | 0.516 | 0.321 | 0.357 | 0.953 | 0.850 | 33.4 | 40.3 | 2144 |
| E3-1000-200 | 64 | 0.508 | 0.516 | 0.373 | 0.391 | 0.953 | 0.854 | 38.8 | 55.8 | 2146 |
| E3-1500-300 | 64 | 0.414 | 0.422 | 0.292 | 0.305 | 0.922 | 0.758 | 32.4 | 46.8 | 3098 |
| E3-2000-400 | 64 | 0.422 | 0.438 | 0.280 | 0.294 | 0.922 | 0.774 | 37.8 | 47.3 | 4373 |
| E4 BM25 | 64 | 0.188 | 0.188 | 0.151 | 0.132 | 0.875 | 0.637 | 1.1 | 1.3 | 2244 |
| E5 hybrid RRF60 | 64 | 0.547 | 0.547 | 0.403 | 0.429 | 0.953 | 0.865 | 39.5 | 56.4 | 2178 |
| E7 filter | 64 | 0.523 | 0.531 | 0.374 | 0.397 | 0.953 | 0.857 | 38.8 | 55.8 | 2146 |
| E8 diversity | 64 | 0.391 | 0.406 | 0.336 | 0.345 | 0.922 | 0.844 | 40.1 | 57.0 | 650 |
| E9-H-rrf10 | 64 | **0.578** | **0.578** | 0.394 | **0.436** | 0.938 | 0.865 | 39.4 | 56.4 | 2197 |
| E9-H-rrf30 | 64 | 0.547 | 0.547 | 0.403 | 0.429 | 0.938 | 0.865 | 39.4 | 56.4 | 2184 |
| E9-H-rrf100 | 64 | 0.547 | 0.547 | 0.403 | 0.429 | 0.953 | 0.865 | 39.5 | 56.4 | 2177 |
| E9-H-c1000o0 | 64 | **0.586** | **0.594** | 0.379 | 0.421 | 0.953 | 0.846 | 36.9 | 52.8 | 2165 |
| E9-H-clean | 64 | 0.500 | 0.500 | 0.402 | 0.404 | 0.953 | 0.855 | 35.4 | 39.1 | 2128 |
| E9-H-filter | 64 | 0.547 | 0.547 | 0.403 | 0.429 | 0.953 | 0.865 | 39.4 | 56.4 | 2175 |
| E9-H-diversity | 64 | 0.484 | 0.484 | 0.378 | 0.405 | 0.953 | 0.865 | 40.8 | 57.7 | 657 |

## 2. Diferencias pareadas frente a E0 (bootstrap, 2000 remuestras, seed 42)

`✓` = el IC95 no incluye 0. **Sin corrección por comparaciones múltiples**: es evidencia exploratoria, no confirmatoria.

| Experimento | n | ΔR@5 [IC95] | ΔMRR [IC95] | ΔnDCG@5 [IC95] | ΔDocR@5 [IC95] |
|---|---:|---|---|---|---|
| E1 | 64 | -0.008 [-0.094,+0.070] | +0.005 [-0.062,+0.078] | -0.003 [-0.061,+0.057] | +0.000 [+0.000,+0.000] |
| E2 | 64 | -0.109 [-0.211,-0.016] ✓ | -0.028 [-0.100,+0.047] | -0.073 [-0.143,-0.007] ✓ | -0.016 [-0.047,+0.000] |
| E3-500-100 | 64 | -0.078 [-0.211,+0.055] | -0.059 [-0.155,+0.039] | -0.066 [-0.160,+0.032] | -0.016 [-0.047,+0.000] |
| E3-750-150 | 64 | -0.094 [-0.195,+0.000] | -0.031 [-0.098,+0.044] | -0.052 [-0.116,+0.019] | -0.031 [-0.094,+0.031] |
| E3-1000-0 | 64 | +0.023 [-0.047,+0.094] | -0.048 [-0.103,-0.001] ✓ | -0.021 [-0.068,+0.023] | -0.016 [-0.047,+0.000] |
| E3-1000-100 | 64 | +0.008 [-0.055,+0.070] | -0.052 [-0.111,-0.004] ✓ | -0.033 [-0.085,+0.009] | +0.000 [+0.000,+0.000] |
| E3-1000-200 | 64 | +0.000 [+0.000,+0.000] | +0.000 [+0.000,+0.000] | +0.000 [+0.000,+0.000] | +0.000 [+0.000,+0.000] |
| E3-1500-300 | 64 | -0.094 [-0.203,+0.016] | -0.081 [-0.156,-0.009] ✓ | -0.086 [-0.170,-0.002] ✓ | -0.031 [-0.078,+0.000] |
| E3-2000-400 | 64 | -0.086 [-0.203,+0.039] | -0.093 [-0.177,-0.010] ✓ | -0.097 [-0.185,-0.010] ✓ | -0.031 [-0.078,+0.000] |
| E4 | 64 | -0.320 [-0.446,-0.195] ✓ | -0.222 [-0.328,-0.120] ✓ | -0.259 [-0.368,-0.155] ✓ | -0.078 [-0.156,-0.016] ✓ |
| E5 | 64 | +0.039 [-0.031,+0.117] | +0.030 [-0.048,+0.106] | +0.038 [-0.036,+0.110] | +0.000 [+0.000,+0.000] |
| E7 | 64 | +0.016 [+0.000,+0.047] ✓ | +0.001 [+0.000,+0.003] | +0.006 [+0.000,+0.018] | +0.000 [+0.000,+0.000] |
| E8 | 64 | -0.117 [-0.203,-0.039] ✓ | -0.037 [-0.063,-0.015] ✓ | -0.046 [-0.087,-0.011] ✓ | -0.031 [-0.078,+0.000] |
| E9-H-rrf10 | 64 | +0.070 [+0.016,+0.141] ✓ | +0.020 [-0.039,+0.081] | +0.045 [-0.010,+0.104] | -0.016 [-0.047,+0.000] |
| E9-H-c1000o0 | 64 | +0.078 [-0.023,+0.172] | +0.006 [-0.066,+0.078] | +0.030 [-0.048,+0.101] | +0.000 [+0.000,+0.000] |

## 3. Interpretación

1. **El documento se recupera bien:** DocR@5 se mantiene en 0.92-0.95 en todas las configuraciones, muy por encima del objetivo 0.93 salvo las que bajan a 0.922.
2. **El chunk exacto es el problema:** el mejor R@5 es 0.586, lejos del objetivo 0.70.
3. **Hybrid es la única dirección positiva:** RRF(10) es la única mejora de R@5 con IC que excluye cero, pero es un único resultado entre muchas comparaciones y no mejora MRR/nDCG de forma significativa.
4. **Más overlap ayuda al ranking, no al recall:** 1000/200 tiene el mejor MRR; 1000/0 el mejor recall entre configuraciones dense.
5. **BM25 solo no es suficiente** en este corpus conceptual en español, aunque es 35× más rápido.
6. **Diversificar agresivamente daña la evidencia:** se reduce el contexto a 650 tokens y cae el recall.
7. **La limpieza de boilerplate y el chunking estructural no aportan** con esta implementación.

## 4. Limitaciones

- n=64; anchos de IC de ±0.07 a ±0.13 en R@5.
- Sin corrección por comparaciones múltiples.
- Anotación de un span por caso; puede penalizar fuentes alternativas.
- Revisión asistida por IA, sin validación humana.
- Corpus de demostración de 10 documentos.
- Latencia medida en una ejecución local sujeta a carga de la máquina; p95/p99 pueden variar ±10 ms.
