# Reranker Protocol — Fase 3.2 (E11, pre-registrado)

- **Estado:** preparación offline ejecutada; modelo **no descargado**.
- **Fecha:** 2026-12-21
- **Autorización vigente:** solo preparación offline (sin descargas ni servicios externos).
- **Base:** `CANDIDATE_RECALL_ANALYSIS.md`, `RERANKER_SELECTION.md`, `PHASE_03_1_REPORT.md`.
- **Este protocolo se congela antes de cualquier ejecución con el cross-encoder.**
  Cambiar el endpoint primario, el pool o las restricciones tras ver resultados
  invalidaría la comparación y exige un protocolo nuevo, con changelog.

---

## 1. Pregunta

¿Reordenar con un cross-encoder el pool top-50 de Hybrid RRF(10) mejora la
cabeza del ranking (top-3 operativo) más allá de lo que ya captura la fusión,
sin violar las restricciones de latencia y cobertura documental?

El techo teórico del pool (ordenación perfecta) es Hit@3 = 0.781
(`CANDIDATE_RECALL_ANALYSIS.md` §5). Es una cota, no un objetivo: 14/64 casos
no tienen evidencia en el pool y ningún reranker puede resolverlos.

## 2. Comparación primaria (única confirmatoria)

| Elemento | Definición congelada |
|---|---|
| Base | Hybrid RRF(10), pool top-50 de la Fase 3.1 |
| Tratamiento | `cross-encoder/ms-marco-MiniLM-L6-v2` vía ONNX int8 arm64, reordenando el pool completo (50) |
| Control | El mismo pool sin reordenar (`noop`) |
| Dataset | dev v1.0.0, 64 casos answerable |
| **Endpoint primario** | **Hit@3** (top-k operativo del sistema) |
| Estadística | Bootstrap pareado por consulta, 10 000 remuestras, semilla 42, IC95 percentil |
| Regla de adopción | IC95 de la diferencia pareada **excluye 0 por arriba** y se cumplen las restricciones duras de §3 |

Todo lo demás (otros pools 10/20, bases E0/RRF60, top-k 5/10, otros modelos)
es **exploratorio**: se reporta etiquetado como tal y no puede producir una
declaración de superioridad. Si el primario no es significativo, E11 se cierra
como «sin mejora demostrada» aunque alguna celda exploratoria brille: con
n = 64 y la multiplicidad ya acumulada (21 configuraciones de la Fase 3),
perseguir la mejor celda sería sobreajustar el conjunto dev.

## 3. Restricciones duras (si una falla, no se adopta)

1. Document Recall@5 ≥ 0.93.
2. Latencia total p95 ≤ 150 ms y p99 ≤ 300 ms, **incluyendo** el reranking.
   Se miden en frío y en caliente, por separado de la latencia de retrieval.
3. Memoria RSS del reranker registrada (sin umbral previo: se reporta y se
   compara con el presupuesto del despliegue antes de adoptar).

## 4. Métricas secundarias

Recall@3/5, Hit@1/5/10, MRR@10, nDCG@5 — con corrección de Holm sobre la
familia secundaria y diferencias pareadas con IC95. Ninguna métrica
secundaria puede rescatar un primario no significativo.

## 5. Control léxico (ya ejecutado, no es el primario)

`LexicalOverlapReranker` sobre el pool reconstruido es el suelo de calidad
barato: si el cross-encoder no supera al control léxico en la comparación
primaria, su complejidad no se justifica. Resultados de la preparación en
`PHASE_03_2_PREPARATION.md`: el control léxico mejora E0 dense de forma no
significativa (ΔHit@3 +0.062, IC95 [−0.047, +0.172]) pero **degrada**
significativamente RRF10 (−0.172, IC95 [−0.281, −0.078]) y RRF60
(−0.156, IC95 [−0.266, −0.063]). Es decir: reordenar el pool híbrido con una
señal débil destruye la ventaja de la fusión; el cross-encoder debe aportar
una señal semántica real, no solo léxica.

## 6. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| MiniLM está orientado a inglés; consultas en español, corpus en inglés | El primario lo mide tal cual; si falla, un modelo multilingüe (p. ej. `bge-reranker-v2-m3`, 2.27 GB) exige autorización y protocolo nuevos |
| Techo del pool 0.781; 14 casos sin evidencia | Reportar el techo junto a cada resultado; no atribuir al reranker fallos de retrieval |
| Sobreajuste al dev (n = 64, IC anchos) | Endpoint único pre-registrado (este documento), familia exploratoria etiquetada, Holm en secundarias |
| GT de un solo span (H9/REM-070) | No se modifica ninguna anotación tras ver rankings; una v1.1 exige revisión independiente y reejecución de baselines |
| Selección por el resultado | La decisión de adopción sigue la regla de §2 aunque el resultado sea negativo |

## 7. Trazabilidad exigida en la ejecución E11

- SHA-256 del modelo ONNX y del fichero de pesos realmente cargado.
- Versiones de `onnxruntime` y del tokenizador; ruta local (sin descargas en runtime).
- Pool de origen (artefacto 3.1 + reconstrucción de 360 chunks vía corpus congelado).
- Semilla del bootstrap, n_resamples, y latencias de retrieval y reranking por separado.
- Artefactos en `reports/experiments/phase3_2/e11/` con el mismo esquema que 3.1.
- Si se adopta: nueva configuración `C-final-v2` con su artefacto; `C-final-hybrid-rrf10-baseline-chunking` no se sobrescribe.

## 8. Held-out

Permanece intacto y sin evaluar (20 casos, REM-071). Su única evaluación
prevista es la final, una vez, con la configuración congelada — nunca para
elegir entre rerankers, pools o modelos.
