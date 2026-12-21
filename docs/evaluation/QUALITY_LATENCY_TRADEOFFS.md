# Quality–Latency Trade-offs

- **Datos:** `reports/experiments/phase3/registry.json`
- **n=64**, dev v1.0.0. Latencia de retrieval (embedding de consulta + búsqueda), sin generación.
- Los objetivos son: R@5 ≥ 0.70, Hit@5 ≥ 0.75, MRR ≥ 0.55, DocR@5 ≥ 0.93, p95 ≤ 150 ms, p99 ≤ 300 ms.

---

## 1. Tabla de trade-offs

| Configuración | R@5 | MRR | nDCG@5 | p95 ms | p99 ms | Tokens | Chunks del índice | Complejidad | Valoración |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| E4 BM25 | 0.188 | 0.151 | 0.132 | 1.1 | 1.3 | 2244 | 360 | Baja | Solo como señal léxica; inviable solo |
| E0 baseline | 0.508 | 0.373 | 0.391 | 38.8 | 55.8 | 2146 | 360 | Baja | Referencia |
| E1 clean | 0.500 | 0.378 | 0.387 | 34.8 | 38.7 | 2116 | 326 | Media | Sin ganancia |
| E2 section | 0.398 | 0.345 | 0.318 | 38.1 | 40.9 | 1710 | 407 | Media | Peor calidad, menos tokens |
| E3-1000-0 | 0.531 | 0.325 | 0.370 | 36.3 | 52.3 | 2147 | 332 | Baja | Más recall, peor ranking |
| E3-2000-400 | 0.422 | 0.280 | 0.294 | 37.8 | 47.3 | 4373 | 181 | Baja | Peor y más caro en tokens |
| E8 diversity | 0.391 | 0.336 | 0.345 | 40.1 | 57.0 | **650** | 360 | Media | Solo útil si el presupuesto de contexto manda |
| E5 hybrid RRF60 | 0.547 | **0.403** | 0.429 | 39.5 | 56.4 | 2178 | 360 | Media | Mejor ranking |
| E9-H-rrf10 | **0.578** | 0.394 | **0.436** | 39.4 | 56.4 | 2197 | 360 | Media | Mejor recall/nDCG |
| E9-H-c1000o0 | **0.586** | 0.379 | 0.421 | 36.9 | 52.8 | 2165 | 332 | Media | Mejor recall puntual |
| E9-H-diversity | 0.484 | 0.378 | 0.405 | 40.8 | 57.7 | 657 | 360 | Alta | Diversidad no compensa |

## 2. Frontera de Pareto observada

En el plano (R@5, MRR, p95), los puntos no dominados son aproximadamente:

- **E4** para latencia mínima (sacrificando toda la calidad).
- **E5** para MRR máximo (0.403) con R@5 0.547 y ~39.5 ms.
- **E9-H-rrf10** para R@5/nDCG máximos (0.578/0.436) con MRR 0.394.
- **E9-H-c1000o0** para R@5 máximo (0.586) con MRR 0.379 y p95 36.9 ms.
- **E8** para mínimos tokens (650) a costa de calidad.

E0 queda dominado por las variantes híbridas en calidad con latencia prácticamente igual (+0.7 ms).

## 3. Lectura

1. **La latencia no es el problema:** todas las configuraciones están muy por debajo de 150 ms p95. La decisión debe tomarla la calidad y la complejidad, no el tiempo.
2. **El híbrido aporta la mejor relación calidad/complejidad** sin coste de latencia apreciable.
3. **La diversidad solo tiene sentido con una restricción de contexto** (por ejemplo, ventanas de 2k tokens): reduce a 650 tokens pero pierde ~0.12 de recall.
4. **Los chunks pequeños** (500) multiplican el índice (783 chunks, 3.36 MB) y empeoran la calidad: no hay trade-off favorable.
5. **Los chunks grandes** (2000) recuperan 4,373 tokens por consulta y empeoran todo: coste doble.
6. Ninguna configuración alcanza los objetivos de calidad de chunk. La latencia sí se cumple.

## 4. Recomendación

- **Candidata C:** E9-H-rrf10 por calidad global.
- Si el despliegue prioriza contexto corto: E9-H-diversity o E8, aceptando pérdida de recall y declarándolo.
- Si se prioriza ranking fino: E5 RRF(60).
- Si se prioriza recall puro: E9-H-c1000o0 (sin diferencia significativa).

## 5. Limitaciones

- Una sola ejecución por configuración; la latencia varía con la carga del equipo.
- No se mide memoria del índice BM25.
- No se incluye latencia de generación (requiere Groq).
- Las diferencias de calidad tienen IC anchos y no están corregidas por comparaciones múltiples.
