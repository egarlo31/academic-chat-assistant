# Implementation Plan — Academic Chat Assistant v1.0.0

- **Estado:** Fases 0–14 ejecutadas en modo integral autónomo (2026-12-21); veredicto **CONDITIONAL PASS** en `docs/reviews/ACCEPTANCE_REVIEW.md`. Sin commits ni pushes; `main` en `4a83d67`.
- **Base:** `docs/reviews/INITIAL_AUDIT.md` (commit `4a83d67`).
- **Evidencia de Fase 1:** `docs/reviews/PHASE_01_REPORT.md`, `docs/reviews/DEPENDENCY_SECURITY_REPORT.md`, `docs/evaluation/BASELINE_CONFIGURATION.md`.
- **Evidencia de Fase 4:** `docs/reviews/PHASE_04_REPORT.md`, `docs/reviews/INGESTION_RCA.md`, `docs/architecture/DOCUMENT_PIPELINE.md`, `docs/evaluation/CORPUS_SPECIFICATION.md`, `docs/project/REMEDIATION_TRACKER.md`.
- **Evidencia de Fase 2:** `docs/reviews/PHASE_02_REPORT.md`, `docs/evaluation/EVALUATION_METHODOLOGY.md`, `docs/evaluation/DATASET_SPECIFICATION.md`, `docs/evaluation/BASELINE_RESULTS.md`, `docs/evaluation/ERROR_ANALYSIS.md`, `docs/evaluation/EXPERIMENTAL_PROTOCOL.md`, `docs/evaluation/CORPUS_COVERAGE.md`.
- **Evidencia de Fase 3:** `docs/reviews/PHASE_03_REPORT.md`, `docs/evaluation/OPTIMIZATION_HYPOTHESES.md`, `docs/evaluation/EXPERIMENT_REGISTRY.md`, `docs/evaluation/RETRIEVAL_COMPARISON.md`, `docs/evaluation/ABLATION_STUDY.md`, `docs/evaluation/OPTIMIZED_CONFIGURATION.md`, `docs/evaluation/OPTIMIZATION_ERROR_ANALYSIS.md`, `docs/evaluation/QUALITY_LATENCY_TRADEOFFS.md`.
- **Evidencia de Fase 3.1:** `docs/reviews/PHASE_03_1_REPORT.md`, `docs/evaluation/CANDIDATE_RECALL_ANALYSIS.md`, `docs/evaluation/RERANKER_SELECTION.md`, `docs/evaluation/CONTEXT_EXPANSION_RESULTS.md`, `docs/evaluation/FINAL_RETRIEVAL_COMPARISON.md`, `docs/evaluation/DATASET_CHANGELOG.md`, `docs/evaluation/FINAL_RETRIEVAL_CONFIGURATION.md`.
- **Regla de trabajo:** cada fase se cierra solo cuando sus criterios de aceptación se verifican con evidencia ejecutada. Lo no ejecutado se reporta como no ejecutado.
- **Restricciones:** sin commits, pushes, despliegues externos, llamadas facturables ni cambios destructivos de base de datos sin autorización explícita.

---

## 1. Principios de ejecución

1. No optimizar sin línea base (Fase 2 antes de Fase 3).
2. No construir sobre mocks cuando la pregunta exige medir el sistema real.
3. Separar siempre: unitario con dobles, integración con infraestructura real, sistema con proveedor externo, rendimiento real.
4. Todo cambio funcional llega con test y actualización de documentación.
5. El conjunto held-out no se usa para elegir configuración.
6. Los secretos no entran en logs, artefactos ni control de versiones.
7. Si una tarea depende de un servicio o credencial no disponible, se documenta el bloqueo y se continúa con trabajo independiente seguro.

---

## 2. Dependencias y orden de implementación

```mermaid
flowchart TD
    P0["Fase 0 · Auditoría (completada)"]
    P1["Fase 1 · Reproducibilidad y limpieza"]
    P2["Fase 2 · Framework de evaluación"]
    P3["Fase 3 · Optimización RAG"]
    P4["Fase 4 · Ingesta documental"]
    P5["Fase 5 · Citaciones y trazabilidad"]
    P6["Fase 6 · Contexto conversacional"]
    P7["Fase 7 · Seguridad y confiabilidad"]
    P8["Fase 8 · Backend e ingeniería"]
    P9["Fase 9 · Testing y QA"]
    P10["Fase 10 · Observabilidad"]
    P11["Fase 11 · Docker y despliegue"]
    P12["Fase 12 · CI/CD"]
    P13["Fase 13 · Presentación profesional"]
    P14["Fase 14 · Acceptance Review"]

    P0 --> P1
    P1 --> P2
    P1 --> P4
    P4 --> P2
    P2 --> P3
    P2 --> P5
    P1 --> P6
    P5 --> P7
    P6 --> P7
    P7 --> P8
    P3 --> P9
    P5 --> P9
    P6 --> P9
    P8 --> P9
    P9 --> P10
    P1 --> P11
    P11 --> P12
    P2 --> P13
    P3 --> P13
    P9 --> P13
    P12 --> P14
    P13 --> P14
    P10 --> P14
```

### 2.1 Camino crítico

`P1 → P4 → P2 → P3 → P13 → P14`

- **P1** desbloquea todo: sin dependencias fijadas, corpus y runtimes declarados no hay reproducibilidad.
- **P4** debe entrar temprano porque el corpus y los metadatos son la base del dataset de evaluación.
- **P2** es la máxima prioridad del encargo y bloquea la optimización (P3) y la evidencia para P13.
- **P3** no puede empezar sin línea base de P2.
- **P13/P14** dependen de resultados reales, no de afirmaciones.

### 2.2 Trabajo paralelizable

| Bloque | Puede ejecutarse en paralelo con | Condición |
|---|---|---|
| P1 (limpieza, lint, runtimes) | P4 (manifiestos de corpus) | Comparten `.gitignore` y estructura; coordinar cambios |
| P6 (contexto conversacional) | P2/P5 | Mientras no cambie el contrato de forma incompatible |
| P7 (seguridad) | P5/P6 | Tras estabilizar contrato de contexto y citas |
| P8 (backend engineering) | P9 | Refactor y pruebas se retroalimentan |
| P10/P12 | P11 | CI necesita Dockerfile; observabilidad puede ir antes |
| P13 (README) | P14 | El README usa resultados; la aceptación los valida |

---

## 3. Backlog priorizado

### Prioridad P0 (bloqueantes de release)

1. Dependencias y runtimes reproducibles (P1).
2. Corpus de demostración reproducible + manifiesto/licencias (P1/P4).
3. Dataset y framework de evaluación (P2).
4. Contexto conversacional (P6).
5. Citación verificable (P5).
6. Idempotencia y trazabilidad de ingesta (P4).
7. Evidencia insuficiente / abstención (P7).
8. Pruebas herméticas y verdes (P9).

### Prioridad P1 (necesarias para v1.0 profesional)

9. Optimización RAG con experimentos controlados (P3).
10. Separación de contexto no confiable / prompt injection (P7).
11. Integración real PostgreSQL/pgvector/Ollama y e2e (P9).
12. Docker, compose y Makefile (P11).
13. CI/CD (P12).
14. README profesional en inglés con resultados reales (P13).
15. Observabilidad básica (P10).

### Prioridad P2 (mejoras posteriores si el tiempo lo permite)

16. Reranking (solo si los experimentos lo justifican).
17. Estrategias híbridas/bm25 avanzadas.
18. nDCG@k si hay etiquetas de relevancia graduadas.
19. Matriz CI multiplataforma.
20. Frontend: mejoras de usabilidad pendientes de pruebas manuales.

---

## 4. Plan por fases

### Fase 1 · Reproducibilidad y limpieza

**Objetivo:** un clon limpio se configura siguiendo solo la documentación.

| Tarea | Detalle |
|---|---|
| F1-01 | Eliminar del índice `__pycache__/*.pyc`, `.vscode/settings.json` y `package-lock-LAPTOP-IA8I4AQA.json` (conservar copias locales si se desea). |
| F1-02 | Unificar scripts duplicados (`prueba_servicio.py` raíz vs backend) y mover/eliminar `prueba_scraping.py`. |
| F1-03 | Declarar runtime: `.python-version`, `frontend/.nvmrc` o `engines`, y documentarlo. |
| F1-04 | Lockfile Python (uv/pip-tools) con dependencias directas y transitivas, separando dev/runtime. |
| F1-05 | `pyproject.toml` con Ruff (lint+format), configuración de Pytest y metadata del proyecto. |
| F1-06 | ESLint + Prettier en frontend e integración en scripts npm. |
| F1-07 | Separar dependencias backend `requirements-dev.txt` si se mantiene el formato txt. |
| F1-08 | Actualizar `.gitignore` (no ignorar todos los PDF; ignorar solo corpus restringido y artefactos generados). |
| F1-09 | Guía de instalación multiplataforma (macOS/Linux/Windows) y `.env.example` completo. |
| F1-10 | Mecanismo reproducible de corpus de demostración con licencia (ver Fase 4). |

**Depende de:** Fase 0.
**Riesgos:** cambiar el lockfile puede alterar versiones y romper tests; los PDFs del corpus grande pueden tener restricciones de redistribución.
**Criterio de aceptación:**
- `git ls-files` no contiene `.pyc`, `__pycache__`, `.vscode` ni lockfiles de otras máquinas.
- Un entorno limpio instala backend y frontend solo con comandos documentados.
- `make lint` (o comando equivalente) ejecuta Ruff y ESLint.
- `python --version` y `node --version` declarados y usados en CI.
- No se elimina ninguna dependencia funcional sin justificación.

**Entregables:** configuración de toolchain, lockfiles, documentación de instalación.

**Estado (2026-12-20): completada.** Evidencia en `docs/reviews/PHASE_01_REPORT.md`. Residual: upgrade mayor Vite/Vitest diferido, `ruff format` no aplicado globalmente y escaneo de CVEs Python pendiente.

---

### Fase 2 · Framework de evaluación de RAG y LLMs

**Objetivo:** medir por separado recuperación, generación, citación, rendimiento, robustez y fallos, con artefactos reproducibles.

**Tareas:**

| Tarea | Detalle |
|---|---|
| F2-01 | Esquema del dataset (Pydantic/JSON Schema) con los campos del encargo; campos no verificables como `null`/`pending_review`. |
| F2-02 | Dataset inicial ~100 casos por categorías (fundamentos, sintaxis, tipos, punteros, arreglos, memoria, biblioteca estándar, estructuras, interpretación de código, errores de compilación/ejecución/lógicos, UB, estándares, compiladores, ambiguas, fuera de dominio, sin evidencia, documentación contradictoria, prompt injection). |
| F2-03 | Revisión y verificación de cada caso contra documentación técnica confiable; estado `reviewed`/`pending`; excluir pendientes de conclusiones. |
| F2-04 | Split dev/held-out con manifiesto y hash; regla de no contaminación. |
| F2-05 | Métricas de retrieval: Precision@k, Recall@k, Hit@k, MRR, nDCG@k (si hay relevancia graduada), por caso/categoría/global y varios K. |
| F2-06 | Métricas de generación: Technical Correctness, Explanation Correctness, Faithfulness, Groundedness, Answer Relevancy, Citation Accuracy/Completeness, Educational Usefulness, Version Compatibility, Clarity, Abstention Accuracy. |
| F2-07 | Combinar reglas deterministas, validación contra referencias, evaluación humana y LLM-as-judge con rúbrica explícita, modelo y configuración registrados. |
| F2-08 | Calibrar el judge con una muestra revisada manualmente y calcular concordancia; documentar sesgos y no usarlo como única evidencia de exactitud técnica. |
| F2-09 | Runners de Experimentos A (LLM sin RAG), B (RAG original) y C (RAG optimizado) con mismas preguntas, modelo, parámetros y procedimiento. |
| F2-10 | Métricas operacionales: latencias por componente y end-to-end, p50/p95/p99, tokens in/out, errores, reintentos, tasa de éxito, coste calculable con datos verificables. |
| F2-11 | Artefactos JSON/JSONL/CSV/Markdown con configuración, versiones de modelo/documentos/índice, commit, entorno, resultados por categoría, errores, limitaciones, comparaciones e intervalos cuando aplique. |
| F2-12 | Gráficas/tablas de impacto RAG vs no-RAG generadas desde resultados reales. |

**Depende de:** F1 (entorno fijado), F4 (corpus y metadatos para etiquetar evidencia).
**Riesgos:**
- Anotar `relevant_document_ids` sin corpus real sería inventar: mitigación = construir el dataset después de F4 y marcar pendientes.
- Coste/límites de Groq: mitigación = piloto pequeño, caché de respuestas, ejecución opt-in y presupuesto autorizado.
- Sesgo del judge: mitigación = rúbrica, muestra humana, concordancia y no depender solo de él.
- Sobreajuste al dev set: mitigación = held-out reservado hasta la configuración final.

**Criterio de aceptación:**
- Existe un comando único que ejecuta evaluación sobre el split dev y produce artefactos versionables (sin datos gigantes).
- Las métricas de retrieval se calculan al menos para k ∈ {1,3,5,10} cuando el dataset lo permite.
- Los Experimentos A/B/C comparten preguntas y configuración de generación; las diferencias están registradas.
- Ningún resultado se reporta sin artefacto asociado; los casos `pending_review` se excluyen y se cuantifican.
- El judge registra modelo, prompt, temperatura y concordancia con la muestra humana.

**Entregables:** `evaluation/` (datasets, métricas, runners, configuraciones), `reports/experiments/` con artefactos reales.

**Estado (2026-12-21): completada con pendientes.** Evidencia en `docs/reviews/PHASE_02_REPORT.md`: 101 casos (84 con evidencia verificada), métricas con 30 pruebas, baseline real de retrieval sobre 64 casos dev (chunk recall@5 0.508, document-level 0.953), análisis de errores y presupuesto de generación (800,320 tokens). Pendiente: ejecución real de generación/judge (sin autorización de gasto) y validación humana del ground truth.

---

### Fase 3 · Optimización experimental del RAG

**Objetivo:** elegir la configuración final con evidencia, a partir de una línea base medida.

**Prerrequisito:** Fase 2 aprobada con línea base de la configuración original: `nomic-embed-text`, PostgreSQL+pgvector, chunk 1000/200, búsqueda vectorial, top-k 3.

| Tarea | Detalle |
|---|---|
| F3-01 | Congelar y documentar la línea base (config, commit, índice, métricas). |
| F3-02 | Experimentos de chunking: tamaños, overlap, recursive, tokens, por secciones, consciente de bloques de código; preservar procedencia. |
| F3-03 | Embeddings alternativos solo con justificación; comparar calidad, conceptos de C, multilingüe, dimensionalidad, longitud máxima, latencia, memoria, coste y hardware. |
| F3-04 | Retrieval: dense, sparse/BM25, híbrido, RRF, filtros de metadatos, umbrales, top-k. Componentes intercambiables. |
| F3-05 | Reranking: investigar cross-encoder/ relevancia / deduplicación; implementar solo si la mejora justifica latencia y recursos. |
| F3-06 | Context management: presupuesto de tokens, selección, deduplicación, prioridad de fuentes, conservación de referencias, evidencia insuficiente, contradicciones. |
| F3-07 | Selección final conjunta de calidad, fidelidad, latencia, recursos, coste y mantenibilidad; documentar trade-offs. |
| F3-08 | Evaluación final sobre held-out con la configuración congelada. |

**Depende de:** F2.
**Riesgos:** sobreajuste al dev; coste de reindexar múltiples configuraciones; incompatibilidad de embeddings; mejoras que no generalizan.
**Criterio de aceptación:**
- Cada configuración evaluada tiene artefacto y tabla comparativa.
- La configuración final se justifica con métricas y trade-offs, no solo con la puntuación máxima.
- El held-out se evalúa una vez con la configuración final.
- Reranking solo se mantiene si hay mejora medida frente a su coste.

**Estado (2026-12-21): completada con objetivos de calidad no alcanzados.** Evidencia en `docs/reviews/PHASE_03_REPORT.md`: 21 experimentos reales; híbrido RRF(10) como candidata C (R@5 0.578 vs baseline 0.508, DocR@5 0.938, p95 39.4 ms); objetivos R@5 0.70 / Hit 0.75 / MRR 0.55 no alcanzados. H6 (cross-encoder) no evaluada por falta de modelo autorizado.

---

### Fase 4 · Ingeniería de datos e ingesta documental

**Objetivo:** ingesta idempotente, trazable y reproducible.

| Tarea | Detalle |
|---|---|
| F4-01 | IDs estables de documento y chunk; SHA-256 de documento y chunk; usar IDs deterministas como identificadores reales en `add_documents(ids=...)`/upsert. |
| F4-02 | Detección de duplicados y manifiesto de documentos (`document_id`, hash, versión, origen, licencia, estado). |
| F4-03 | Ingesta idempotente: reejecutar no incrementa registros; actualización y eliminación por documento. |
| F4-04 | Versionado documental y de índice (corpus + chunking + embedding + modelo). |
| F4-05 | Validación de metadatos con esquema Pydantic; valores desconocidos explícitos, nunca inventados. |
| F4-06 | Manejo de archivos inválidos, lotes, recuperación ante fallos parciales y registro de operaciones. |
| F4-07 | Procedimiento de revisión documental (fiabilidad, integridad, relevancia, vigencia, estándares, licencia, contradicciones) y separación aprobado/pendiente. |
| F4-08 | Reconstrucción reproducible del índice y rechazo de embeddings incompatibles. |
| F4-09 | Corpus de demostración con licencia y script de obtención/verificación por hash. |

**Depende de:** F1.
**Riesgos:** pérdida de datos si se borra/reindexa sin backup; licencias del corpus; cambios de chunking invalidan IDs si no se versionan.
**Criterio de aceptación:**
- Dos ingestas consecutivas del mismo corpus dejan el mismo número de filas y chunks (test contra PostgreSQL real o test de integración con doble fiel que verifique los IDs pasados).
- Un cambio de documento actualiza solo sus chunks.
- Un documento eliminado del manifiesto desaparece del índice.
- El índice rechaza un embedding de modelo/dimensión distinta.
- Cada chunk valida el esquema de metadatos.
- Ningún dato desconocido se rellena con una suposición.

**Estado (2026-12-20): completada con bloqueos.** Evidencia en `docs/reviews/PHASE_04_REPORT.md`: integración real con PostgreSQL 18 + pgvector 1.0.0 (5 passed), 18 pruebas unitarias, corpus demo de 3 documentos/278 chunks con hashes verificados. Bloqueos: `nomic-embed-text` no disponible, corpus histórico y colección legada ausentes, migración de datos sin autorización.

---

### Fase 5 · Citaciones y trazabilidad

**Objetivo:** cada referencia del texto es verificable contra un fragmento real.

| Tarea | Detalle |
|---|---|
| F5-01 | Contexto numerado con identificadores estables `[1]..[n]`. |
| F5-02 | Contrato de prompt: citar solo fuentes del contexto; no inventar referencias. |
| F5-03 | Parser y validador post-generación: referencias existentes, dentro de rango, sin duplicados inválidos, sin fuentes inventadas. |
| F5-04 | Respuesta estructurada: `answer`, `citations` (n, chunk_id, title, url/path, page/section, standard/version) y lista de fuentes recuperadas vs citadas. |
| F5-05 | Detección de afirmaciones sin respaldo documental (al menos heurística + criterio explícito). |
| F5-06 | Frontend: render de referencias inline y lista de fuentes; corregir rutas relativas locales (no convertir en enlace). |
| F5-07 | Tests de citación: válida, fuera de rango, inventada, duplicada, ausente. |

**Depende de:** F2 (métricas de Citation Accuracy/Completeness).
**Riesgos:** el modelo no cumpla el formato; cambios de contrato afecten al frontend; referencias múltiples a un mismo chunk.
**Criterio de aceptación:**
- Toda cita del texto mapea a un chunk recuperado; ninguna cita inventada se presenta como válida.
- El frontend muestra referencia y fuente de forma navegable o identificable, nunca como enlace roto a una ruta local.
- Métricas de Citation Accuracy/Completeness medidas sobre el dataset.
- Tests de regresión para cada caso de referencia inválida.

---

### Fase 6 · Contexto conversacional

**Objetivo:** soporte real de multi-turno, acotado y seguro.

| Tarea | Detalle |
|---|---|
| F6-01 | Contrato API con `history` opcional (roles `user`/`assistant`), límites de longitud y número de mensajes. |
| F6-02 | Validación de roles y contenido; rechazo 422 de historial inválido. |
| F6-03 | Presupuesto de tokens: selección de mensajes relevantes, truncado y prioridad. |
| F6-04 | Reformulación de consulta dependiente del contexto (heurística o LLM) con trazabilidad de la consulta usada. |
| F6-05 | Reinicio de conversación y compatibilidad con el frontend (que ya conserva historial local). |
| F6-06 | Frontend envía historial reciente y maneja el nuevo contrato. |
| F6-07 | Tests de multi-turno («¿Cómo funciona malloc?» → «¿Y cómo libero esa memoria?»). |

**Depende de:** F1 (y coordinarse con F5 por el contrato).
**Riesgos:** coste de reformular con LLM; historial malicioso o excesivo; incompatibilidad con clientes existentes.
**Criterio de aceptación:**
- El segundo turno resuelve la referencia y recupera evidencia sobre `free`.
- Historial inválido → 422; historial demasiado largo → truncado controlado, nunca error 500.
- El contrato sigue aceptando peticiones sin historial (compatibilidad).
- Tests cubren roles inválidos, límites y reinicio.

---

### Fase 7 · Seguridad y confiabilidad

**Objetivo:** análisis de amenazas RAG y controles proporcionados al riesgo.

| Tarea | Detalle |
|---|---|
| F7-01 | Threat model documentado: injection directa/indirecta, poisoning, secretos, referencias, fuera de dominio, alucinaciones, entradas largas, abuso, XSS, enlaces peligrosos, logs. |
| F7-02 | Separación de instrucciones y datos no confiables en el contexto (delimitadores, etiquetas, roles); no depender solo del system prompt. |
| F7-03 | Validación de entrada, de respuesta estructurada y de referencias. |
| F7-04 | Límites de consumo, rate limiting si se expone, CORS restrictivo, sanitización y manejo seguro de excepciones. |
| F7-05 | Evidencia insuficiente: umbral calibrado en dev, abstención, distinción documentación vs conocimiento general, comunicación de incertidumbre. |
| F7-06 | Documentación contradictoria: conservar referencias, considerar estándar/versión, priorizar fuentes justificadamente, no combinar incompatibles y reconocer lo irresoluble. |
| F7-07 | Casos de prueba de injection directa/indirecta, XSS de respuesta, URL peligrosa, entrada excesiva, log con secreto. |

**Depende de:** F5, F6.
**Riesgos:** falsos positivos de seguridad que rompan utilidad; el modelo puede obedecer instrucciones del documento aun con delimitadores.
**Criterio de aceptación:**
- Un documento con instrucciones embebidas no altera el comportamiento esperado en tests de regresión.
- No se filtra el system prompt ni secretos en respuestas/logs de prueba.
- Umbral de abstención justificado con el split dev.
- Contradicciones entre fuentes se reportan sin fusionarse en una conclusión no soportada.
- CORS y rate limit configurados por entorno y probados.

---

### Fase 8 · Backend e ingeniería de software

**Objetivo:** reforzar SOLID, tipado, errores, configuración, concurrencia y ciclo de vida.

| Tarea | Detalle |
|---|---|
| F8-01 | Extraer `ContextBuilder` de `ChatService`; responsabilidades claras. |
| F8-02 | Inyección de configuración por constructor/Depends; eliminar singletons de import cuando sea viable. |
| F8-03 | Revisar interfaces y tipado (mypy opcional si se adopta); manejo de excepciones y mapeo HTTP completo. |
| F8-04 | Timeouts/reintentos con deadline coherente frontend-backend-Ollama-PostgreSQL-Groq y cancelación. |
| F8-05 | Health checks: liveness vs readiness sin inferencia. |
| F8-06 | Conexiones: pool, statement timeout, cierre en lifespan. |
| F8-07 | Comprobar independencia del proveedor con un segundo fake provider; no es obligatorio implementar otro real. |

**Depende de:** F7.
**Riesgos:** refactor que introduzca regresiones; sobreingeniería.
**Criterio de aceptación:**
- `ChatService` queda como orquestador delgado con tests de sus colaboradores.
- `/ready` refleja dependencias reales; `/health` sigue siendo liveness.
- El deadline de petición está documentado y probado.
- No se rompe el contrato existente sin versionarlo.

---

### Fase 9 · Testing y Quality Assurance

**Objetivo:** suites herméticas, completas y honestas.

| Tarea | Detalle |
|---|---|
| F9-01 | Reparar aislamiento de `Settings` en tests y eliminar la dependencia de `.env` o de variables exportadas. |
| F9-02 | Separar marcadores: `unit`, `integration`, `e2e`, `llm`, `performance`. Default = unit rápido y hermético. |
| F9-03 | Unit tests de chunking, validación documental, metadatos, IDs, context builder, estrategias de retrieval, validación de citas, configuración, errores, historial y métricas de evaluación. |
| F9-04 | Integración real con PostgreSQL/pgvector, ingesta, Ollama, embeddings, retrieval y API (compose o servicios locales). |
| F9-05 | Groq opt-in con presupuesto controlado. |
| F9-06 | E2E: frontend → API → retriever → PostgreSQL → Ollama → LLM → respuesta → citas → frontend; escenarios normales, fallos parciales y dependencias no disponibles. |
| F9-07 | Prueba de regresión por cada defecto corregido relevante. |
| F9-08 | Rendimiento real: API con mocks, retrieval real, generación real y e2e, claramente etiquetados; p50/p95/p99 y errores. |

**Depende de:** F3, F5, F6, F8.
**Riesgos:** servicios no disponibles; tests lentos; umbrales de carga dependientes de la máquina.
**Criterio de aceptación:**
- `pytest` por defecto verde en limpio sin variables ni `.env`.
- Existe al menos una prueba de integración real y una e2e documentada como ejecutada en esta máquina o en CI.
- Las pruebas con Groq son opt-in y no se ejecutan por defecto.
- Ningún resultado simulado se presenta como medición del sistema real.

---

### Fase 10 · Observabilidad

**Objetivo:** diagnosticar sin almacenar datos sensibles.

| Tarea | Detalle |
|---|---|
| F10-01 | Structured logging + request/correlation ID. |
| F10-02 | Latencias por componente, modelo, configuración de retrieval, chunks, tokens, errores y reintentos. |
| F10-03 | Evitar credenciales, secretos, información sensible y mensajes completos de usuario sin política justificada. |
| F10-04 | Documentar interpretación de logs y diagnóstico de fallos comunes. |

**Depende de:** F9.
**Criterio de aceptación:** una petición genera un log correlacionable con latencias y tokens, sin secretos ni mensaje completo del usuario; la guía de diagnóstico existe.

---

### Fase 11 · Docker y despliegue

**Objetivo:** entorno reproducible desde limpio.

| Tarea | Detalle |
|---|---|
| F11-01 | Dockerfile backend y frontend (multistage para frontend). |
| F11-02 | Compose: PostgreSQL+pgvector, Ollama configurable, volúmenes persistentes, healthchecks, red interna. |
| F11-03 | No exponer PostgreSQL/Ollama públicamente por defecto; permitir Ollama local fuera de Docker. |
| F11-04 | `.env` de ejemplo completo, `.dockerignore`, inicialización de servicios. |
| F11-05 | Makefile: `setup`, `start`, `stop`, `ingest`, `test`, `evaluate`, `lint`. |
| F11-06 | Verificación desde entorno limpio y documentación de troubleshooting. |

**Depende de:** F1.
**Riesgos:** descarga de modelos de Ollama grande; diferencias de aceleración hardware; tiempos de build.
**Criterio de aceptación:** `make setup && make start` funciona en un entorno limpio (verificado o documentado como no verificado si falta Docker/hardware); servicios no expuestos; `make test` corre ambas suites; el compose usa imágenes/versiones fijadas.

---

### Fase 12 · CI/CD

**Objetivo:** calidad automatizada y reproducible.

| Tarea | Detalle |
|---|---|
| F12-01 | Workflow de instalación reproducible. |
| F12-02 | Lint Python (Ruff) y JS (ESLint), análisis estático. |
| F12-03 | Pytest unitario y Vitest; build del frontend. |
| F12-04 | Integración viable en CI (servicio PostgreSQL+pgvector); Ollama como job opt-in si el runner lo permite. |
| F12-05 | Build de imágenes Docker. |
| F12-06 | Separar deterministas de credenciales, carga extensa, evaluación costosa y proveedores externos. |
| F12-07 | Sin secretos en logs ni artefactos. |

**Depende de:** F11 (Docker) y F1 (lockfiles).
**Criterio de aceptación:** un PR ejecuta lint + unit + build; los jobs con credenciales o evaluación no corren por defecto; los secretos usan el mecanismo del CI.

---

### Fase 13 · Presentación profesional

**Objetivo:** README principal en inglés que represente fielmente el sistema y su evidencia.

Secciones: Problem Statement, Project Overview, Main Features, Architecture, Technology Stack, RAG Pipeline, Evaluation Methodology, Experimental Results, Installation, Quick Start, API Usage, Testing, Deployment, Limitations, Future Work, License.

Incluir diagramas Mermaid, capturas reales, ejemplos reales, resultados verificables, comparación sin/con RAG, evidencia de pruebas y enlaces a docs. Sin estadísticas inventadas. Si la licencia no está aprobada, documentarlo como pendiente.

**Depende de:** F2, F3, F9.
**Criterio de aceptación:** cada cifra del README enlaza a un artefacto generado; las capturas son reales; el README permite el Quick Start sin otras fuentes.

---

### Fase 14 · Acceptance Review

**Objetivo:** auditoría final independiente.

| Tarea | Detalle |
|---|---|
| F14-01 | Comparar implementación con requisitos funcionales, no funcionales, alcance aprobado, arquitectura, plan, resultados y criterios de aceptación. |
| F14-02 | Clasificar cada requisito: Implemented and verified / Implemented but not verified / Partially implemented / Not implemented / Out of scope. |
| F14-03 | Identificar defectos pendientes, riesgos residuales, limitaciones, deuda técnica, recomendaciones y evidencia de cumplimiento. |
| F14-04 | Emitir veredicto PASS / CONDITIONAL PASS / FAIL con justificación. |

**Regla:** no PASS si hay requisitos críticos incumplidos o sin verificar.

**Entregables:** `docs/reviews/ACCEPTANCE_REVIEW.md`, `docs/reviews/REMEDIATION_REPORT.md`.

---

## 5. Criterios de aceptación transversales (por fase)

Toda fase se considera terminada cuando:

1. Sus tareas están implementadas o explícitamente bloqueadas con impacto documentado.
2. Las pruebas relevantes se ejecutaron y su resultado real está registrado.
3. No hay regresiones en las suites existentes (o están explicadas y corregidas).
4. La documentación afectada coincide con el código.
5. El estado del plan se actualiza.
6. No se introdujeron secretos ni artefactos no versionables.
7. Los resultados experimentales tienen artefacto y configuración asociados.

---

## 6. Riesgos del plan y mitigaciones

| ID | Riesgo | Prob. | Impacto | Mitigación | Fase |
|---|---|---|---|---|---|
| R1 | Corpus no disponible o con licencias restrictivas | Alta | Alta | Manifiesto + corpus de demostración con licencia; marcar casos `pending_review` y excluirlos | F1/F4 |
| R2 | Coste o rate limit de Groq durante evaluación | Media | Alta | Piloto pequeño, caché, ejecución opt-in, presupuesto autorizado, artefactos reutilizables | F2 |
| R3 | Ollama/hardware no disponible en CI | Alta | Media | Dobles en unit; integración real opt-in; documentar entorno | F9/F12 |
| R4 | Sesgo del LLM-as-judge | Alta | Media | Rúbrica, muestra humana, concordancia, no depender solo de él | F2 |
| R5 | Dataset anotado incorrectamente | Media | Alta | `review_status` por caso; excluir pendientes; revisión por muestreo | F2 |
| R6 | Sobreajuste de configuración al dev set | Media | Alta | Held-out congelado y una sola evaluación final | F2/F3 |
| R7 | Tests flaky por umbrales de máquina | Alta | Media | Markers, entornos declarados, umbrales relativos o separación de performance | F9 |
| R8 | Refactor de contexto rompe API/frontend | Media | Media | Campo opcional backward-compatible + contract tests | F6/F8 |
| R9 | Reindexar múltiples embeddings es costoso | Media | Media | Índices versionados por colección; comparar primero con subconjunto | F3/F4 |
| R10 | Cambios de lockfile rompen el entorno | Media | Media | PR pequeño, `pip check`, suite completa antes de commit | F1 |
| R11 | Dependencia de servicios externos en la demo final | Media | Alta | Artefactos de evaluación guardados; integración real documentada como opt-in | F2/F9 |
| R12 | Alcance excesivo (14 fases antes de v1.0) | Alta | Alta | Priorización P0/P1/P2 y cierre por criterios, no por deseo de exhaustividad | Todas |

---

## 7. Decisiones que requieren aprobación

| ID | Decisión | Opciones | Recomendación |
|---|---|---|---|
| D1 | Alcance de lenguajes de v1.0 | (a) Solo C; (b) C/C++/Python | **(a) Solo C**: es lo implementado y lo que dice FR-02; los docs de alcance deben corregirse |
| D2 | Corpus documental | (a) El usuario aporta los documentos; (b) descargar fuentes oficiales con licencia; (c) corpus de demostración pequeño | Aprobar (a)+(c) primero; nunca versionar material restringido |
| D3 | Herramienta de lockfile Python | pip-tools / uv / poetry / constraints | uv o pip-tools; no cambia tecnología central, pero requiere aprobación de toolchain |
| D4 | Versión de Python de referencia | 3.12 (disponible aquí) / 3.13 (documentada) / 3.14 | 3.12 o 3.13 soportada oficialmente por las dependencias; declarar una sola |
| D5 | Judge de evaluación | Groq GPT-OSS-120B / otro modelo / solo humano | Empezar con reglas + muestra humana; añadir judge con rúbrica validada |
| D6 | Presupuesto de experimentos Groq | Número de ejecuciones y límite de gasto | Autorizar un piloto acotado antes de la campaña de 100 casos × 3 experimentos |
| D7 | Ollama en Docker | (a) Servicio en compose; (b) host local por defecto con perfil opcional | (b): aprovecha hardware local y evita descargas enormes en CI — **superada el 2026-12-21**: despliegue Docker-only con embeddings Hugging Face ONNX en contenedor (ver `docs/architecture/DEPLOYMENT_DOCKER.md`); Ollama queda como proveedor opcional histórico |
| D8 | Licencia del proyecto | MIT / Apache-2.0 / GPL / decidir después | Decidir antes de publicar; si no, documentar como pendiente |
| D9 | Eliminación de artefactos versionados y scripts duplicados | Sí / conservar | Sí, con `git rm --cached` (no borra el archivo local) |
| D10 | Sustitución de embeddings | Mantener nomic / evaluar alternativas | Solo tras F2/F3 con evidencia; no sustituir ahora |
| D11 | Cambio de contrato para `history` | Campo opcional / nueva versión de endpoint | Campo opcional backward-compatible |
| D12 | Reformulación de consulta multi-turno | Heurística / LLM | Heurística primero; LLM solo si se mide una mejora |

**Aprobadas en la autorización de Fase 1 (2026-12-20):** D1 (C-only), D2 (corpus con verificación de licencias), D3 (uv), D4 (Python 3.12), D6 (sin llamadas facturables durante Fase 1) y D9 (limpieza de artefactos). Siguen pendientes: D5, D7, D8, D10, D11 y D12.

---

## 8. Estado del plan

| Fase | Estado | Evidencia |
|---|---|---|
| 0 · Auditoría | **Completada** | `docs/reviews/INITIAL_AUDIT.md`; suites ejecutadas (backend 49/51, frontend 52/52) |
| 1 · Reproducibilidad | **Completada** | `docs/reviews/PHASE_01_REPORT.md`; backend 50/50 por defecto, frontend 52/52, build OK |
| 2 · Evaluación | **Completada con pendientes** | `docs/reviews/PHASE_02_REPORT.md`; baseline retrieval real sobre dev (64 casos) |
| 3 · Optimización RAG | **Completada con objetivos de calidad no alcanzados** | `docs/reviews/PHASE_03_REPORT.md`; 21 experimentos reales, C congelada |
| 3.1 · Retrieval Refinement | **Completada parcialmente** | `docs/reviews/PHASE_03_1_REPORT.md`; pool audit, E12/E13; E11 bloqueada en su momento por descarga no autorizada |
| 3.2 · Reranking E11 | **Completada (rechazada con evidencia)** | `docs/evaluation/RERANKER_RESULTS_3_2.md`; MiniLM ONNX: ΔHit@3 −0.031 [−0.109,+0.047], latencia 588 ms ≫ presupuesto |
| 4 · Ingesta | **Completada con bloqueos** | `docs/reviews/PHASE_04_REPORT.md`; integración PostgreSQL real 5 passed, 1 skipped |
| 5 · Citaciones | **Completada** | Contexto numerado, validador y frontend; tests + E2E con doble LLM |
| 6 · Conversación | **Completada** | `history` opcional, presupuestos, reformulación heurística; tests + E2E |
| 7 · Seguridad | **Completada** | `docs/architecture/SECURITY_THREAT_MODEL.md`; delimitadores, abstención, CORS/límite configurables |
| 8 · Backend | **Completada** | `ContextBuilder`, híbrido RRF en producción, `/ready`, validación de índice, Retry-After |
| 9 · Testing/QA | **Completada con pendientes** | Unit + integración PG/Ollama + E2E (LLM doble); generación real pendiente (REM-072) |
| 10 · Observabilidad | **Completada** | X-Request-ID + logs sin cuerpos |
| 11 · Docker | **Completada** | Imágenes construidas y stack compose levantado/verificado |
| 12 · CI/CD | **Completada (sin ejecutar en GitHub)** | `.github/workflows/ci.yml`; requiere push para correr |
| 13 · README | **Completada** | README profesional en inglés con resultados reales |
| 14 · Acceptance | **Completada** | `docs/reviews/ACCEPTANCE_REVIEW.md`: CONDITIONAL PASS |
| Held-out final | **Evaluado una vez** | `docs/evaluation/HELDOUT_FINAL_EVALUATION.md`; RRF(10): Hit@3 0.60, R@5 0.65 (n=20) |

---

## 9. Aprobación

El 2026-12-21 se autorizó el modo integral autónomo (sin microfases ni autorizaciones por fase, con la restricción de no commits/pushes, no tocar `main`, no evaluar held-out hasta congelar la selección y no consumir APIs de pago). Se ejecutaron las Fases 3.2 y 5–14 y la evaluación final del held-out; el veredicto es **CONDITIONAL PASS** por objetivos de calidad de retrieval no alcanzados, generación real no medida (REM-072, requiere presupuesto Groq) y ground truth sin validación humana (REM-073). Bloqueos que requieren decisión externa: presupuesto Groq, licencia del proyecto (D8), migración de la colección legada (REM-065/066) y revisión humana del dataset.
