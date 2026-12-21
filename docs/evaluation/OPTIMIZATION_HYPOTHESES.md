# Optimization Hypotheses

- **Fase:** 3
- **Corpus:** `demo-2026-12-20.3` (congelado)
- **Dataset:** `evaluation/datasets/dev.jsonl` v1.0.0 (64 casos answerable)
- **Embeddings:** `nomic-embed-text` 768d
- **Baseline:** E0 (`eval_baseline_demo_v1`, 1000/200, dense, top-k operativo 3, medición @1/3/5/10)

Cada hipótesis se marca como **sistema** (puede mejorar el retrieval) o **instrumento** (solo mejora la medición). Un resultado exploratorio no se presenta como confirmatorio.

| ID | Hipótesis | Tipo | Experimento | Resultado real | Veredicto |
|---|---|---|---|---|---|
| H1 | La eliminación de boilerplate mejora el ranking | Sistema | E1 | R@5 0.500 vs 0.508; MRR 0.378 vs 0.373; nDCG@5 0.387 vs 0.391; IC cruza 0 | **No sostenida** |
| H2 | El chunking estructural mejora la evidencia específica | Sistema | E2 | R@5 0.398 (−0.109, IC [−0.211,−0.016]); nDCG@5 −0.073 (IC excluye 0) | **No sostenida (empeora)** |
| H3 | Cambiar tamaño/overlap conserva mejor unidades semánticas | Sistema | E3 | 1000/0 y 1000/100 suben R@5 pero bajan MRR de forma significativa; 1500/300 y 2000/400 bajan MRR/nDCG | **No sostenida** |
| H4 | BM25 mejora identificadores y términos exactos | Sistema | E4 | R@5 0.188 (−0.320, IC excluye 0); latencia 1.1 ms | **No sostenida globalmente** |
| H5 | Hybrid Search combina lo mejor de ambos | Sistema | E5, E9 | E5: R@5 +0.039, MRR +0.030, nDCG@5 +0.038 (IC cruza 0). RRF(10): R@5 +0.070 (IC [+0.016,+0.141]) | **Positiva exploratoria** |
| H6 | Cross-encoder reranking mejora la posición | Sistema | E6 | No ejecutado: no hay modelo local autorizado | **No evaluada** |
| H7 | Metadata filtering reduce errores de versión | Sistema | E7 | Solo 6 consultas mencionan compilador; ΔR@5 +0.016 (IC [+0.000,+0.047]); casos insuficientes | **Inconclusa** |
| H8 | Diversificar contexto reduce redundancia y mejora cobertura | Sistema | E8 | R@5 0.391 (−0.117, IC excluye 0); MRR −0.037; tokens 650 vs 2146 | **No sostenida (empeora recall)** |
| H9 | Múltiples spans representan mejor la relevancia | **Instrumento** | — | No se creó dataset v1.1; la política está documentada | **No evaluada** |

## Evidencia por hipótesis

### H1 · Boilerplate removal
- Se eliminaron navegación, cabeceras, pies, licencias e índices HTML; el original y su hash se conservan.
- Chunks: 326 (E1) vs 360 (E0); almacenamiento 1,552,641 B vs 1,718,845 B.
- No hay mejora significativa. Posible razón: el ruido restante está dentro del contenido (índices inline) y los chunks técnicos ya eran recuperables.

### H2 · Chunking estructural
- Modo `--section-aware` (HTML por encabezados). 407 chunks.
- Empeora R@5 y nDCG@5 de forma significativa. Posible causa: secciones cortas y fragmentadas que separan definiciones de sus restricciones.
- La derivación de evidencia se mejoró (mayor fragmento común ≥40 caracteres) para que la comparación fuera n=64 y no un subconjunto.

### H3 · Parámetros de chunking
- 7 configuraciones medidas (ver `RETRIEVAL_COMPARISON.md`).
- Chunks de 500 producen 783 fragmentos y peor calidad; 2000/400 produce 181 y peor ranking.
- 1000/0 y 1000/100 mejoran recall pero empeoran MRR: el ranking fino se degrada.
- Ninguna supera al baseline en el conjunto de métricas.

### H4 · BM25
- BM25 solo es mucho más rápido (1.1 ms) pero mucho peor en calidad global.
- No se observa la ventaja esperada en identificadores; el corpus y las consultas son mayormente conceptuales en español.

### H5 · Hybrid RRF
- Única estrategia con mejora consistente en las cuatro métricas de chunk (aunque los IC cruzan cero salvo RRF(10) en R@5).
- Mejora especialmente `compilation_linking` (0.20→0.60), `debugging` (0→0.33) y `standard_library` (0.80→1.00).
- No mejora `pointers` ni `arrays` (siguen en 0).
- Es una mejora **exploratoria**, no confirmatoria: 20+ comparaciones sin corrección múltiple.

### H6 · Reranking
- Interfaz implementada (`evaluation/retrieval/reranking.py`) con `NoOpReranker`, control léxico y `CrossEncoderReranker`.
- No se descargó ningún modelo: se desconoce el tamaño/licencia exactos hasta verificarlos. Sin `sentence-transformers` instalado.
- Candidatos a evaluar: `cross-encoder/ms-marco-MiniLM-L-6-v2`, `BAAI/bge-reranker-base` u otro multilingüe, previa autorización.

### H7 · Metadata filtering
- Los chunks solo tienen `language_standard` nulo y no tienen `compiler`; el filtro se aplicó a nivel de documento usando el manifiesto.
- 6 de 64 consultas mencionan GCC/Clang. El efecto es pequeño y sobre muy pocos casos.

### H8 · Context diversity
- Deduplicación por hash + casi duplicados + máximo 2 por documento + presupuesto de 3000 caracteres.
- Reduce tokens de 2146 a 650, pero también recall (−0.117) y MRR. La cobertura de evidencia empeora.
- Conclusión: la diversificación agresiva no es adecuada cuando una pregunta requiere varios fragmentos del mismo documento.

### H9 · Múltiples spans
- El esquema admite varios `evidence_spans` y el validador los soporta.
- No se modificó el dataset v1.0.0 después de ver resultados: eso sería ajustar el ground truth para favorecer una configuración.
- Un dataset v1.1 con spans adicionales debe anotarse y validarse por separado, y sus resultados se reportan aparte.

## Resumen

- Hipótesis sostenidas: **ninguna de forma confirmatoria**.
- Positiva exploratoria: **H5**.
- Inconclusa: H7.
- No evaluadas: H6, H9.
- Rechazadas: H1, H2, H3, H4, H8.
