# Phase 03.2 Preparation — Offline readiness for E11

- **Fase:** 3.2 (preparación; E11 no ejecutado)
- **Rama:** `feature/project-completion` (sin commits ni pushes)
- **Fecha:** 2026-12-21
- **Autorización:** solo preparación offline. Sin descargas, sin servicios externos.

---

## 1. Resumen

Se dejó E11 listo para ejecutarse en cuanto se autorice la descarga del
modelo: runner desacoplado que consume los pools top-50 de la Fase 3.1 y
reconstruye los textos desde el corpus congelado, adaptador ONNX inyectable
probado con dobles, control léxico evaluado sobre el pool real y protocolo
estadístico pre-registrado (`RERANKER_PROTOCOL_3_2.md`).

## 2. Reconstrucción del pool (trazabilidad)

Los `per_query.jsonl` de la 3.1 solo guardan IDs de chunk. El nuevo runner
(`evaluation/runners/reranking_eval.py`) re-aplica el chunking baseline
(1000/200, `app.ingestion`) sobre los 10 documentos activos: **360 chunks**
reproducidos, 0 IDs del pool sin reconstruir en E0/RRF10/RRF60 (339–347 IDs
distintos por configuración). Si un ID no se reconstruye, el runner aborta en
vez de puntuar sobre evidencia parcial.

El control `noop` reproduce exactamente las cifras de la Fase 3.1:

| Configuración | Hit@3 | R@5 | MRR@10 | nDCG@5 |
|---|---:|---:|---:|---:|
| E0 dense | 0.391 | 0.508 | 0.373 | 0.391 |
| RRF10 | 0.484 | 0.578 | 0.394 | 0.436 |
| RRF60 | 0.469 | 0.547 | 0.403 | 0.429 |

(La diferencia documental MRR 0.403 vs 0.394 en 3.1 era de definición:
MRR@50 sobre el pool frente a MRR@10; este runner usa MRR@10.)

## 3. Control léxico sobre el pool reconstruido

| Pool | Hit@3 noop → lexical | ΔHit@3 [IC95] | ΔR@5 [IC95] |
|---|---|---|---|
| E0 dense | 0.391 → 0.453 | +0.062 [−0.047, +0.172] | +0.070 [−0.016, +0.156] |
| RRF10 | 0.484 → 0.313 | **−0.172 [−0.281, −0.078]** | **−0.188 [−0.297, −0.078]** |
| RRF60 | 0.469 → 0.313 | **−0.156 [−0.266, −0.063]** | **−0.156 [−0.266, −0.047]** |

Bootstrap pareado, 10 000 remuestras, semilla 42. Latencia media del control
léxico: ~1.3 ms por consulta. Interpretación: una señal débil de
reordenación destruye la cabeza del ranking híbrido; el cross-encoder solo
se justifica si aporta señal semántica superior a la fusión, que es lo que
el endpoint primario pre-registrado medirá.

## 4. Adaptador ONNX

`OnnxCrossEncoderReranker` (en `evaluation/retrieval/reranking.py`) acepta
sesión y tokenizador inyectados —probado con dobles: reordenación por score,
empates estables por posición y rechazo de scores desajustados—. Sin
inyección exige `onnxruntime` y una ruta local a `model.onnx`; nunca
descarga. Hoy `onnxruntime`, `torch` y `sentence-transformers` no están
instalados (verificado).

## 5. Pruebas

```text
uv run pytest backend/tests/test_phase32_preparation.py -q   → 8 passed
uv run pytest -q                                             → 144 passed, 8 deselected
uv run ruff check .                                           → All checks passed
```

Guardas verificadas por test: el runner rechaza cualquier dataset que no
sea `dev.jsonl`, rechaza rerankers cross-encoder en preparación y aborta ante
chunks no reconstruibles. SHA-256 registrados en los artefactos:
dev `cbe26b35…ff151a`, held-out `f3b04ba2…a573` (solo observado, no evaluado).

## 6. Artefactos

```text
reports/experiments/phase3_2/
├── noop/     metrics.json + {E0-dense,RRF10,RRF60}_per_query.jsonl
└── lexical/  metrics.json (con paired_vs_noop) + *_per_query.jsonl
```

## 7. Bloqueos restantes para E11

1. Autorización de descarga: MiniLM ONNX int8 (23.2 MB) + `onnxruntime`
   (o fp32/PyTorch, desaconsejado en la selección de la 3.1).
2. Cablear el tokenizador local del artefacto ONNX descargado (punto único
   preparado en `OnnxCrossEncoderReranker._load_local_runtime`).
3. PostgreSQL local de experimentos: no requerido por este runner offline.

## 8. Conformidad

- Sin descargas ni llamadas a servicios externos; sin commits ni pushes.
- Held-out intacto y no evaluado; ninguna anotación del ground truth modificada.
- Configuración provisional RRF(10) sin cambios; `main` en `4a83d67`.
- Ningún resultado de cross-encoder se afirma: E11 sigue sin ejecutar.
