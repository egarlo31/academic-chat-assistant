# Experimental Protocol

- **Versión:** 1.0.0 (2026-12-21)
- **Configuraciones:** `evaluation/configurations/experiment_{a,b,c}.json`
- **Runner de retrieval:** `evaluation/runners/retrieval_eval.py`
- **Runner de generación:** `evaluation/runners/generation_eval.py`

---

## 1. Diseño A/B/C

| ID | Condición | Retrieval | Estado |
|---|---|---|---|
| A | LLM sin RAG | Desactivado | Preparado, no ejecutado |
| B | RAG original sobre corpus reconstruido | nomic-embed-text · 1000/200 · top-k 3 · dense | Retrieval ejecutado; generación no ejecutada |
| C | RAG optimizado | A definir en Fase 3 | No iniciado |

**Advertencia de interpretación:** B es una reproducción de la configuración original sobre el corpus **reconstruido** (`demo-2026-12-20.3`), no una reproducción exacta del sistema histórico, cuyo corpus no está disponible.

## 2. Condiciones que se mantienen constantes

- Mismo modelo generativo: `openai/gpt-oss-120b` (Groq).
- Misma temperatura (0.2) y `max_tokens` (800).
- Mismo system prompt y formato de contexto (salvo la condición sin RAG).
- Mismas preguntas (mismo split y misma versión del dataset).
- Mismo judge, rúbrica y procedimiento de agregación.
- Mismos valores de k para retrieval.
- Mismo corpus congelado para B y C.

## 3. Diferencias registradas

| Experimento | Diferencias |
|---|---|
| A vs B | Presencia de contexto recuperado y de `sources` |
| B vs C | Configuración de chunking, embeddings, retrieval, umbrales, reranking y contexto (solo lo que F3 demuestre) |

Cada configuración se guarda como JSON con todos sus parámetros y se incluye en los artefactos de la ejecución.

## 4. Separación dev/held-out

- Todas las decisiones de configuración (chunk size, overlap, embedding, top-k, estrategia, umbral, reranking, contexto) se toman exclusivamente con **development**.
- Held-out se evalúa una sola vez con la configuración final.
- No se reportan métricas de held-out como guía de optimización.
- Un cambio después de ver held-out exige una nueva versión y una justificación documentada.

## 5. Procedimiento de ejecución

### 5.0 Infraestructura local

```sh
ollama pull nomic-embed-text        # 768 dimensiones

PG18=/opt/homebrew/opt/postgresql@18/bin   # ajustar
PGROOT=/tmp/academic-chat-pg18
$PG18/initdb -D "$PGROOT/data" -U postgres --auth=trust
$PG18/pg_ctl -D "$PGROOT/data" -o "-p 55433 -k $PGROOT -c listen_addresses=127.0.0.1" start
$PG18/createdb -h 127.0.0.1 -p 55433 -U postgres rag_test
$PG18/createdb -h 127.0.0.1 -p 55433 -U postgres rag_test_real
for db in rag_test rag_test_real; do
  $PG18/psql -h 127.0.0.1 -p 55433 -U postgres -d $db -c "CREATE EXTENSION vector;"
done
```

`rag_test` se usa para pruebas de 8 dimensiones y `rag_test_real` para 768: `PGVector` fija la dimensión de la tabla en el primer uso del proceso, así que no deben mezclarse dimensiones en un mismo proceso.

### 5.1 Construcción del índice

```sh
uv run python backend/scripts/ingesta.py \
  --manifest data/manifests/corpus.demo.json \
  --collection <colección>
```

### 5.2 Evaluación de retrieval

```sh
uv run python evaluation/runners/retrieval_eval.py \
  --dataset evaluation/datasets/dev.jsonl \
  --collection <colección> \
  --postgres-url postgresql+psycopg_async://... \
  --index-manifest data/indexes/<colección>.json \
  --output reports/experiments/<run_id>
```

### 5.3 Presupuesto de generación

```sh
uv run python evaluation/runners/generation_eval.py \
  --dataset evaluation/datasets/dev.jsonl \
  --collection <colección> \
  --postgres-url postgresql+psycopg_async://... \
  --output reports/experiments/generation_budget
```

### 5.4 Generación real (solo con autorización)

```sh
uv run python evaluation/runners/generation_eval.py ... --execute --authorized
```

Requiere autorización de gasto y `GROQ_API_KEY`. **No ejecutado.**

## 6. Artefactos por ejecución

| Artefacto | Contenido |
|---|---|
| `run_metadata.json` | run_id, timestamp, commit, rama, dirty, code_hash, dataset/corpus/index, modelo y digest, configuración, hardware, versiones, seeds |
| `config.json` | Parámetros de la ejecución (URL de base redactada) |
| `per_query.jsonl` | Resultado por caso: retrieved, relevantes, métricas, latencia, error, rank |
| `metrics.json` | Agregados globales y por categoría/dificultad con media, n e IC95 |
| `skipped.jsonl` | Casos no evaluables y motivo |
| `summary.md` | Reporte legible |

## 7. Presupuesto de generación (estimado)

Ejecución `reports/experiments/generation_budget_v1` sobre 64 casos answerable de dev:

| Bloque | Entrada | Salida | Total |
|---|---:|---:|---:|
| Generación (B) | 78,935 | 51,200 | 130,135 |
| Judge (9 métricas) | 635,625 | 34,560 | 670,185 |
| **Total** | | | **800,320 tokens** |

- Estimación con `ceil(caracteres/4)`, no con el tokenizer real; puede desviarse.
- El coste monetario no se calcula porque requiere la tarifa vigente de Groq; multiplicar los tokens por la tarifa actual.
- No incluye reintentos ni errores; añadir margen.
- A (sin RAG) reduce la entrada; C depende de la configuración final.

## 8. Reglas de decisión para Fase 3

Una configuración C solo se adopta si, en development:

1. no empeora la métrica primaria de retrieval (document-level recall@5 / MRR) de forma significativa;
2. mejora al menos una métrica relevante de chunk-level (recall@5 o nDCG@5) más allá de la variabilidad del IC;
3. su latencia y recursos son compatibles con el uso interactivo;
4. su coste de mantenimiento está justificado;
5. queda registrada con su índice y configuración.

Con n≈64, una diferencia pequeña puede ser ruido. Se prefiere una mejora estable en varias métricas antes que un único máximo.

## 9. Limitaciones estadísticas

- n=64 casos answerable en dev; IC95 anchos.
- No hay corrección por comparaciones múltiples.
- La distribución de categorías no es uniforme.
- El judge no está validado con humanos.
- No se puede generalizar a todo C ni a usuarios reales.
