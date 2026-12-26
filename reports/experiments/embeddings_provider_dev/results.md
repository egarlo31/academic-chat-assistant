# Comparación de proveedores de embeddings (dev)

Casos dev respondibles: 64. Mismo corpus/chunking y RRF(10); held-out no usado.

| Configuración | Colección | Modo | Hit@3 | Recall@5 | MRR | p95 dense (ms) |
|---|---|---|---:|---:|---:|---:|
| ollama_nomic | tutor_c | dense | 0.3906 | 0.5078 | 0.38 | 43.9 |
| ollama_nomic | tutor_c | rrf10 | 0.4844 | 0.5781 | 0.4025 | 43.9 |

| hf_nomic_v15_onnx | tutor_c_hf_v15 | dense | 0.4062 | 0.4922 | 0.3705 | 28.3 |
| hf_nomic_v15_onnx | tutor_c_hf_v15 | rrf10 | 0.4531 | 0.5234 | 0.4156 | 28.3 |

Resultados históricos previos (Ollama) en docs/evaluation/; no atribuirlos al proveedor HF.
