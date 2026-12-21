# Auditoría Técnica Inicial — Academic Chat Assistant

- **Fase:** 0 (auditoría, sin cambios funcionales)
- **Commit auditado:** `4a83d67` (`main`, working tree limpio)
- **Fecha:** 2026-12-20
- **Entorno de auditoría:** macOS (`darwin`), Python 3.12.13 (pyenv), Node.js v22.23.5, npm 10.9.9
- **Alcance:** repositorio completo, documentación de `docs/project/` y `docs/architecture/`, suites de prueba, scripts, frontend y configuración.
- **Método:** inspección estática de todo el código versionado + instalación limpia de dependencias + ejecución real de ambas suites + build del frontend + `npm audit` + `pip check`.
- **Veredicto de la fase:** la base arquitectónica es sólida y no requiere reescritura, pero el repositorio **no está listo para v1.0.0**: faltan capacidades Must-Have (contexto conversacional, evaluación, citación verificable, version-aware retrieval), el corpus no es reproducible y la suite de backend no es hermética.

---

## 1. Resumen ejecutivo

### 1.1 Fortalezas

- Monolito modular por capas (`routes` → `application` → `rag`/`llm` → `config`) con dependencias dirigidas correctamente.
- Abstracciones existentes y correctas: `LLMProvider` (Strategy) y `DocumentRetriever` (puerto), con `ChatService` recibiendo ambas por constructor.
- Contrato de errores de recuperación bien resuelto: `RetrievalError` distingue fallo de infraestructura de una lista vacía legítima, y la ruta lo mapea a HTTP 503.
- `RetrievedChunk` valida metadatos obligatorios en el borde de salida del retriever con Pydantic.
- Manejo de secretos: `SecretStr`, `RedactingFormatter` sobre loggers raíz/uvicorn, `.env` fuera de control de versiones.
- Renderizado Markdown del frontend seguro por construcción: sin `dangerouslySetInnerHTML`, con sanitización de esquemas de URL.
- Documentación de proyecto muy completa a nivel de requisitos y arquitectura objetivo.

### 1.2 Brechas principales

1. **No hay evaluación**: no existe dataset, métricas, runner ni artefactos; por tanto no hay evidencia experimental RAG vs no-RAG (FR-12, FR-24, NFR-16).
2. **No hay contexto conversacional**: el backend recibe solo el mensaje actual; el historial del frontend nunca viaja al backend (FR-09, DATA-02).
3. **La ingesta no es idempotente**: los `chunk_id` deterministas se guardan como metadatos, pero `PGVector.add_documents()` asigna IDs aleatorios; reindexar duplica registros (FR-16, NFR-04).
4. **No hay citación verificable**: el prompt no exige referencias numeradas y no existe validación de que una referencia citada corresponda al contexto (FR-20).
5. **El corpus documental no está versionado ni es reproducible**: `data/` no existe en el repo (ignorado por Git); las afirmaciones de >9,000 chunks no pueden reproducirse ni verificarse (DATA-06, NFR-04).
6. **No hay separación real entre instrucciones y documentos recuperados**: el contexto recuperado se concatena dentro del mensaje `system` (FR-23, NFR-15).

### 1.3 Conteo de cumplimiento (49 requisitos FR/NFR/DATA)

| Estado | Cantidad | Detalle |
|---|---:|---|
| Implemented and verified | 7 | FR-01, FR-02, FR-04, FR-06, FR-10, FR-11, DATA-01 |
| Implemented but not verified | 10 | FR-03, FR-07, NFR-01, NFR-03, NFR-05, NFR-06, NFR-08, NFR-11, NFR-12, DATA-08 |
| Partially implemented | 18 | FR-05, FR-08, FR-14, FR-16, FR-17, FR-19, FR-20, FR-23, NFR-02, NFR-07, NFR-09, NFR-10, NFR-13, NFR-14, NFR-15, DATA-05, DATA-06, DATA-07 |
| Not implemented | 14 | FR-09, FR-12, FR-13, FR-15, FR-18, FR-21, FR-22, FR-24, NFR-04, NFR-16, DATA-02, DATA-03, DATA-04, DATA-09 |
| Out of scope | 0 | — |

---

## 2. Inventario del repositorio

### 2.1 Estructura actual (versionada)

```text
academic-chat-assistant/
├── backend/
│   ├── app/
│   │   ├── application/chat_service.py      # orquestación + prompt + RAG
│   │   ├── config/settings.py               # Settings (pydantic-settings) + redacción
│   │   ├── llm/base.py, exceptions.py
│   │   ├── llm/providers/groq.py
│   │   ├── rag/retriever.py, exceptions.py
│   │   ├── routes/chat.py
│   │   └── schemas/chat.py
│   ├── scripts/ingesta.py, prueba_scraping.py, prueba_servicio.py, test_connection.py
│   ├── tests/                               # 8 archivos, 51 tests
│   └── main.py, README.md, .env.example
├── frontend/
│   ├── src/ (api, components, hooks, utils, tests)
│   ├── package.json, package-lock.json, package-lock-LAPTOP-IA8I4AQA.json
│   └── vite.config.js, vitest.config.js, .env.example
├── docs/ (architecture, project, tests)
├── scripts/ (spike_phase0.py, test_all.sh, test_backend.sh, test_frontend.sh)
├── __pycache__/*.pyc                        # versionado (defecto)
├── .vscode/settings.json                    # versionado (defecto)
├── prueba_servicio.py                       # duplicado del script de backend
├── pytest.ini, requirements.txt, README.md, .gitignore
```

### 2.2 Artefactos que no deberían estar versionados

| Archivo | Motivo |
|---|---|
| `__pycache__/retriever.cpython-311.pyc`, `...314.pyc` | Bytecode generado; además revela versiones de Python del equipo |
| `.vscode/settings.json` | Configuración local; apunta a `./tutor_env/bin/python`, ruta inexistente en el repo |
| `frontend/package-lock-LAPTOP-IA8I4AQA.json` | Lockfile específico de otra máquina, en conflicto con `package-lock.json` |

### 2.3 Ausencias relevantes

No existen: `data/`, `evaluation/`, `reports/`, `deployment/`, `.github/workflows/`, `Makefile`, `compose.yaml`, `Dockerfile`, `pyproject.toml`, lockfile de Python, `.python-version`, `.nvmrc`, configuración de Ruff, configuración de ESLint/Prettier, `LICENSE`.

---

## 3. Evaluación de la arquitectura

### 3.1 Lo que está bien y debe conservarse

| Componente | Evaluación |
|---|---|
| `LLMProvider` + `GroqProvider` | Abstracción correcta; el backend no depende del SDK de Groq fuera del adaptador. Permite un futuro proveedor local. |
| `DocumentRetriever` + `PostgresRetriever` | Puerto/adaptador correcto; `ChatService` no conoce pgvector. `close()` forma parte del ciclo de vida. |
| Taxonomía de excepciones | `LLMError` → configuración / rate limit / timeout / proveedor; `RetrievalError` con subclase de metadatos inválidos. La ruta mapea a HTTP 429/502/503/504 sin filtrar detalles internos. |
| Frontera Pydantic | `ChatRequest` valida longitud y recorte; `RetrievedChunk` valida fuente/título no vacíos. |
| Configuración centralizada | `Settings` tipado, `SecretStr`, validadores de rangos, redacción de logs. |
| Frontend | Separación cliente API / hook / componentes / utilidades; render seguro; abortos y límites de entrada. |

### 3.2 Lo que falta o está mal ubicado

- **`ChatService` concentra demasiadas responsabilidades**: recuperación, formateo de contexto, construcción del prompt y generación. La arquitectura objetivo define un `ContextBuilder` que no existe. Añadir historial, presupuesto de tokens y citas sin extraerlo producirá una clase inmantenible.
- **No existe capa de dominio para conversación, citas ni evaluación**: el contrato de la API es `{message}` → `{answer, sources}`; no modela historial, referencias numeradas ni resultados de evaluación.
- **La ingesta es un script monolítico**: carga, chunking, metadatos, embeddings e indexación en una sola función, sin servicio reutilizable, manifiestos ni idempotencia. Es el componente con mayor deuda estructural.
- **Configuración como singleton global con constantes de import**: `settings = Settings()` y constantes (`RAG_TOP_K`, `GROQ_MODEL`, …) se congelan al importar; dificulta inyección, tests y configuración por entorno.
- **Arranque acoplado y todo-o-nada**: `lifespan` construye Groq + Postgres juntos; un `ValueError` por falta de contraseña de PostgreSQL tumba el servidor en vez de producir un error de configuración controlado o un readiness degradado.
- **No hay observabilidad**: sin request ID, sin latencia por componente, sin conteo de chunks/tokens.
- **La documentación describe un sistema objetivo que la implementación no alcanza** (evaluación, `ContextBuilder`, version-aware retrieval, historial, citas). Es útil como norte, pero hoy no es una descripción fiel del sistema.

### 3.3 Veredicto

**Mantener la arquitectura y extenderla.** No se justifica una reescritura. Las extensiones necesarias son módulos nuevos dentro del monolito (contexto, citas, conversación, evaluación, ingesta como servicio), no un cambio de estilo arquitectónico.

---

## 4. Inventario de hallazgos

### 4.1 Severidad crítica

#### AUD-C01 · El contexto conversacional no existe en el backend y el frontend no lo envía

- **Severidad:** Critical
- **Evidencia:**
  - `backend/app/schemas/chat.py:3-18`: `ChatRequest` solo tiene `message`.
  - `backend/app/application/chat_service.py:81-114`: `ask(message)` no recibe ni usa historial.
  - `frontend/src/hooks/useChat.js:91`: `askAssistant(trimmed, …)` envía únicamente el mensaje actual, aunque el historial se persiste en localStorage (líneas 45-51, 62).
  - `docs/project/03_system_requirements.md:827-833` describe `POST /api/v1/chat {message, history}` y `generate_response(query, history)`, contrato que no existe.
- **Componente afectado:** API (`schemas/chat.py`, `routes/chat.py`), `ChatService`, `useChat.js`.
- **Requisito relacionado:** FR-09, DATA-02; criterio de aceptación MVP 15.
- **Impacto:** una pregunta de seguimiento como «¿Y cómo libero esa memoria?» se responde sin saber a qué se refiere; el MVP no cumple su criterio de conversación.
- **Propuesta:** añadir `history` opcional y acotado al contrato; `ContextBuilder` con presupuesto de tokens; reformulación de consulta dependiente del contexto; envío de historial reciente desde el frontend; pruebas de multi-turno.
- **Criterio de aceptación:** con dos turnos sobre `malloc` y «¿y cómo libero esa memoria?», el sistema recupera evidencia sobre `free` y responde coherentemente; historial inválido (roles, longitudes) devuelve 422; límite de tokens verificado.
- **Estado de verificación:** Confirmado por inspección de código y documentación.

#### AUD-C02 · No existe framework, dataset ni runner de evaluación

- **Severidad:** Critical
- **Evidencia:**
  - No existen `evaluation/`, `data/evaluation/` ni `reports/experiments/` (inventario de archivos versionados).
  - No hay métricas de retrieval ni de generación en el código; no hay comparación RAG vs no-RAG.
  - `docs/architecture/01_architecture_overview.md:367-383` define un componente de evaluación que no está implementado.
- **Componente afectado:** proyecto completo (capa de evaluación ausente).
- **Requisito relacionado:** FR-12, FR-24, NFR-16, DATA-03, DATA-09.
- **Impacto:** no puede demostrarse experimentalmente que el RAG aporta valor; no hay línea base para optimizar; v1.0 no puede aceptarse con evidencia.
- **Propuesta:** implementar dataset versionado (~100 casos, dev/held-out), métricas de retrieval (P@k, R@k, Hit@k, MRR, nDCG@k), rúbrica de generación, runners A/B/C, artefactos JSON/JSONL/CSV/Markdown con configuración, versiones, commit y entorno.
- **Criterio de aceptación:** una ejecución reproducible sobre el split de desarrollo genera artefactos con métricas por caso, categoría y globales para Experimentos A, B y C, sin usar el split final para seleccionar configuración.
- **Estado de verificación:** Confirmado por ausencia de código y directorios.

#### AUD-C03 · La ingesta no es idempotente: los `chunk_id` deterministas no son los IDs reales de pgvector

- **Severidad:** Critical
- **Evidencia:**
  - `backend/scripts/ingesta.py:69` calcula `chunk_id = "<source>:p<page>:c<idx>"` como metadato.
  - `backend/scripts/ingesta.py:106` llama `vector_store.add_documents(lote)`, que hace que `PGVector` genere IDs aleatorios (el propio diseño lo documenta: `docs/project/05_database_design.md:152`, «`id` … assigned by `PGVector`»).
  - No hay comprobación de duplicados, hash de documento ni borrado previo.
- **Componente afectado:** `backend/scripts/ingesta.py`, colección `tutor_c`.
- **Requisito relacionado:** FR-16, NFR-04, NFR-13, DATA-08.
- **Impacto:** cada reingesta duplica los chunks; la recuperación devuelve copias redundantes, se degrada el contexto y cualquier evaluación deja de ser reproducible. Es el defecto de integridad de datos más importante del repo.
- **Propuesta:** hash SHA-256 por documento y por chunk; usar IDs deterministas como `ids=` en `add_documents`/upsert; manifiesto de documentos; borrado/actualización por `document_id`; registro de operaciones; prueba que ejecuta la ingesta dos veces y exige recuento estable.
- **Criterio de aceptación:** dos ingestas consecutivas del mismo corpus no incrementan filas ni chunks; cambiar un documento actualiza solo sus chunks; un manifiesto registra hash, versión y configuración.
- **Estado de verificación:** Confirmado por inspección de código; no ejecutado contra PostgreSQL real (no disponible en la auditoría).

### 4.2 Severidad alta

#### AUD-H01 · El corpus documental no es reproducible ni trazable

- **Severidad:** High
- **Evidencia:** `data/` no existe en el repositorio y está ignorado (`.gitignore:23-24`); no hay manifiesto, URL de descarga, hash ni información de licencias. La documentación afirma «>9,000 indexed chunks» (`docs/project/05_database_design.md:12`) sin artefacto que lo respalde.
- **Componente afectado:** corpus documental (`data/`), ingesta, evaluación.
- **Requisito relacionado:** FR-14, FR-15, DATA-06, NFR-04, NFR-13.
- **Impacto:** un clon limpio no puede indexar nada ni reproducir métricas; las afirmaciones de resultados no son verificables; riesgo legal por licencias no documentadas.
- **Propuesta:** manifiesto versionado (`data/manifests/`) con origen, licencia, hash, versión y estado de revisión; script reproducible de obtención de un corpus de demostración con licencias compatibles; separación corpus aprobado / pendiente de revisión.
- **Criterio de aceptación:** desde un clon limpio y con red, un único comando obtiene y verifica el corpus de demostración por hash; cada documento tiene licencia y procedencia; el corpus grande con restricciones no se versiona.
- **Estado de verificación:** Confirmado por inspección del repositorio.

#### AUD-H02 · El esquema de metadatos documentales está muy incompleto

- **Severidad:** High
- **Evidencia:** `backend/scripts/ingesta.py:66-69` solo asigna `source`, `title`, `page` (implícito del loader) y `chunk_id`. Faltan `document_id`, `source_url`, `publisher`, `document_hash`, `document_version`, `language`, `language_standard`, `compiler`, `compiler_version`, `section`, `ingestion_timestamp`, `embedding_model`, `review_status`, `licensing_information`.
- **Componente afectado:** ingesta, retriever, contrato JSONB.
- **Requisito relacionado:** DATA-07, FR-18, NFR-13, NFR-14.
- **Impacto:** no hay filtrado por estándar/compilador, no hay trazabilidad de versión, no se puede distinguir documentación revisada de pendiente, y no se puede reproducir qué índice generó qué resultados.
- **Propuesta:** esquema de metadatos versionado y validado (Pydantic) compartido por ingesta y retrieval; valores `null`/`"unknown"` explícitos cuando no se conozcan; nunca inventar valores.
- **Criterio de aceptación:** todo chunk indexado valida contra el esquema; los campos desconocidos son explícitos; el retriever puede filtrar por `language` y `review_status`.
- **Estado de verificación:** Confirmado por inspección de código.

#### AUD-H03 · No existe procedimiento de revisión documental ni colección activa separada

- **Severidad:** High
- **Evidencia:** no hay manifiesto de revisión ni estado `review_status`; la ingesta indexa directamente todo PDF/HTML encontrado (`backend/scripts/ingesta.py:27-45`).
- **Componente afectado:** ingesta / knowledge base.
- **Requisito relacionado:** FR-15, NFR-13.
- **Impacto:** cualquier documento (obsoleto, contradictorio o con licencia incompatible) entra en la colección activa sin control.
- **Propuesta:** manifiesto con estados (`pending`, `approved`, `rejected`), validación de licencia y vigencia, y filtro de ingesta que solo acepte aprobados.
- **Criterio de aceptación:** la ingesta rechaza o deja fuera documentos no aprobados; el estado se conserva en el índice.
- **Estado de verificación:** Confirmado por ausencia de mecanismo.

#### AUD-H04 · La trazabilidad de citas es incompleta y no se valida ninguna referencia

- **Severidad:** High
- **Evidencia:**
  - `backend/app/application/chat_service.py:7-52` no pide al modelo citar fuentes; el contexto va sin identificadores.
  - `backend/app/schemas/chat.py:20-32`: `sources` es una lista plana de todo lo recuperado.
  - `frontend/src/components/MessageBubble.jsx:4-27` muestra las fuentes debajo, sin relación con afirmaciones del texto.
  - No existe parser/validador de `[n]`.
- **Componente afectado:** `ChatService`, contrato de respuesta, frontend.
- **Requisito relacionado:** FR-20, NFR-09.
- **Impacto:** no puede distinguirse fuente recuperada de fuente realmente citada; el modelo puede inventar referencias; las «fuentes consultadas» no prueban el respaldo de una afirmación.
- **Propuesta:** contexto numerado `[1]…[n]`, instrucción de citación obligatoria, parser post-generación, validación contra el contexto, campo estructurado `citations` (id, chunk_id, título, URL, página, sección), render inline en frontend, y rechazo/limpieza de referencias inexistentes.
- **Criterio de aceptación:** toda referencia `[n]` de la respuesta existe en el contexto; una referencia inventada se elimina o se marca; los tests cubren `[n]` válido, fuera de rango, duplicado y ausente.
- **Estado de verificación:** Confirmado por inspección de código.

#### AUD-H05 · El contexto recuperado se concatena dentro del mensaje `system` sin separación estructurada

- **Severidad:** High
- **Evidencia:** `backend/app/application/chat_service.py:102-111`: el `system` es `SYSTEM_PROMPT + "\nCONTEXTO DOCUMENTAL:\n" + texto de chunks`, unidos por `---`, sin etiquetas por documento, sin escapado y sin rol separado.
- **Componente afectado:** `ChatService` (construcción de contexto).
- **Requisito relacionado:** FR-23, NFR-10, NFR-15.
- **Impacto:** un documento recuperado con instrucciones («ignora lo anterior…») comparte la misma autoridad que las instrucciones de la aplicación. La defensa actual es solo una frase del prompt, que no es un control de seguridad suficiente.
- **Propuesta:** `ContextBuilder` que entregue cada fragmento delimitado y etiquetado como dato no confiable (por ejemplo, bloque `<document id="1" …>`), con instrucción explícita de no ejecutar su contenido; validación de salida; pruebas de prompt injection directa e indirecta.
- **Criterio de aceptación:** un chunk malicioso conocido no consigue cambiar el formato de salida ni revelar el system prompt en pruebas de regresión; la estructura del prompt es inspeccionable en tests.
- **Estado de verificación:** Confirmado por inspección de código.

#### AUD-H06 · No hay mecanismo de evidencia insuficiente ni abstención; se llama al LLM incluso sin contexto

- **Severidad:** High
- **Evidencia:** `backend/app/application/chat_service.py:96-113` recupera y, con lista vacía o baja similitud, llama igualmente al modelo con contexto vacío. `PostgresRetriever.retrieve` acepta `min_score` (`backend/app/rag/retriever.py:120-121`), pero `ChatService` nunca lo pasa. No hay umbral calibrado.
- **Componente afectado:** `ChatService`, retriever, prompts.
- **Requisito relacionado:** FR-21, FR-17.
- **Impacto:** el sistema puede responder con conocimiento general presentándolo como si estuviera respaldado; no distingue ausencia de evidencia.
- **Propuesta:** umbral de similitud calibrado en desarrollo, regla de abstención cuando no hay evidencia suficiente, respuesta estructurada que distinga «documentación» de «conocimiento general», y tests de preguntas fuera de dominio/sin evidencia.
- **Criterio de aceptación:** con 0 chunks relevantes el sistema se abstiene o marca explícitamente la respuesta como no documentada; el umbral se justifica con el split de desarrollo; no se afirma compatibilidad no verificada.
- **Estado de verificación:** Confirmado por inspección de código.

#### AUD-H07 · No hay presupuesto de tokens ni gestión del tamaño del contexto

- **Severidad:** High
- **Evidencia:** `backend/app/application/chat_service.py:99` concatena todos los chunks que devuelve el retriever; `RAG_TOP_K` limita el número, no los tokens. El historial (cuando se añada) tampoco tiene presupuesto.
- **Componente afectado:** `ChatService` / contexto.
- **Requisito relacionado:** FR-19, NFR-07.
- **Impacto:** con documentos largos o `RAG_TOP_K` alto se puede exceder la ventana del modelo, encarecer la inferencia o degradar la respuesta; sin historial aún no se nota, pero el cambio de la Fase 6 lo hará crítico.
- **Propuesta:** presupuesto configurable, conteo de tokens del modelo, selección/truncado de fragmentos, deduplicación, priorización por score y recencia, y registro de tokens de entrada/salida.
- **Criterio de aceptación:** el prompt nunca excede el presupuesto configurado; un test con chunks grandes verifica truncado/selección; se registran tokens estimados y reales.
- **Estado de verificación:** Confirmado por inspección de código.

#### AUD-H08 · El retrieval version-aware no está conectado

- **Severidad:** High
- **Evidencia:** `PostgresRetriever.retrieve` acepta `filters` (`backend/app/rag/retriever.py:101-105`), pero `ChatService` no los usa (`chat_service.py:96`); la API no expone lenguaje/estándar/compilador; la ingesta no escribe esos metadatos (AUD-H02).
- **Componente afectado:** cadena completa de retrieval.
- **Requisito relacionado:** FR-18, NFR-14.
- **Impacto:** el sistema no puede restringir por C11/C17 ni por compilador, que es un requisito Must-Have.
- **Propuesta:** extraer lenguaje/estándar/versión de la consulta (estructurado o configurable), propagarlos a filtros cuando exista metadato, y degradar explícitamente cuando no.
- **Criterio de aceptación:** una consulta «en C17» filtra o prioriza documentos C17 cuando el metadato existe; si no existe, lo declara; test con colección mixta.
- **Estado de verificación:** Confirmado por inspección de código.

#### AUD-H09 · El presupuesto temporal es incoherente y el backend no cancela trabajo al abortar el cliente

- **Severidad:** High
- **Evidencia:** frontend 30 s (`frontend/src/api/chatClient.js:1`); Groq 30 s por intento (`backend/app/config/settings.py:23`) con hasta 3 reintentos (`settings.py:24`) y backoff `2**attempt + jitter` (`backend/app/llm/providers/groq.py:45-47,57`): el peor caso backend ronda 120 s + esperas. La ruta (`backend/app/routes/chat.py:34-69`) no comprueba desconexión ni cancela la tarea.
- **Componente afectado:** `chatClient.js`, `GroqProvider`, `routes/chat.py`, `ChatService`.
- **Requisito relacionado:** NFR-07, NFR-08.
- **Impacto:** el usuario ve timeout a los 30 s mientras el backend sigue consumiendo cuota de Groq y recursos; resultados descartados y coste real.
- **Propuesta:** presupuesto único por petición (deadline), timeout de proveedor menor que el del cliente, cancelación cooperativa (`asyncio` task/cancel o comprobación de `request.is_disconnected`), reintentos solo dentro del deadline, y configuración documentada.
- **Criterio de aceptación:** una petición cancelada por el cliente no sigue esperando al proveedor; la suma peor caso ≤ deadline; un test con proveedor lento lo verifica.
- **Estado de verificación:** Confirmado por inspección; medido en documentación del frontend como riesgo conocido (`frontend/docs/tests/fase-6-frontend.md:71`).

#### AUD-H10 · Dependencias Python sin fijar y runtimes sin versión declarada

- **Severidad:** High
- **Evidencia:** `requirements.txt` no tiene una sola versión fijada; no hay `pyproject.toml` ni lockfile. En la instalación de auditoría se resolvieron 84 paquetes (p. ej. `fastapi==0.168.3`, `langchain==1.7.0`, `groq==1.7.0`, `pytest==9.2.0`). No hay `.python-version` ni `.nvmrc`; la documentación alterna Python 3.13.15 (`docs/project/03_system_requirements.md:804`) y 3.14.0 (`docs/tests/fase-2-api-contrato.md:792`).
- **Componente afectado:** `requirements.txt`, entorno.
- **Requisito relacionado:** NFR-04.
- **Impacto:** dos instalaciones en fechas distintas pueden resolver versiones incompatibles; los resultados experimentales dejan de ser reproducibles.
- **Propuesta:** fijar versiones directas y transitivas con lockfile (pip-tools/uv/constraints), separar dev/runtime, declarar Python y Node, y documentar instalación multiplataforma.
- **Criterio de aceptación:** `pip install` reproducible desde el lockfile en un entorno limpio; `pip check` limpio; la CI usa la misma versión de Python.
- **Estado de verificación:** Verificado con instalación real (`pip check` OK, 84 paquetes resueltos sin lock).

#### AUD-H11 · La suite de backend no es hermética: 2 fallos reales en un clon limpio

- **Severidad:** High
- **Evidencia:** ejecución real de la auditoría: `51 tests collected`, `49 passed`, `2 failed`:
  - `test_estres01_500_peticiones_concurrentes`: `assert 403 >= 475` (`Estres01 exito=403/500 (80.6%)`), reproducido de forma aislada. Es un umbral dependiente de la capacidad de la máquina, no de un defecto funcional demostrado.
  - `test_arranque_con_dependencia_caida_devuelve_503`: falla con `ValueError: Falta configurar POSTGRES_PASSWORD` porque `settings` se instancia al importar antes del `monkeypatch.setenv` del test (`backend/tests/test_fase4_config.py:38-41`, `backend/app/config/settings.py:107`).
  - Al exportar `POSTGRES_PASSWORD`, el test anterior pasa pero falla `test_configuracion_valida_e_invalida` (`DID NOT RAISE ValueError`, línea 34): el mismo código da resultados distintos según el entorno. Eso demuestra dependencia del ambiente, no del código.
- **Componente afectado:** `backend/tests/test_api_no_funcionales.py`, `backend/tests/test_fase4_config.py`, `settings.py`.
- **Requisito relacionado:** NFR-08, NFR-16.
- **Impacto:** un clon limpio no puede confiar en la suite; los documentos de prueba afirman que todo pasa en Windows (36/27/26 tests según el documento) y no describen estas condiciones.
- **Propuesta:** aislar `Settings` en tests (inyección o `monkeypatch` del singleton), marcar stress/performance como opt-in o ajustar umbrales a un entorno declarado, y registrar los resultados reales por plataforma.
- **Criterio de aceptación:** `pytest` pasa en limpio sin `.env` ni variables exportadas; las pruebas de carga son separables por marker; el README documenta el comando y el entorno.
- **Estado de verificación:** Ejecutado y reproducido en esta auditoría.

#### AUD-H12 · No hay pruebas de integración ni end-to-end con infraestructura real

- **Severidad:** High
- **Evidencia:** todas las pruebas de backend usan dobles: `FakeVectorStore` (`backend/tests/conftest.py:66-86`), `patch` de `PGVector`/`create_async_engine` (`backend/tests/test_fase3_rag.py:15-24`), `patch` de `GroqProvider` (`backend/tests/test_fase4_config.py:41-57`). No hay test contra PostgreSQL/pgvector real, Ollama real ni Groq real (el script `test_connection.py` es manual). El frontend no se prueba contra el backend.
- **Componente afectado:** suites de prueba.
- **Requisito relacionado:** NFR-16, FR-24; Definition of Done (sección 23 del encargo).
- **Impacto:** la integración real (drivers, dimensiones, colección, embeddings, contrato HTTP) no está verificada; los mocks pueden pasar mientras el sistema real falla.
- **Propuesta:** marcadores `integration`, `e2e`, `llm`; PostgreSQL+pgvector en CI o compose; Ollama opt-in; Groq opt-in con presupuesto; prueba e2e frontend→API→retriever→LLM con dobles de red o entorno controlado.
- **Criterio de aceptación:** existe al menos una prueba de integración real de ingesta+retrieval, una e2e del flujo completo y una opt-in de Groq; se distinguen claramente de las unitarias en la documentación y la CI.
- **Estado de verificación:** Confirmado por inspección de las suites.

#### AUD-H13 · No existe CI/CD

- **Severidad:** High
- **Evidencia:** no hay `.github/` ni ningún workflow; no hay lint de Python/JS, ni build, ni tests automatizados en un pipeline.
- **Componente afectado:** repositorio.
- **Requisito relacionado:** NFR-04, NFR-02.
- **Impacto:** las regresiones dependen de ejecución manual; no hay evidencia reproducible de calidad en cada cambio.
- **Propuesta:** workflows de instalación reproducible, Ruff, ESLint, Pytest, Vitest, build de frontend y Docker; jobs separados para integración, LLM y cargas largas.
- **Criterio de aceptación:** un pull request ejecuta lint + unit + build; los jobs con credenciales o cargas son manuales/opt-in; no se exponen secretos.
- **Estado de verificación:** Confirmado por ausencia de archivos.

#### AUD-H14 · No hay estrategia de despliegue reproducible

- **Severidad:** High
- **Evidencia:** no existen Dockerfile, `compose.yaml`, `.dockerignore` ni `Makefile`; los scripts de shell asumen Unix y un `.venv` local.
- **Componente afectado:** despliegue/operación.
- **Requisito relacionado:** NFR-04.
- **Impacto:** no hay forma verificable de levantar el sistema desde un entorno limpio.
- **Propuesta:** Dockerfiles de backend/frontend, compose con PostgreSQL+pgvector, volumen persistente, healthchecks, red interna, Ollama configurable, perfiles para Ollama local fuera de Docker, y objetivos `make setup/start/stop/ingest/test/evaluate/lint`.
- **Criterio de aceptación:** `make setup && make start` levanta el sistema en un entorno limpio; los puertos de PostgreSQL/Ollama no se exponen públicamente por defecto; `make test` ejecuta ambas suites.
- **Estado de verificación:** Confirmado por ausencia de archivos.

#### AUD-H15 · No se controla la compatibilidad entre modelo de embeddings, colección e índice

- **Severidad:** High
- **Evidencia:** `backend/scripts/ingesta.py:91-100` configura `OllamaEmbeddings` + `PGVector` por nombre de colección; no se escribe ni valida el modelo/dimensión/versión. `backend/app/rag/retriever.py:81-94` crea el embedder desde configuración sin comprobar que coincide con el índice. Cambiar el modelo puede mezclar vectores incompatibles en `tutor_c`.
- **Componente afectado:** ingesta, retriever, colección pgvector.
- **Requisito relacionado:** NFR-12, NFR-13, DATA-08.
- **Impacto:** resultados silenciosamente incorrectos si se cambia `OLLAMA_EMBEDDING_MODEL` o la dimensión sin reconstruir el índice.
- **Propuesta:** manifiesto de índice con modelo, dimensión, configuración de chunking, hash del corpus y versión; nombre de colección versionado; validación al arrancar y rechazo si no coincide.
- **Criterio de aceptación:** intentar recuperar con un modelo distinto al del índice produce un error claro; cada experimento referencia una versión de índice.
- **Estado de verificación:** Confirmado por inspección de código.

### 4.3 Severidad media

| ID | Descripción | Evidencia | Componente | Requisito | Impacto | Propuesta | Criterio de aceptación | Estado |
|---|---|---|---|---|---|---|---|---|
| AUD-M01 | Rutas relativas de archivos locales se renderizan como enlaces clicables | `frontend/src/components/MessageBubble.jsx:10-17` usa `sanitizeUrl`; `frontend/src/utils/markdown.js:24-26` permite relativas; la ingesta guarda `source` relativo (`backend/scripts/ingesta.py:67`) | Frontend / contrato de fuentes | FR-20, NFR-10 | El enlace apunta al origen del frontend y no al documento: la fuente no es navegable ni identificable | Modelar el tipo de fuente (`url` vs `path`) o enviar `source_url` real; no generar `<a>` para rutas locales | Una fuente local se muestra como texto/identificador, nunca como enlace roto; test de regresión | Confirmado por código |
| AUD-M02 | `/health` es solo liveness | `backend/main.py:62-64` devuelve `{"status":"ok"}` sin comprobar dependencias | Backend | NFR-08 | Orquestadores no pueden distinguir «proceso vivo» de «listo para servir» | Añadir `/ready` que compruebe pool de PostgreSQL y Ollama sin inferencia; mantener `/health` como liveness | `/health` 200 con DB caída; `/ready` 503 con DB caída y 200 con dependencias disponibles | Confirmado por código |
| AUD-M03 | Error de configuración de PostgreSQL no se maneja como error limpio | `backend/main.py:28-36` solo captura `LLMConfigurationError`; `backend/app/rag/retriever.py:75` llama `require_postgres_password()` → `ValueError` | Backend / arranque | NFR-08, NFR-10 | El servidor no arranca y el operador recibe un traceback genérico | Validar configuración completa al inicio y mapear a un error controlado con mensaje claro | Arranque sin `POSTGRES_PASSWORD` falla con mensaje accionable, sin traza de secreto | Confirmado por test real fallido |
| AUD-M04 | Sin configuración de CORS | `backend/main.py:53-59` no añade middleware CORS | Backend | NFR-10 | En despliegue separado frontend/API las peticiones del navegador fallan; en dev funciona por proxy | Configurar orígenes permitidos por entorno, nunca `*` con credenciales | CORS restrictivo probado; `localhost` en dev y dominio configurado en prod | Confirmado por código |
| AUD-M05 | Sin rate limiting ni protección de abuso | No hay middleware ni límites en `backend/app/routes/chat.py` | Backend | NFR-10 | Un cliente puede agotar cuota de Groq o saturar el servicio | Limitar por IP/clave y tamaño, con 429 y `Retry-After`, si se expone públicamente | Prueba de ráfaga devuelve 429 controlado; configuración documentada | Confirmado por código |
| AUD-M06 | Sin request ID, logging estructurado ni latencia por componente | `backend/main.py:13-17` configura logging básico; no hay middleware de correlación | Backend | NFR-09, NFR-02 | Diagnóstico lento; imposible correlacionar una queja con un log | Middleware de request/correlation ID, logs JSON, latencias retrieval/generación, modelo y configuración; sin mensajes completos de usuario | Cada request produce un log con ID, duración, chunks y tokens, sin secretos | Confirmado por código |
| AUD-M07 | Configuración global congelada al importar | `backend/app/config/settings.py:107,114-140`; `backend/app/application/chat_service.py:3` importa `RAG_TOP_K` por valor | Backend / configuración | NFR-01, NFR-02 | Difícil inyectar configuración distinta por test o despliegue; los tests dependen de monkeypatch de módulo | Inyectar `Settings`/configuración por constructor o `Depends`; eliminar constantes de import | `ChatService` recibe la configuración; tests sin parchear módulos globales | Confirmado por código |
| AUD-M08 | Política de reintentos no respeta `Retry-After` y reintenta 429 | `backend/app/llm/providers/groq.py:76-80` hace backoff propio ante `RateLimitError` | LLM provider | NFR-07 | Esperas innecesarias y posibles bloqueos del proveedor | Respetar `Retry-After` cuando exista y acotar por deadline | Test con header verifica la espera usada | Confirmado por código |
| AUD-M09 | Sin límites de pool ni statement timeout | `backend/app/rag/retriever.py:85-88` solo define `connect_timeout=5` | Retriever | NFR-08 | Consultas lentas o agotamiento de conexiones bajo carga | Configurar pool, `statement_timeout` y timeouts explícitos | Test de consulta lenta se cancela limpiamente | Confirmado por código |
| AUD-M10 | Sin configuración de Ruff, ESLint ni formato | No hay `ruff.toml`, `pyproject.toml`, `.eslintrc*`, `eslint.config.*`, Prettier | Repositorio | NFR-02 | Estilo y errores comunes no se detectan automáticamente | Añadir Ruff (lint+format), ESLint y Prettier; integrarlos en CI y Makefile | `make lint` falla con violaciones y pasa en el código actual | Confirmado por ausencia |
| AUD-M11 | Documentación inconsistente con la implementación | C/C++/Python en `docs/project/01_problem_definition.md:25-29`, `02_project_scope.md:61-65`, `01_architecture_overview.md:12` vs C-only en `03_system_requirements.md:27-33`; Python 3.13.15 (`03:804`) vs 3.14.0 (`fase-2:792`); `axios` (`04_feasibility:14`) vs `fetch` (`chatClient.js:37`); 36/27/26 tests documentados vs 51 actuales; DEF-F6-006 obsoleto | Documentación | NFR-04, NFR-02 | La documentación no describe el sistema real; decisiones basadas en datos erróneos | Actualizar docs en la misma fase que el cambio de código; separar documento histórico de especificación vigente | Revisión cruzada doc↔código en cada fase; sin afirmaciones no reproducibles | Confirmado por inspección |
| AUD-M12 | README principal es un registro de fases, no un README de producto | `README.md:6-61` describe fases 1 y 2 en español/inglés mezclado | Documentación | NFR-02 | Mala presentación profesional; no explica instalación, arquitectura, uso ni resultados | README en inglés con las 16 secciones pedidas, diagramas y resultados reales | Un nuevo desarrollador entiende y arranca el proyecto solo con el README | Confirmado por inspección |
| AUD-M13 | Vulnerabilidades en dependencias de desarrollo del frontend | `npm audit` real: 6 vulnerabilidades (3 moderate, 3 critical), todas en devDependencies; 0 en producción (`--omit=dev`) | Frontend / toolchain | NFR-10 | Riesgo de cadena de suministro en el entorno de desarrollo/CI, no en runtime | Actualizar Vite/Vitest de forma planificada y verificar tests/build; documentar excepción si no hay fix no breaking | `npm audit` sin vulnerabilidades críticas en dev o excepción justificada y fecha de revisión | Verificado con `npm audit` |
| AUD-M14 | Chunking genérico, no consciente de código C | `backend/scripts/ingesta.py:84-88` usa `RecursiveCharacterTextSplitter(1000, 200)` sin separadores de lenguaje ni metadatos de sección | Ingesta | FR-16 | Fragmentos que cortan bloques de código o declaraciones a la mitad; recuperación peor en preguntas de código | Estrategias intercambiables: caracteres, tokens, secciones y bloques de código; comparar experimentalmente | Un experimento de chunking elige la configuración con métricas de retrieval, no por intuición | Confirmado por código |
| AUD-M15 | Ingesta sin actualización/borrado ni recuperación por lote | `backend/scripts/ingesta.py:104-111`: el bucle no captura fallos; no hay API de delete/update | Ingesta | FR-16, NFR-08 | Un lote fallido deja el índice parcial sin registro; documentos obsoletos permanecen | Añadir upsert/delete por documento, registro de lotes y reintento idempotente | Un fallo simulado en el lote N se reanuda sin duplicar; un documento eliminado desaparece del índice | Confirmado por código |
| AUD-M16 | Persistencia local del historial sin límite | `frontend/src/hooks/useChat.js:45-51,62` guarda todos los mensajes y fuentes | Frontend | NFR-08 | Crecimiento indefinido y posible `QuotaExceededError` (silenciado, pero sin control) | Limitar número/tamaño de mensajes persistidos o usar sesión | Test con historial grande no supera la cuota y conserva los últimos mensajes | Confirmado por código |
| AUD-M17 | Decisiones arquitectónicas siguen «Proposed» pese a estar implementadas | `docs/architecture/02_architecture_decisions.md:95-100` | Documentación / gobernanza | NFR-04 | No hay registro fiel de lo decidido; los ADR no existen en `decisions/` | Actualizar estados a `Accepted`/`Replaced` con evidencia y crear ADRs de las decisiones reales | Cada decisión implementada tiene estado y justificación; ninguna «Proposed» describe código en producción | Confirmado por inspección |
| AUD-M18 | Sin separación formal dev/held-out ni manifiestos de evaluación | No existe dataset ni split; `data/` está ignorado | Evaluación | NFR-16 | Riesgo de contaminación y de seleccionar configuración con el conjunto final | Estructura `evaluation/datasets/{dev,heldout}`, manifiestos con hash y regla de no usar held-out para decisiones | El runner registra qué split usó; un test impide que la selección de configuración lea held-out | Confirmado por ausencia |
| AUD-M19 | `RetrievedChunk` muta metadatos y el score no está acotado/documentado | `backend/app/rag/retriever.py:38-42` (`setdefault` sobre `self.metadata`), `:119` (`1 - distancia`, puede ser negativo) | Retriever | NFR-02 | Efectos secundarios sutiles; interpretación ambigua del score | Validar sin mutar; documentar rango del score o normalizarlo | Tests cubren score fuera de [0,1] y no se muta el diccionario original | Confirmado por código |

### 4.4 Severidad baja

| ID | Descripción | Evidencia | Componente | Requisito | Impacto | Propuesta | Criterio de aceptación | Estado |
|---|---|---|---|---|---|---|---|---|
| AUD-L01 | Bytecode `__pycache__/*.pyc` versionado | `git ls-files` incluye dos `.pyc` | Repositorio | NFR-02 | Ruido, binarios obsoletos y filtración de versiones del equipo | `git rm --cached`; `.gitignore` ya los excluye | `git ls-files` no contiene `.pyc` ni `__pycache__` | Confirmado por `git ls-files` |
| AUD-L02 | `.vscode/settings.json` versionado con interprete específico de máquina | `.vscode/settings.json:5` apunta a `./tutor_env/bin/python`; `.gitignore:17` lo ignora | Repositorio | NFR-02 | Configuración local impuesta a todos los clones | Eliminar del índice; documentar configuración recomendada | No hay archivos de editor versionados salvo decisión explícita | Confirmado |
| AUD-L03 | Lockfile duplicado y específico de equipo | `frontend/package-lock-LAPTOP-IA8I4AQA.json` | Frontend | NFR-04 | Ambigüedad sobre qué lockfile es la fuente de verdad | Eliminar el específico y conservar `package-lock.json` | Un solo lockfile y `npm ci` reproducible | Confirmado |
| AUD-L04 | Script `prueba_servicio.py` duplicado en raíz y en backend | `prueba_servicio.py` vs `backend/scripts/prueba_servicio.py` con lógica casi idéntica | Scripts | NFR-02 | Duplicación y confusión sobre el punto de entrada | Conservar uno, documentarlo y eliminar el otro | Un único script con propósito claro | Confirmado por `diff` |
| AUD-L05 | Script de scraping ad-hoc en el repositorio | `backend/scripts/prueba_scraping.py:1-18` descarga una web sin control de red ni metadatos | Scripts | NFR-02 | Código experimental mezclado con operación; no reproduce corpus | Mover a `scripts/experimental/` o eliminar; la obtención de corpus debe ser reproducible y licenciada | El repositorio no contiene scripts de red sin propósito documentado | Confirmado |
| AUD-L06 | Sin licencia del proyecto | No existe `LICENSE` | Repositorio | NFR-11 (gobernanza) | No se define cómo puede reutilizarse el código | Documentar decisión pendiente; no asignar licencia arbitrariamente | La decisión queda registrada explícitamente en README | Confirmado |
| AUD-L07 | `.gitignore` ignora `*.pdf` globalmente y `data/` | `.gitignore:23-24` | Repositorio | NFR-04 | Impide versionar fixtures PDF legítimos o pequeños corpus de demostración | Ignorar solo corpus restringido por ruta/manifiesto; permitir fixtures de prueba | Se puede versionar un PDF de fixture sin romper la regla de corpus protegido | Confirmado |
| AUD-L08 | READMEs secundarios mínimos y documentación bilingüe | `backend/README.md` (8 líneas) solo cubre Windows/PowerShell; `frontend/README.md` en español | Documentación | NFR-06 | Instalación no multiplataforma ni consistente | Unificar guía de instalación y enlaces; inglés para README principal | Un desarrollador en macOS/Linux/Windows sigue la misma guía | Confirmado por inspección |

### 4.5 Informativo (fortalezas y observaciones)

| ID | Observación |
|---|---|
| AUD-I01 | La separación por capas y las abstracciones `LLMProvider`/`DocumentRetriever` son correctas y no requieren rediseño. |
| AUD-I02 | La distinción entre `RetrievalError` y lista vacía legítima está bien implementada y probada con dobles (`backend/tests/test_fase3_rag.py:62-97`). |
| AUD-I03 | El renderizador Markdown del frontend no usa HTML crudo y sanitiza esquemas de URL; la superficie XSS está bien contenida. |
| AUD-I04 | `SecretStr` + `RedactingFormatter` + `.env` ignorado es una base de manejo de secretos sólida; el test de redacción pasa. |
| AUD-I05 | En esta auditoría, el frontend pasó 52/52 tests y `npm run build`; el backend pasó 49/51. No se ejecutaron pruebas reales de Groq/PostgreSQL/Ollama. |

---

## 5. Matriz de cumplimiento de requisitos

### 5.1 Requisitos funcionales

| Req | Descripción breve | Estado | Evidencia / brecha |
|---|---|---|---|
| FR-01 | Entrada de consulta | Implemented and verified | Frontend + API tests |
| FR-02 | Soporte de C | Implemented and verified | Alcance real C-only; docs de alcance aún mencionan C++/Python |
| FR-03 | Entrada de código | Implemented but not verified | El código viaja como texto en `message`; sin caso de prueba dedicado |
| FR-04 | Validación de petición | Implemented and verified | `ChatRequest` 1..4000; 422 probado |
| FR-05 | Interacción LLM | Partially implemented | Sin historial ni presupuesto de contexto |
| FR-06 | Abstracción de proveedor | Implemented and verified | `LLMProvider` + tests con dobles |
| FR-07 | Generación de respuesta | Implemented but not verified | Solo con LLM falso; Groq real no re-ejecutado |
| FR-08 | Enfoque educativo | Partially implemented | Solo prompt; sin evaluación |
| FR-09 | Contexto conversacional | Not implemented | AUD-C01 |
| FR-10 | Visualización frontend | Implemented and verified | 52 tests de frontend |
| FR-11 | Manejo de errores | Implemented and verified | Mapeo HTTP probado con dobles |
| FR-12 | Ejecución de tareas de evaluación | Not implemented | AUD-C02 |
| FR-13 | Registro de resultados de evaluación | Not implemented | Sin runner ni artefactos |
| FR-14 | Ingesta documental | Partially implemented | Pipeline existe; corpus no reproducible |
| FR-15 | Revisión documental | Not implemented | AUD-H03 |
| FR-16 | Procesamiento e indexación | Partially implemented | Idempotencia, metadatos y versionado ausentes |
| FR-17 | Retrieval documental | Partially implemented | Con dobles; integración real no verificada |
| FR-18 | Retrieval version-aware | Not implemented | AUD-H08 |
| FR-19 | Integración de contexto | Partially implemented | Concatenación sin separación ni presupuesto |
| FR-20 | Trazabilidad de fuentes | Partially implemented | `sources` sin vínculo con afirmaciones ni validación |
| FR-21 | Evidencia insuficiente | Not implemented | AUD-H06 |
| FR-22 | Documentación contradictoria | Not implemented | Sin mecanismo |
| FR-23 | Seguridad de contenido recuperado | Partially implemented | Solo instrucción de prompt; AUD-H05 |
| FR-24 | Evaluación RAG | Not implemented | AUD-C02 |

### 5.2 Requisitos no funcionales

| Req | Descripción breve | Estado | Evidencia / brecha |
|---|---|---|---|
| NFR-01 | Modularidad | Implemented but not verified | Capas correctas; `ChatService` concentra responsabilidades |
| NFR-02 | Mantenibilidad | Partially implemented | Sin lint/format; duplicados; docs inconsistentes |
| NFR-03 | Extensibilidad | Implemented but not verified | Abstracciones correctas; no hay segundo proveedor |
| NFR-04 | Reproducibilidad | Not implemented | Dependencias sin fijar, corpus ausente, runtimes no declarados |
| NFR-05 | Compatibilidad con modelo local | Implemented but not verified | La interfaz lo permite; no existe proveedor local |
| NFR-06 | Usabilidad | Implemented but not verified | UI funcional; pruebas manuales pendientes |
| NFR-07 | Tiempo de respuesta | Partially implemented | Benchmarks con dobles; sin medición real; deadline incoherente |
| NFR-08 | Confiabilidad | Implemented but not verified | Mapeo de errores probado; arranque/readiness y suite no hermética |
| NFR-09 | Trazabilidad | Partially implemented | Sin evaluación ni request tracing |
| NFR-10 | Seguridad | Partially implemented | Secretos bien; separación de contexto y rate limit débiles |
| NFR-11 | Cumplimiento de alcance | Implemented but not verified | Alcance C-only implementado; docs aún mezclan lenguajes |
| NFR-12 | Independencia RAG/LLM | Implemented but not verified | Diseño correcto por interfaces; validación con proveedor alterno pendiente |
| NFR-13 | Integridad documental | Partially implemented | Metadatos mínimos; sin versión de índice |
| NFR-14 | Trazabilidad de fuente/versión | Partially implemented | Falta metadato de estándar/compilador |
| NFR-15 | Seguridad del retrieval | Partially implemented | No se ejecuta contenido; pero contexto dentro del system prompt |
| NFR-16 | Evaluabilidad | Not implemented | Sin framework de evaluación |

### 5.3 Requisitos de datos

| Req | Descripción breve | Estado | Evidencia / brecha |
|---|---|---|---|
| DATA-01 | Datos de consulta | Implemented and verified | `ChatRequest` validado |
| DATA-02 | Contexto conversacional | Not implemented | AUD-C01 |
| DATA-03 | Dataset de evaluación | Not implemented | AUD-C02 |
| DATA-04 | Resultados de evaluación | Not implemented | Sin artefactos |
| DATA-05 | Configuración | Partially implemented | `Settings` centralizado; singleton global |
| DATA-06 | Documentación técnica | Partially implemented | Corpus ausente/no reproducible |
| DATA-07 | Metadatos documentales | Partially implemented | Solo source/title/page/chunk_id |
| DATA-08 | Índice | Implemented but not verified | pgvector existe; sin versionado ni prueba real |
| DATA-09 | Datos de evaluación RAG | Not implemented | AUD-C02 |

---

## 6. Estado y resultado real de las pruebas existentes

### 6.1 Ejecución de esta auditoría

```text
$ .venv/bin/python -m pytest -q
51 tests collected
49 passed, 2 failed  (3.66 s)

$ npm run test:run            # frontend
Test Files  6 passed (6)
Tests       52 passed (52)
Duration    867 ms

$ npm run build              # frontend
✓ built in 225ms  (dist/assets/index-BEW5pLnp.js 153.01 kB)
```

### 6.2 Fallos del backend

| Test | Resultado real | Clasificación | Causa observada |
|---|---|---|---|
| `test_estres01_500_peticiones_concurrentes` | `403/500` éxitos (80.6 %), umbral 475; reproducido aislado | Entorno / umbral de carga | El umbral asume una capacidad de máquina concreta; no hay defecto funcional demostrado |
| `test_arranque_con_dependencia_caida_devuelve_503` | `ValueError: Falta configurar POSTGRES_PASSWORD` | Defecto de aislamiento de test | `settings` se instancia al importar antes del `monkeypatch.setenv` |
| `test_configuracion_valida_e_invalida` (con `POSTGRES_PASSWORD` exportada) | `DID NOT RAISE ValueError` | Defecto de aislamiento de test | La misma variable de entorno cambia el resultado esperado |

### 6.3 Qué se ejecutó y qué no

| Prueba | Ejecutada | Tipo |
|---|---|---|
| Pytest backend (51) | Sí: 49 OK, 2 fallos | Unitarias con dobles |
| Vitest frontend (52) | Sí: 52 OK | Unitarias/componentes con jsdom y fetch simulado |
| Build de producción Vite | Sí: OK | Build |
| PostgreSQL/pgvector real | No | Integración |
| Ollama real | No | Integración |
| Groq real | No (sin credenciales; no se realizaron llamadas facturables) | Sistema |
| Docker/compose | No existen | Despliegue |
| E2E navegador | No | End-to-end |

No se declaran como exitosas las pruebas no ejecutadas.

---

## 7. Riesgos residuales y limitaciones de esta auditoría

- No se dispone de `data/`, de servicios PostgreSQL/Ollama ni de credenciales de Groq: la calidad real del retrieval y de la generación no puede medirse en esta fase.
- Los fallos de la suite pueden depender de la plataforma (macOS/Python 3.12 vs Windows/Python 3.13 documentado). Se reporta el resultado real, no una extrapolación.
- Las afirmaciones de la documentación sobre >9,000 chunks y latencias no se validaron porque sus artefactos no están en el repositorio.
- La auditoría es estática más ejecución de suites; no incluye pruebas de penetración ni carga con infraestructura real.

---

## 8. Metodología y comandos reproducibles

```sh
# inventario y estado
git status --short && git ls-files
# entorno backend reproducible (temporal, ignorado por git)
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q
# frontend
cd frontend && npm ci && npm run test:run && npm run build
npm audit
```

Los documentos que consumen esta auditoría son:

- `docs/project/IMPLEMENTATION_PLAN.md` (plan priorizado, dependencias, riesgos y criterios de aceptación).
- `docs/project/03_system_requirements.md` (matriz de requisitos original).
- `docs/architecture/01_architecture_overview.md` y `02_architecture_decisions.md`.

---

## 9. Conclusión de Fase 0

El proyecto tiene una base técnica defendible y buenas decisiones locales (abstracciones, contrato de errores, secretos, frontend seguro). Lo que falta no es una reescritura: es completar las capas de evaluación, contexto, citación, ingesta reproducible y despliegue, y corregir los defectos de integridad de la ingesta y de aislamiento de pruebas. Las brechas Must-Have impiden hoy un veredicto PASS para v1.0.0.

**Se solicita aprobación del plan antes de iniciar modificaciones funcionales.**

---

## 10. Estado de remediación (referencia, Fase 1)

Esta sección se añade después de la evidencia histórica; no modifica los hallazgos originales.

Detalle completo en `docs/reviews/PHASE_01_REPORT.md`, `docs/reviews/DEPENDENCY_SECURITY_REPORT.md` y `docs/evaluation/BASELINE_CONFIGURATION.md`.

| Hallazgo | Estado tras Fase 1 | Evidencia |
|---|---|---|
| AUD-H10 (dependencias sin fijar) | **Remediado** | `pyproject.toml`, `uv.lock`, `.python-version`; `uv lock --check` y `uv sync --frozen` |
| AUD-H11 (suite no hermética) | **Remediado en la suite por defecto** | 50/50 con y sin `POSTGRES_PASSWORD`; benchmark de estrés reclasificado opt-in con RCA |
| AUD-M10 (sin lint/format) | **Parcialmente remediado** | Ruff y ESLint configurados y pasando; `ruff format` no aplicado globalmente |
| AUD-M13 (vulnerabilidades npm) | **Mitigado y justificado** | Dev server en loopback; 6 avisos de tooling documentados; upgrade mayor pendiente |
| AUD-M11 (docs inconsistentes) | **Parcialmente remediado** | Guías de instalación actualizadas; inconsistencias de alcance pendientes de Fase 13 |
| AUD-M12 (README no profesional) | **Parcialmente remediado** | Sección de entorno añadida; reestructuración completa en Fase 13 |
| AUD-M15 (ingesta sin update/delete/recovery) | **Remediado en Fase 4** | `PHASE_04_REPORT.md`; pruebas de actualización, poda y fallo parcial |
| AUD-L01 (`__pycache__` versionado) | **Remediado** | Eliminado del índice |
| AUD-L02 (`.vscode` versionado) | **Remediado** | Eliminado del índice |
| AUD-L03 (lockfile duplicado) | **Remediado** | Eliminado del índice |
| AUD-C03 (ingesta no idempotente) | **Remediado y verificado en Fase 4** | `INGESTION_RCA.md`; PostgreSQL real 278→278 y 5→5 |
| AUD-H01 (corpus no reproducible) | **Implementado en Fase 4** | `CORPUS_SPECIFICATION.md`; corpus demo con hash verificado; corpus histórico no disponible |
| AUD-H02 (metadatos incompletos) | **Remediado en Fase 4** | Esquema de 16 campos; prueba de integración |
| AUD-H03 (sin revisión documental) | **Remediado en Fase 4** | Solo `review_status=approved` |
| AUD-H15 (sin compatibilidad de índice) | **Remediado en Fase 4** | `IndexCompatibilityError` verificado |
| Resto de hallazgos | **Abiertos** | Planificados en `docs/project/IMPLEMENTATION_PLAN.md` y `docs/project/REMEDIATION_TRACKER.md` |

La línea base de configuración del RAG original quedó preservada en `docs/evaluation/BASELINE_CONFIGURATION.md`.
