# Ablation Study

- **Configuración candidata:** Hybrid RRF(10) sobre índice baseline 1000/200 (`E9-H-rrf10`).
- **Dataset:** dev v1.0.0, n=64.
- **Método:** eliminar o variar un componente cada vez, manteniendo corpus, embeddings, dataset y métricas.

## 1. Ablación del candidato

| Variante | Componente eliminado/cambiado | R@5 | MRR | nDCG@5 | DocR@5 | p95 (ms) | ΔR@5 vs candidato |
|---|---|---|---:|---:|---:|---:|---:|---:|
| **E9-H-rrf10 (candidato)** | — | **0.578** | 0.394 | **0.436** | 0.938 | 39.4 | — |
| E0 | Sin BM25 (solo dense) | 0.508 | 0.373 | 0.391 | **0.953** | 38.8 | −0.070 |
| E4 | Sin dense (solo BM25) | 0.188 | 0.151 | 0.132 | 0.875 | 1.1 | −0.390 |
| E9-H-rrf30 | Constante RRF 10→30 | 0.547 | **0.403** | 0.429 | 0.938 | 39.4 | −0.031 |
| E5 | Constante RRF 10→60 | 0.547 | **0.403** | 0.429 | **0.953** | 39.5 | −0.031 |
| E9-H-rrf100 | Constante RRF 10→100 | 0.547 | **0.403** | 0.429 | **0.953** | 39.5 | −0.031 |
| E9-H-filter | + filtro por compilador | 0.547 | 0.403 | 0.429 | **0.953** | 39.4 | −0.031 |
| E9-H-diversity | + diversificación | 0.484 | 0.378 | 0.405 | **0.953** | 40.8 | −0.094 |
| E9-H-clean | Índice con limpieza | 0.500 | 0.402 | 0.404 | **0.953** | 35.4 | −0.078 |
| E9-H-c1000o0 | Chunking 1000/0 | **0.586** | 0.379 | 0.421 | **0.953** | 36.9 | +0.008 |

## 2. Contribución de componentes

| Componente | Contribución observada | Conclusión |
|---|---|---|
| Dense retrieval | Es la base: sin él BM25 cae a R@5 0.188 | Dominante |
| BM25 | +0.070 R@5 y +0.020 MRR al fusionarse (RRF10) | Aporta, pero no basta solo |
| RRF | k=10 maximiza recall; k≥30 maximiza MRR | Trade-off, no mejora simultánea |
| Filtro de metadatos | Sin efecto medible en híbrido (6 consultas lo activan) | Neutro |
| Diversificación | −0.094 R@5 | Redundante/dañino aquí |
| Limpieza | −0.078 R@5 | No aporta |
| Chunking 1000/0 | +0.008 R@5, −0.015 MRR | Intercambio, no dominancia |

## 3. Interacciones

- El chunking 1000/0, que solo era peor en MRR, al combinarse con híbrido obtiene el mejor R@5 (0.586) pero pierde MRR (0.379). La fusión compensa parte de la pérdida de recall del chunking agresivo, no su ranking.
- La limpieza, neutra en dense, empeora al combinarse con híbrido (−0.078 R@5).
- La diversificación, dañina en dense, sigue siendo dañina en híbrido.

## 4. Coste computacional

| Configuración | Dense (ms) | Sparse (ms) | Fusión (ms) | p95 total (ms) |
|---|---:|---:|---:|---:|
| E0 | 26.0 | 0.0 | 0.0 | 38.8 |
| E5 | 26.0 | 0.5 | 0.04 | 39.5 |
| E9-H-rrf10 | 26.0 | 0.5 | 0.04 | 39.4 |
| E4 | 0.0 | 0.5 | 0.0 | 1.1 |

El coste del híbrido es ≈ +0.5 ms de BM25 y una fusión despreciable; el dense domina. Memoria del índice BM25 no medida: escala con el número de chunks.

## 5. Decisión

El candidato **Hybrid RRF(10)** se conserva por ser la única variante con mejora de R@5 cuyo IC95 excluye cero, con complejidad moderada y latencia casi idéntica. No se declara superior: MRR y nDCG no mejoran significativamente y el resultado no está corregido por comparaciones múltiples.
