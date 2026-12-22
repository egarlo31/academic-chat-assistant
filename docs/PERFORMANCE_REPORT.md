# Informe de rendimiento — 2026-12-21 (equipo de desarrollo, Apple silicon)

## Medidas principales

| Métrica | Antes (línea base) | Ahora | Notas |
|---|---:|---:|---|
| Ingesta completa (360 chunks, contenedor) | 341 s | 341 s (sin cambios, 1ª vez) | Descarga de modelo aparte en frío |
| Ingesta incremental (sin cambios, contenedor) | 341 s (recalculaba todo) | **0,225 s** de pipeline (4,3 s incl. arranque+fetch+probe) | REM-078: 0 upserts, 0 embeddings salvo probe |
| Embeddings en ingesta (2ª pasada) | 360 chunks | **0 chunks** | Verificado por test unitario e logs |
| Retrieval dense p95 (host, comparativa dev) | 43,9 ms (Ollama) | 28,3 ms (HF ONNX) | Misma consulta, host; no extrapolation a contenedor |
| Generación local (Qwen2.5-Coder-3B Q4_K_M, CPU, 4 hilos) | — | ~31 tok/s; ~8,3 s/caso en benchmark (20 casos, 167 s) | Respuesta típica 200–300 tokens |
| Concurrencia chat (fake LLM, vía Nginx, retrieval real) | — | 1/5/10/20 usuarios: 100 % OK; p50 ≈ 0,8–1,8 s | Dominado por embedding de la consulta en contenedor; la generación fake es ~0 ms, **no** extrapolar a LLM real |

## Arranque

- Primer arranque en frío: build + descarga de corpus/modelo (red) + ingesta completa (~6 min de cómputo); posteriores: reutiliza volúmenes `hf-cache`/`app-data`/`pgdata` y la ingesta incremental.
- El backend no se declara listo hasta que `ingest` completa con éxito (Compose `service_completed_successfully`).

## Recursos

- Límites Compose: db 1 CPU/1 GiB, ingest y backend 2 CPU/2 GiB, frontend 0,5 CPU/256 MiB, diagnostics 1 CPU/512 MiB, llm local 4 CPU/6 GiB.
- Caché de modelos: embeddings ~523 MB (volumen), LLM local ~1,5 GB (volumen `llm-cache`).

## Cobertura (medida, sin exclusiones arbitrarias)

| Alcance | Líneas | Ramas |
|---|---:|---:|
| Backend (`backend/app`, suite por defecto) | 82,0 % (1342/1636) | 69,6 % (259/372) |
| Frontend (`frontend/src`) | 91,5 % | 75,9 % |
| Críticos: chat_service 90,2 %, pipeline 92,4 %, bm25 92,6 %, factory 100 % | — | — |
| `ingestion/index.py` 26,6 % y `rag/embeddings.py` 68,4 % en unitarias | El resto se ejercita en integración PG aislada y E2E Docker (no en la suite por defecto) | — |

Objetivos (85 % líneas / 80 % ramas backend): **no alcanzados** en la
suite por defecto; política progresiva: la cobertura no puede bajar en
CI sin justificación, y los módulos críticos nuevos (citas, proveedores,
diagnóstico) nacen con pruebas. No se excluyen archivos para inflar la
cifra; cobertura ≠ ausencia de defectos.

## Limitaciones

- Latencias de retrieval y generación medidas en un único equipo de
  desarrollo; sin GPU disponible. Las cifras con fake no representan
  inferencia real (salvo la fila del LLM local).
- Sin pruebas de carga sostenida más allá de 20 usuarios concurrentes
  puntuales; sin medición de tokens de Groq (REM-072).
