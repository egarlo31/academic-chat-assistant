# Context Expansion Results (E12 / E13)

- **Fase:** 3.1
- **Dataset:** dev v1.0.0, n=64 answerable
- **Base de contexto:** top-3 recuperados por dense
- **Presupuesto:** 3000 caracteres por contexto (aplicado a todas las estrategias)
- **Artefactos:** `reports/experiments/phase3_1/context_expansion/{baseline,section}/{summary.json,per_query.jsonl}`
- **Advertencia de interpretación:** la cobertura de evidencia **no** es Recall@k. Mide qué fracción de los chunks relevantes entran en el contexto expandido; no mide si el LLM responde mejor.

---

## 1. Índice baseline (1000/200, sin secciones)

| Estrategia | Cobertura | Hit contexto | Chunks | Tokens | Docs únicos | Redundancia | Chunks añadidos | Tokens añadidos | Expansión ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline top-3 | 0.3828 | 0.3906 | 3.00 | 659.3 | 1.52 | 0.0 | 0 | 0 | 0 |
| vecinos ±1 | 0.3828 | 0.3906 | 3.11 | 671.2 | 1.52 | 0.0 | 0.11 | 11.9 | 0.066 |
| vecinos ±2 | 0.3828 | 0.3906 | 3.33 | 690.8 | 1.52 | 0.0 | 0.33 | 31.6 | 0.058 |

Retrieval medio: 20.8 ms. La expansión por vecinos **no aumenta la cobertura**: los chunks recuperados rara vez son contiguos a la evidencia.

## 2. Índice estructural (section-aware, 1000/200)

| Estrategia | Cobertura | Hit contexto | Chunks | Tokens | Docs únicos | Redundancia | Chunks añadidos | Tokens añadidos | Expansión ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline top-3 | 0.2969 | 0.3594 | 3.00 | 506.6 | 1.53 | 0.0 | 0 | 0 | 0 |
| vecinos ±1 | **0.4062** | **0.4375** | 4.50 | 696.4 | 1.53 | 0.0 | 1.50 | 189.9 | 0.081 |
| vecinos ±2 | 0.3672 | 0.4062 | 4.78 | 706.3 | 1.53 | 0.0 | 1.78 | 199.8 | 0.064 |
| parent section | 0.2578 | 0.2812 | 3.66 | 667.3 | 1.16 | 0.0 | 2.09 | 160.7 | 0.068 |

Retrieval medio: 21.9 ms.

## 3. Interpretación

1. **Vecinos ±1 en índice estructural** es la única expansión con mejora apreciable de cobertura (+0.109) a cambio de +190 tokens. Aun así, la cobertura sigue por debajo de 0.41.
2. **Vecinos ±2 empeora frente a ±1** por el presupuesto: se añaden chunks lejanos que expulsan a otros más útiles.
3. **Parent section empeora** la cobertura y concentra el contexto en menos documentos (1.16 vs 1.53). Agrupar por sección no compensa con este corpus.
4. **En el índice baseline la expansión no aporta** porque los chunks recuperados no son contiguos.
5. La latencia de expansión es despreciable (<0.1 ms) frente a los ~21 ms de retrieval.
6. La redundancia por hash de contenido es 0; no se midió redundancia semántica.

## 4. E13 Parent-child

La implementación usa como padre la sección del índice estructural. Resultado: cobertura 0.2578, menor que el baseline del mismo índice (0.2969). No hay evidencia de que esta forma de parent-child mejore el contexto. Se descarta como candidata.

## 5. Limitaciones

- Una sola forma de parent-child (sección); otras granularidades no se probaron.
- La cobertura se mide contra chunks relevantes derivados de spans; no valida respuestas.
- Sin reranking ni generación.
- Presupuesto fijo de 3000 caracteres; no se exploró una curva.
- n=64 y sin prueba estadística para cobertura.
