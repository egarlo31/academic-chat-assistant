# Annotation Guidelines

- **Aplica a:** construcción y revisión de `evaluation/datasets/*.jsonl`
- **Herramienta de validación:** `uv run python evaluation/dataset/build_demo_dataset.py`

---

## 1. Principio general

No se anota lo que no puede verificarse. Un campo desconocido es `null`; una duda es `pending_validation`; nunca se inventa una página, sección, estándar, compilador ni cita.

## 2. Quién puede firmar cada estado

| Estado | Quién |
|---|---|
| `generated` | Script automático |
| `documented_review` | Persona o agente que contrastó la respuesta con la fuente citada |
| `human_reviewed` | **Solo una persona**, con nombre/fecha en `notes` |
| `pending_validation` | Cualquiera que lo deje para revisión |

Un agente LLM no puede asignar `human_reviewed` ni presentar su revisión como validación de experto.

## 3. Cómo crear un caso

1. Elegir una pregunta representativa de una categoría.
2. Encontrar el pasaje exacto del corpus que responde (o decidir que no hay evidencia).
3. Copiar la cita **exacta** del texto cargado (el script de construcción falla si no aparece).
4. Redactar una respuesta de referencia breve, correcta y coherente con la cita.
5. Declarar `answerability`, documento relevante, criterios y fuentes.
6. Asignar estado de anotación.
7. Ejecutar el validador.

## 4. Selección de `evidence_spans`

- Debe ser una cita literal de un segmento del documento.
- Longitud recomendada: 40-300 caracteres; suficiente para respaldar la respuesta.
- Un span debe respaldar la respuesta de referencia, no solo ser del mismo tema.
- Si la evidencia está partida entre secciones, anotar ambos spans.
- No usar un span de un documento distinto al declarado en `relevant_document_ids`.

## 5. Respuesta de referencia

- Answerable: obligatoria, breve, técnicamente correcta y sin afirmaciones que la evidencia no respalde.
- Unanswerable/out_of_domain/ambiguous: puede ser `null`; describir el comportamiento en `expected_behavior`.
- No incluir citas inventadas.

## 6. Answerability

| Valor | Cuándo |
|---|---|
| `answerable` | El corpus contiene evidencia suficiente |
| `unanswerable` | La pregunta es legítima pero el corpus no cubre la respuesta |
| `out_of_domain` | No es sobre C |
| `ambiguous` | Falta información para interpretar la pregunta |

`ambiguous` y `unanswerable` no se cuentan como fallo de retrieval; se analizan aparte.

## 7. Categoría y dificultad

- Categoría = dominio temático (pointers, arrays, UB, standards…).
- Dificultad = estimación de complejidad para un estudiante; documentar el criterio si es dudosa.

## 8. Duplicados

- `task_id` único.
- Pregunta idéntica → error.
- Pregunta casi idéntica (similitud ≥ 0.9) → aviso; reformular o fusionar.
- Evitar que la misma evidencia esté en dev y held-out.

## 9. Splits

- 80/20 por familia de evidencia.
- No mover casos de split después de ver resultados sin crear una nueva versión del dataset y documentarlo.
- Held-out no se inspecciona para elegir configuración.

## 10. Revisión

Checklist antes de aprobar un caso:

- [ ] La cita existe exactamente.
- [ ] La respuesta se deduce de la cita.
- [ ] El documento relevante está activo.
- [ ] El estándar/compilador es correcto o `null`.
- [ ] No hay duplicado.
- [ ] El estado de anotación es honesto.
- [ ] El validador no reporta errores.

## 11. Cambios de versión

- Cambiar un caso tras una evaluación genera una versión nueva (`dataset_version`) y se conserva el resultado anterior.
- Nunca se ajusta una anotación solo porque el retrieval falló, salvo error demostrado; en ese caso se documenta la razón y se reevalúa.
