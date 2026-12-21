# Comparación de proveedores de embeddings — solo dev

- **Fecha:** 2026-12-21
- **Pregunta:** ¿cuánto cambia la recuperación al sustituir el proveedor
  histórico Ollama (`nomic-embed-text` en el host) por el nuevo proveedor
  por defecto Hugging Face ONNX (`nomic-ai/nomic-embed-text-v1.5`,
  revisión fijada `e9b6763…`) dentro de Docker?
- **Método:** mismo corpus demo, mismo chunking (1000/200), mismo dataset
  **dev** (64 casos respondibles), misma fusión **RRF(10)** congelada y
  mismo pool (50). Cada proveedor usa su propia colección: `tutor_c`
  (Ollama, histórica, intacta) frente a `tutor_c_hf_v15` (HF).
- **Held-out:** no utilizado para esta comparación ni para seleccionar
  configuración. La configuración RRF(10) se conserva sin cambios.
- **Runner:** `evaluation/runners/compare_embeddings_dev.py`;
  artefacto: `reports/experiments/embeddings_provider_dev/results.json`.

| Configuración | Colección | Modo | Hit@3 | Recall@5 | MRR | p95 dense (ms, host) |
|---|---|---|---:|---:|---:|---:|
| Ollama `nomic-embed-text` | `tutor_c` | dense | 0.391 | 0.508 | 0.380 | 43.9 |
| Ollama `nomic-embed-text` | `tutor_c` | RRF(10) | 0.484 | 0.578 | 0.403 | 43.9 |
| HF `nomic-embed-text-v1.5` ONNX | `tutor_c_hf_v15` | dense | 0.406 | 0.492 | 0.371 | 28.3 |
| HF `nomic-embed-text-v1.5` ONNX | `tutor_c_hf_v15` | RRF(10) | 0.453 | 0.523 | 0.416 | 28.3 |

## Interpretación y limitaciones

- Con RRF(10), el proveedor HF queda por debajo del histórico en Hit@3
  (−0.031) y Recall@5 (−0.055) en dev, con MRR ligeramente superior
  (+0.013); en dense puro el patrón es similar salvo Hit@3. Con n=64, una
  diferencia de 2 casos mueve Hit@3 en 0.031: las diferencias son pequeñas
  y no deben leerse como superioridad establecida de ninguno de los dos.
- La motivación del cambio es el despliegue (un solo comando Docker, sin
  Ollama en el host, modelo fijado y cacheado en volumen), no una mejora
  de calidad demostrada. Si la calidad de retrieval es prioritaria, el
  proveedor Ollama sigue disponible (`EMBEDDING_PROVIDER=ollama`) y la
  colección histórica permanece intacta.
- Latencias medidas en el host de desarrollo (Apple silicon), no en el
  contenedor con límites de CPU; no son comparables con presupuestos de
  producción sin repetirse en el entorno objetivo.
- Los resultados históricos de evaluación (incluido held-out) se obtuvieron
  con el proveedor Ollama y **no** son atribuibles al proveedor HF; quedan
  identificados como históricos en `docs/evaluation/`.
- La generación real con Groq sigue pendiente de presupuesto/clave real
  (REM-072); esta comparación es solo de recuperación.
