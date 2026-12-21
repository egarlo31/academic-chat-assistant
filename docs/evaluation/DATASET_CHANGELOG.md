# Dataset Changelog

- **Versión activa:** v1.0.0 (sin cambios)
- **Fase:** 3.1
- **Fecha:** 2026-12-21

---

## Registro

| Versión | Fecha | Cambio | Motivo | Evidencia |
|---|---|---|---|---|
| 1.0.0 | 2026-12-21 | Creación: 101 casos (81 dev / 20 held-out), 84 spans verificados | Fase 2 | `DATASET_SPECIFICATION.md` |
| 1.1.0-draft | 2026-12-21 | **Sin cambios de anotación aplicados.** Se define la política multi-span y el validador lo soporta | Fase 3.1 | Este documento |

No se generó un archivo `v1.1` porque no se añadió ninguna anotación.

## Por qué no se modificó el ground truth

Cualquier cambio de anotación hecho después de observar los rankings de la Fase 3 correría el riesgo de ajustar la evidencia a la configuración ganadora (contaminación). Las instrucciones exigen revisión independiente de los rankings y no favorecer configuraciones.

Por tanto:

- v1.0.0 sigue siendo el dataset experimental.
- La política y el soporte técnico para v1.1 están definidos.
- La revisión documental/humana independiente queda como trabajo pendiente.
- Si se crea v1.1, se reejecutarán los baselines y se reportarán resultados por versión separados.

## Política v1.1 (diseñada)

El esquema admite varios `evidence_spans` por caso (`EvaluationCase.evidence_spans: list[EvidenceSpan]`), y el validador verifica cada span contra el corpus. Una revisión v1.1 debe clasificar cada span adicional como:

| Clase | Definición | Efecto en métricas |
|---|---|---|
| Alternativa suficiente | Un fragmento distinto responde completamente igual | Se añade al conjunto relevante |
| Complementaria necesaria | Sin este fragmento la respuesta queda incompleta | Se añade y se exige cobertura |
| Parcialmente relevante | Aporta contexto pero no responde | Se registra como relevancia graduada; no cuenta como suficiente |
| Irrelevante | No respalda la respuesta | No se añade |

Reglas:

1. Cada span debe ser una cita exacta verificable.
2. No se modifica un span solo porque un experimento recuperó otro chunk.
3. La revisión no debe consultar los resultados de retrieval.
4. `annotation_status` se actualiza por caso: `documented_review` o `pending_validation`; `human_reviewed` solo con firma de una persona.
5. Se conserva el dataset original (v1.0.0) y el nuevo (v1.1), sin sobrescribir.
6. Todo cambio se registra en este changelog con motivo y evidencia.

## Soporte técnico verificado

- El esquema ya acepta múltiples spans.
- El validador verifica cada span y suma `evidence_verified`.
- Prueba: `backend/tests/test_evaluation_dataset.py::test_multiples_spans_son_validos_y_verificables` (2 spans verificados).

## Limitaciones

- No hay revisión humana en esta fase.
- No se creó v1.1.
- Las clases de evidencia son una política, no anotaciones ejecutadas.
