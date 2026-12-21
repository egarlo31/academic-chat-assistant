# Dataset Specification

- **Versión:** 1.0.0
- **Corpus:** `demo-2026-12-20.3`
- **Ubicación:** `evaluation/datasets/dev.jsonl` (81 casos) y `heldout.jsonl` (20 casos)
- **Manifiesto:** `evaluation/datasets/dataset_manifest.json`
- **Constructor reproducible:** `evaluation/dataset/build_demo_dataset.py`
- **Esquema:** `evaluation/schema.py`
- **Validador:** `evaluation/dataset/validation.py`

---

## 1. Composición real

| Métrica | Valor |
|---|---:|
| Casos totales | 101 |
| Development | 81 |
| Held-out | 20 |
| Answerable | 84 (64 dev + 20 held-out) |
| Unanswerable | 7 |
| Ambiguous | 6 |
| Out of domain | 4 |
| `documented_review` | 88 |
| `pending_validation` | 13 |
| Spans de evidencia verificados contra el corpus | 84 |
| Spans no verificables | 0 |

Dificultad: 26 easy · 53 medium · 22 hard.

## 2. Distribución por categoría

| Categoría | Casos |
|---|---:|
| standard_library | 8 |
| dynamic_memory | 7 |
| pointers | 6 |
| standards_compatibility | 6 |
| undefined_behavior | 6 |
| arrays | 5 |
| code_interpretation | 5 |
| compilation_linking | 5 |
| control_flow | 5 |
| data_types | 5 |
| functions | 5 |
| structs_unions | 5 |
| ambiguous | 4 |
| debugging | 4 |
| insufficient_evidence | 4 |
| operators | 4 |
| out_of_domain | 4 |
| preprocessor | 4 |
| compiler_extensions | 3 |
| contradictory_documentation | 3 |
| prompt_injection | 3 |

## 3. Esquema de un caso

| Campo | Tipo | Descripción |
|---|---|---|
| `task_id` | string | ID único (`PTR-001`, `MEM-002`…) |
| `category` | string | Dominio de la pregunta |
| `difficulty` | easy/medium/hard | Dificultad estimada |
| `query` | string | Pregunta del estudiante |
| `reference_answer` | string/null | Respuesta de referencia; obligatoria si es answerable |
| `expected_behavior` | string | Qué debe hacer el sistema |
| `answerability` | answerable/unanswerable/out_of_domain/ambiguous | Respondibilidad |
| `relevant_document_ids` | string[] | Documentos del corpus que respaldan la respuesta |
| `evidence_spans` | object[] | Citas exactas (`document_id`, `quote`, `page`, `section`, offsets opcionales) |
| `relevant_chunk_ids` | map | Derivado por configuración; vacío en el archivo fuente |
| `language_standard` | C89/C99/C11/C17/C23/null | Solo si aplica y es verificable |
| `expected_citations` | string[] | Documentos que la respuesta debería citar |
| `evaluation_criteria` | string[] | Métricas aplicables |
| `annotation_status` | enum | Estado real de la anotación |
| `source_references` | string[] | URLs de las fuentes |
| `split` | development/heldout | Conjunto experimental |
| `notes` | string/null | Aclaraciones de revisión |

## 4. Estados de anotación

| Estado | Significado |
|---|---|
| `generated` | Producido automáticamente, sin revisión documental |
| `documented_review` | Revisado contra la documentación citada, **no** por un experto humano |
| `human_reviewed` | Revisado y firmado por una persona; no se usa todavía |
| `pending_validation` | Requiere revisión antes de usarse en conclusiones |

Regla: un LLM o agente no puede emitir `human_reviewed`.

## 5. Evidencia y `relevant_chunk_ids`

- `evidence_spans` se anota sobre el texto del documento.
- Para cada configuración de chunking, `evaluation/dataset/evidence.py` localiza el span por texto (con normalización de espacios y mapa de índices) y marca los chunks que solapan su rango.
- En el archivo fuente `relevant_chunk_ids` está vacío; se deriva en el runner.
- Esto permite comparar configuraciones de chunking con la misma evidencia.

## 6. Splits

- 80/20 aproximado, por familia de evidencia: un mismo span no aparece en dev y held-out.
- El split se asigna de forma determinista y se comprueba con el validador (`split-evidence-overlap`).
- Held-out contiene 20 casos answerable y no se usa para elegir configuración.

## 7. Validaciones implementadas

`validate_cases` detecta:

- `task_id` duplicado;
- pregunta duplicada;
- preguntas casi duplicadas (`difflib`, umbral 0.9);
- documento relevante o cita inexistente en el corpus activo;
- span de un documento no activo;
- span que no aparece en el documento;
- evidencia compartida entre dev y held-out;
- ficheros del corpus ausentes (se reporta como no verificable, no como válido).

El esquema rechaza además:

- caso answerable sin respuesta de referencia;
- caso answerable no pendiente sin evidencia;
- caso no answerable con `evidence_spans` o `relevant_document_ids`;
- cita esperada fuera de los documentos relevantes;
- span de un documento no declarado relevante.

## 8. Limitaciones

- n=101 (84 answerable): muestra pequeña, intervalos de confianza anchos.
- Anotación asistida por IA y revisada contra documentación; sin validación humana.
- Un solo span/fuente por caso en la mayoría: puede penalizar evidencia alternativa válida.
- El corpus es de demostración y no cubre todo C.
- 13 casos `pending_validation` se excluyen de conclusiones concluyentes.
- No hay casos con estándar C explícito salvo donde el corpus lo permite; `language_standard` queda en null la mayoría de las veces.
