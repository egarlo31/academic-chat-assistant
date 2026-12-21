# Final Retrieval Comparison

- **Fase:** 3.1
- **Dataset:** dev v1.0.0, n=64 answerable
- **Held-out:** no evaluado
- **Resultados por consulta:** `reports/experiments/phase3/*/per_query.jsonl` y `reports/experiments/phase3_1/**/per_query.jsonl`

---

## 1. Configuraciones comparadas (ranking)

| Configuración | Hit@3 | R@5 | MRR | nDCG@5 | DocR@5 | p95 ms | Tokens | Complejidad |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| E0 baseline dense | 0.391 | 0.508 | 0.373 | 0.391 | 0.953 | 38.8 | 2146 | Baja |
| Hybrid RRF(10) | 0.484 | 0.578 | 0.394 | 0.436 | 0.938 | 39.4 | 2197 | Media |
| Hybrid RRF(60) | 0.469 | 0.547 | 0.403 | 0.429 | 0.953 | 39.5 | 2178 | Media |
| Hybrid + chunking 1000/0 | **0.500** | **0.586** | 0.379 | 0.421 | 0.953 | 36.9 | 2165 | Media |
| Cross-encoder reranking | n/a | n/a | n/a | n/a | n/a | n/a | n/a | **No ejecutado** (REM-074) |
| Neighbor expansion ±1 (section) | 0.437 (contexto) | — | — | — | — | 21.9 | 696 | Media |
| Parent-child (section) | 0.281 (contexto) | — | — | — | — | 21.9 | 667 | Media |

La expansión y el parent-child no devuelven un ranking nuevo comparable: sus cifras son `hit_context`/cobertura, no Recall@k. No se comparan directamente.

## 2. Política de selección

Aplicada en este orden:

1. **Restricciones duras:** DocR@5 ≥ 0.93; p95 ≤ 150 ms; p99 ≤ 300 ms. Si no se cumple, la configuración se descarta.
2. **Métrica operativa primaria:** Hit@3 (el sistema usa `RAG_TOP_K=3`).
3. **Significancia:** una diferencia solo cuenta como superioridad si su IC95 pareado excluye cero. Con n=64, una diferencia de 1 caso no es evidencia suficiente.
4. Si Hit@3 no es concluyente, se pondera calidad y coste con esta fórmula explícita:
   `score = 0.30·Hit@3 + 0.20·R@5 + 0.20·MRR + 0.10·DocR@5 + 0.10·token_score + 0.10·complexity_score`
   - `token_score = 1 − tokens/5000` (todos los valores están en ~2k).
   - `complexity_score`: 1.0 = baseline; 0.7 = híbrido sobre índice existente; 0.6 = híbrido que exige otro índice de chunking; 0.3 = reranker/parent-child con modelo o infraestructura nueva.
5. No se selecciona una configuración por una sola métrica.

## 3. Aplicación

| Configuración | Restricciones | Hit@3 | score | Resultado |
|---|---|---|---|---|
| RRF(10) | Cumple | 0.484 | **0.5595** | Seleccionada |
| Hybrid c1000o0 | Cumple | 0.500 | 0.5550 | Segunda |
| RRF(60) | Cumple | 0.469 | 0.5524 | Tercera |
| E0 | Cumple | 0.391 | 0.5459 | Descartada |

### 3.1 Por qué RRF(10) frente a E9-H-c1000o0

c1000o0 tiene Hit@3 y R@5 superiores por **una sola consulta** (0.500 vs 0.484; 0.586 vs 0.578) y mejor DocR@5. RRF(10) tiene mejor MRR (0.394 vs 0.379) y nDCG@5 (0.436 vs 0.421). Ninguna de esas diferencias se probó como significativa; con n=64, un caso no basta para declarar superioridad. La política, en empate estadístico, penaliza la complejidad de mantener un segundo índice con chunking distinto y prefiere la configuración que reutiliza el índice baseline. RRF(10) gana por ese margen.

**Sensibilidad:** si se ponderara Hit@3 más alto o no se penalizara la complejidad, c1000o0 quedaría primera. La decisión es marginal y se documenta como tal, no como una diferencia sólida.

### 3.2 Por qué RRF(10) frente a RRF(60)

RRF(60) tiene mejor MRR (0.403 vs 0.394) pero peor Hit@3/R@5 (0.469/0.547 vs 0.484/0.578). La diferencia de Hit@3 es de un caso; la fórmula da ventaja a RRF(10) por R@5 y ligera ventaja de tokens. De nuevo, es una elección de compromiso, no una superioridad demostrada.

## 4. Expansión de contexto (métricas separadas)

| Estrategia | Cobertura | Tokens | Docs únicos | Chunks añadidos |
|---|---:|---:|---:|---:|
| baseline top-3 | 0.3828 | 659 | 1.52 | 0 |
| vecinos ±1 | 0.3828 | 671 | 1.52 | 0.11 |
| vecinos ±2 | 0.3828 | 691 | 1.52 | 0.33 |
| section top-3 | 0.2969 | 507 | 1.53 | 0 |
| section vecinos ±1 | **0.4062** | 696 | 1.53 | 1.50 |
| section vecinos ±2 | 0.3672 | 706 | 1.53 | 1.78 |
| section parent | 0.2578 | 667 | 1.16 | 2.09 |

Ninguna expansión mejora el ranking; la única con mejora de cobertura (+0.109) cuesta +190 tokens y sigue por debajo de 0.41. No se selecciona.

## 5. Reranking

No ejecutado. Techo teórico del pool: Hit@3 0.781. La selección del modelo y los requisitos están en `RERANKER_SELECTION.md`. Sin autorización de descarga no hay resultado real que comparar.

## 6. Conclusión

- Configuración final: **Hybrid RRF(10) sobre índice baseline**, sin expansión, parent-child ni reranking.
- No se alcanzan los objetivos de calidad; sí los de cobertura documental y latencia.
- La única vía con margen teórico claro es el reranking (bloqueado) y mejorar el pool/chunking.
