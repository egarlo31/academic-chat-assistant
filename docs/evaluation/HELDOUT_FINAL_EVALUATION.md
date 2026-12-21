# Held-out Final Evaluation

- **Fecha:** 2026-12-21
- **Configuración evaluada:** `C-final-hybrid-rrf10-baseline-chunking` (congelada en la Fase 3.1;
  la Fase 3.2 no la modificó: E11 fue rechazado con evidencia).
- **Uso:** única evaluación del held-out, tras congelar la selección. No se usó para elegir
  configuración, reranker, pool ni umbrales.
- **Artefactos:** `reports/experiments/final_heldout/` (runner `candidate_recall.py` con
  `--dataset heldout.jsonl`).
- **Índice:** `eval_baseline_demo_v1`, 360 chunks, `nomic-embed-text` real (Ollama), PostgreSQL 18 + pgvector.

## Resultados (n = 20 answerable)

| Configuración | Hit@3 | Recall@5 | Hit@5 | MRR (pool) | p95 ms | Evidencia en pool |
|---|---:|---:|---:|---:|---:|---:|
| E0 dense (referencia) | 0.65 | 0.625 | 0.65 | 0.535 | 43.3 | 17/20 |
| **RRF(10) final** | **0.60** | **0.65** | **0.65** | **0.535** | **44.1** | **18/20** |
| RRF(60) | 0.60 | 0.65 | 0.65 | 0.505 | 44.1 | 18/20 |

Con n = 20, un caso vale 0.05: la diferencia Hit@3 entre RRF(10) y E0 es de **un caso**
y no es interpretable como superioridad en ninguna dirección. Los IC de Wilson al 95 %
para Hit@3 de RRF(10) son aproximadamente [0.39, 0.78]: el held-out confirma el orden de
magnitud del dev (0.484) dentro de su incertidumbre, sin confirmar la ventaja del híbrido
(REM-076) ni alcanzar los objetivos de calidad (R@5 ≥ 0.70, Hit@5 ≥ 0.75, MRR ≥ 0.55;
held-out: 0.65 / 0.65 / 0.535).

## Declaraciones

- No se re-etiquetará ni se repetirá esta evaluación para buscar un resultado mejor.
- Ningún ajuste posterior puede justificarse con el held-out; cualquier cambio futuro
  exige dataset dev nuevo o una v2 del instrumento con revisión independiente.
- La generación (experimentos A/B/C con Groq) sigue sin ejecutarse: ver REM-072.
