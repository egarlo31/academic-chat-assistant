# Remediation Tracker

- **Actualizado:** 2026-12-21 (cierre integral F3.2-F14)
- **Fuentes:** `docs/reviews/INITIAL_AUDIT.md`, `docs/reviews/PHASE_01_REPORT.md`, `docs/reviews/PHASE_04_REPORT.md`, `docs/reviews/INGESTION_RCA.md`, `docs/reviews/DEPENDENCY_SECURITY_REPORT.md`
- **Regla:** un ticket solo pasa a `VERIFIED`/`CLOSED` con evidencia ejecutada o verificable enlazada.

## Estados

| Estado | Significado |
|---|---|
| OPEN | Reconocido, sin trabajo iniciado o pendiente |
| IN PROGRESS | Trabajo iniciado con evidencia parcial |
| BLOCKED | Requiere una decisión, autorización, servicio o dato no disponible |
| IMPLEMENTED | Implementado, pendiente de verificación completa |
| VERIFIED | Verificado con evidencia |
| DEFERRED | Aplazado con justificación registrada |
| CLOSED | Cerrado (incluye observaciones sin acción) |

## Resumen por estado

| Estado | Tickets |
|---|---:|
| OPEN | 23 |
| IN PROGRESS | 5 |
| BLOCKED | 4 |
| IMPLEMENTED | 8 |
| VERIFIED | 29 |
| DEFERRED | 2 |
| CLOSED | 6 |
| **Total** | **77** |

Los 77 tickets agrupan los 50 hallazgos de `INITIAL_AUDIT.md`, 9 residuales de `PHASE_01_REPORT.md`, 8 hallazgos de la Fase 4, 6 de la Fase 2 y 4 de las Fases 3/3.1.

---

## 1. Hallazgos críticos y altos

| Ticket | Finding | Descripción | Sev | Pri | Root cause | Componentes | Criterio de aceptación | Fase | Depende de | Estado | Evidencia |
|---|---|---|---|---|---|---|---|---|---|---|---|
| REM-001 | AUD-C01 | Contexto conversacional ausente | Critical | P0 | Contrato solo `message`; el servicio no recibe historial | `schemas/chat.py`, `chat_service.py`, `useChat.js` | Segundo turno resuelve la referencia; historial inválido 422; presupuesto de tokens | F6 | REM-010 | VERIFIED | F6: history opcional + reformulación; tests unitarios + E2E real (historial ancla malloc→free) |
| REM-002 | AUD-C02 | Sin framework ni dataset de evaluación | Critical | P0 | No existe capa de evaluación en el código | Proyecto | Runner A/B/C genera artefactos reales; dev/held-out separados | F2 | REM-004, REM-003 | OPEN | — |
| REM-003 | AUD-C03 | Ingesta no idempotente | Critical | P0 | Sin IDs explícitos; `chunk_id` solo metadato; PK global | `ingesta.py`, `PGVector` | Dos ingestas no crecen; actualización elimina obsoletos | F4 | F1 | VERIFIED | `PHASE_04_REPORT.md`; `INGESTION_RCA.md`; integración 5 passed |
| REM-004 | AUD-H01 | Corpus no reproducible | High | P0 | `data/` ausente; sin manifiesto ni licencias | Corpus, ingesta | Clon limpio obtiene corpus demo verificado por hash; licencias documentadas | F4/F2 | F1 | VERIFIED | `CORPUS_SPECIFICATION.md`, `CORPUS_COVERAGE.md`; 10 documentos verificados por SHA-256; corpus histórico en REM-061 |
| REM-005 | AUD-H02 | Metadatos documentales incompletos | High | P0 | Esquema mínimo heredado | Ingesta, retriever | `ChunkMetadata` completo; desconocidos en `null` | F4 | F1 | VERIFIED | `models.py`; integración verifica metadatos obligatorios |
| REM-006 | AUD-H03 | Sin revisión documental | High | P0 | La ingesta indexaba todo archivo | Ingesta | Solo `review_status=approved`; `pending` se omite | F4 | F1 | VERIFIED | `test_documento_no_aprobado_se_omite` |
| REM-007 | AUD-H04 | Citas no verificables | High | P0 | Sin contrato de citas ni validación | `ChatService`, schemas, frontend | Referencias válidas y trazables; inventadas rechazadas | F5 | REM-002 | IMPLEMENTED | F5: contexto numerado + validador de citas + frontend; precisión de citación medida solo con dobles (generación real REM-072) |
| REM-008 | AUD-H05 | Contexto dentro del system prompt | High | P0 | Concatenación sin delimitadores | `ChatService` | Documentos delimitados como datos; test de injection | F7 | REM-001, REM-007 | IMPLEMENTED | F7: delimitadores datos/no-instrucciones + threat model; mitigación probabilística documentada |
| REM-009 | AUD-H06 | Sin abstención por evidencia insuficiente | High | P0 | `min_score` no usado; se llama al LLM sin contexto | `ChatService`, retriever | Umbral calibrado; abstención o marca sin evidencia | F7 | REM-002 | IMPLEMENTED | F7: abstención sin evidencia (sin llamar al LLM); calibración dev sin umbral separador (medianas 0.601 vs 0.561) |
| REM-010 | AUD-H07 | Sin presupuesto de tokens | High | P1 | Contexto concatenado sin límite | `ChatService` | Límite configurable y truncado probado | F3/F8 | REM-002 | VERIFIED | F3/F8: presupuestos de contexto e historial con tests |
| REM-011 | AUD-H08 | Retrieval version-aware no conectado | High | P0 | Filtros no propagados; metadatos ausentes | `ChatService`, retriever, ingesta | Filtra por estándar/compilador si existe; declara si no | F3/F8 | REM-005 | OPEN | E7: filtro neutro; solo 6 consultas mencionan compilador |
| REM-012 | AUD-H09 | Deadline incoherente sin cancelación | High | P1 | 30 s cliente vs ~120 s backend | `chatClient.js`, `GroqProvider`, routes | Deadline único; cancelación verificada | F8 | REM-002 | IN PROGRESS | Parcial: timeouts 30 s alineados en configuración; cancelación cliente verificada; deadline extremo a extremo pendiente de prueba de carga |
| REM-013 | AUD-H10 | Dependencias Python sin fijar | High | P0 | `requirements.txt` sin versiones | Toolchain | Instalación reproducible desde lockfile | F1 | — | VERIFIED | `pyproject.toml`, `uv.lock`, `uv lock --check` |
| REM-014 | AUD-H11 | Suite backend no hermética | High | P0 | Singleton `settings` + variables de entorno; benchmark de carga en suite | Tests, `settings.py` | `pytest` por defecto verde sin `.env` ni variables | F1 | — | VERIFIED | `PHASE_01_REPORT.md`; 50/50 con y sin `POSTGRES_PASSWORD` |
| REM-015 | AUD-H12 | Sin integración real ni E2E | High | P1 | Solo dobles en las suites | Tests | Integración real y E2E documentadas | F9 | REM-003 | IN PROGRESS | Integración de ingesta PostgreSQL: 5 passed, 1 skipped; falta API/Ollama/Groq/E2E |
| REM-016 | AUD-H13 | Sin CI/CD | High | P1 | Ausencia de workflows | Repositorio | Lint + unit + build; jobs opt-in separados | F12 | REM-013, REM-026 | IMPLEMENTED | .github/workflows/ci.yml creado (lint+unit+build+docker build); no ejecutado en GitHub (sin push) |
| REM-017 | AUD-H14 | Sin despliegue reproducible | High | P1 | Sin Docker/compose/Makefile | Repositorio | Entorno limpio verificable | F11 | REM-013 | VERIFIED | Dockerfile backend/frontend + compose verificados: builds OK y stack levantado (health/ready 200) |
| REM-018 | AUD-H15 | Sin control de compatibilidad del índice | High | P0 | Colección por nombre sin metadatos de configuración | Ingesta, retriever | Índice rechaza modelo/dimensión distintos | F4 | F1 | VERIFIED | `index.py`; `test_embeddings_incompatibles_son_rechazados` |

## 2. Hallazgos medios

| Ticket | Finding | Descripción | Sev | Pri | Root cause | Componentes | Criterio de aceptación | Fase | Depende de | Estado | Evidencia |
|---|---|---|---|---|---|---|---|---|---|---|---|
| REM-019 | AUD-M01 | Rutas locales como enlaces clicables | Medium | P1 | `sanitizeUrl` permite relativas y `source` es ruta | Frontend | Fuente local se muestra sin enlace roto | F5 | REM-007 | VERIFIED | F5: solo http/https se enlazan; rutas locales como texto |
| REM-020 | AUD-M02 | Health solo liveness | Medium | P1 | Sin readiness | `main.py` | `/ready` comprueba dependencias sin inferencia | F8 | — | VERIFIED | F8: /ready con ping a PostgreSQL (test) |
| REM-021 | AUD-M03 | Error de configuración PostgreSQL no controlado | Medium | P1 | Solo se captura `LLMConfigurationError` | `main.py`, retriever | Arranque falla con mensaje accionable sin secreto | F8 | — | VERIFIED | F8: lifespan captura ValueError de configuración → error accionable sin secreto |
| REM-022 | AUD-M04 | Sin CORS | Medium | P1 | Sin middleware | `main.py` | CORS restrictivo por entorno | F11 | — | IMPLEMENTED | F7/F11: CORS por entorno (desactivado por defecto); verificación por configuración, sin despliegue público |
| REM-023 | AUD-M05 | Sin rate limiting | Medium | P1 | Sin límites de abuso | Routes | 429 controlado si se expone | F7/F11 | — | VERIFIED | F7: rate limit por IP configurable (test 429) |
| REM-024 | AUD-M06 | Sin observabilidad | Medium | P1 | Logging básico sin correlación | Backend | Request ID, latencias, tokens, sin secretos | F10 | REM-012 | IMPLEMENTED | F10: X-Request-ID + logs de latencia sin cuerpos; tokens por componente pendientes |
| REM-025 | AUD-M07 | Configuración global congelada | Medium | P2 | Singleton + constantes de import | `settings.py`, `ChatService` | Configuración inyectada por dependencia | F8 | — | OPEN | — |
| REM-026 | AUD-M08 | Reintentos ignoran `Retry-After` | Medium | P2 | Backoff propio | `GroqProvider` | Respeta header y deadline | F8 | REM-012 | VERIFIED | `parse_retry_after` con cap 30 s + test unitario |
| REM-027 | AUD-M09 | Sin pool ni statement timeout | Medium | P2 | Solo `connect_timeout` | Retriever | Pool y timeouts configurados | F8 | — | OPEN | — |
| REM-028 | AUD-M10 | Sin Ruff/ESLint | Medium | P1 | Ausencia de toolchain de calidad | Repositorio | Lint integrado en CI/Makefile | F1 | — | VERIFIED | Ruff y ESLint pasan; `ruff format` pendiente en REM-055 |
| REM-029 | AUD-M11 | Documentación inconsistente | Medium | P2 | Documentos históricos mezclados con especificación | Docs | Docs coinciden con la implementación | F13 | — | IN PROGRESS | README reescrito y docs F5-F14; documentos históricos de alcance se conservan como registro |
| REM-030 | AUD-M12 | README no profesional | Medium | P2 | README es bitácora de fases | Docs | README de producto en inglés | F13 | REM-002 | VERIFIED | README profesional en inglés con resultados reales (dev y held-out) |
| REM-031 | AUD-M13 | Vulnerabilidades en devDependencies npm | Medium | P1 | Toolchain Vite/Vitest antiguo | Frontend | Corregidas o justificadas con revisión | F1/F12 | — | OPEN | `DEPENDENCY_SECURITY_REPORT.md`; dev server en loopback; upgrade mayor pendiente |
| REM-032 | AUD-M14 | Chunking genérico | Medium | P2 | Una sola estrategia | Ingesta | Estrategias comparadas con métricas | F3 | REM-002 | VERIFIED | E2/E3 comparados; baseline retenido por mejor MRR |
| REM-033 | AUD-M15 | Ingesta sin update/delete/recovery | Medium | P0 | Sin reconciliación de estado | Ingesta | Actualización, borrado y fallo parcial probados | F4 | F1 | VERIFIED | Integración (update/prune) y unit (fallo parcial) |
| REM-034 | AUD-M16 | Historial local sin límite | Medium | P3 | Persistencia sin cuota | `useChat.js` | Límite probado | F6 | — | IMPLEMENTED | Límite de 100 mensajes en localStorage (slice); sin test dedicado |
| REM-035 | AUD-M17 | ADR en estado Proposed | Medium | P3 | Gobernanza documental | Docs | Estados reales y ADR creados | F13 | — | OPEN | — |
| REM-036 | AUD-M18 | Sin split dev/held-out | Medium | P0 | No existe dataset | Evaluación | Manifiestos y regla de no contaminación | F2 | REM-002 | OPEN | — |
| REM-037 | AUD-M19 | Mutación de metadata y score sin rango | Medium | P3 | `setdefault`; `1 - distancia` | Retriever | Sin mutación; rango documentado | F8 | — | OPEN | — |

## 3. Hallazgos bajos e informativos

| Ticket | Finding | Descripción | Sev | Pri | Root cause | Componentes | Criterio de aceptación | Fase | Depende de | Estado | Evidencia |
|---|---|---|---|---|---|---|---|---|---|---|---|
| REM-038 | AUD-L01 | `.pyc` versionados | Low | P1 | Falta de revisión | Repositorio | Sin `.pyc` en Git | F1 | — | VERIFIED | `git ls-files` |
| REM-039 | AUD-L02 | `.vscode` versionado | Low | P1 | Config de máquina | Repositorio | Sin archivos de editor versionados | F1 | — | VERIFIED | `git ls-files` |
| REM-040 | AUD-L03 | Lockfile duplicado | Low | P1 | Lock de otro equipo | Frontend | Un único lockfile | F1 | — | VERIFIED | `package-lock.json` |
| REM-041 | AUD-L04 | Script `prueba_servicio.py` duplicado | Low | P3 | Dos versiones | Scripts | Un único punto de entrada | F13 | — | OPEN | Eliminación no autorizada en D9 |
| REM-042 | AUD-L05 | Script de scraping ad-hoc | Low | P3 | Código experimental | Scripts | Movido o eliminado con propósito | F13 | — | OPEN | — |
| REM-043 | AUD-L06 | Sin licencia del proyecto | Low | P2 | Decisión pendiente | Repositorio | Decisión documentada | F13 | D8 | OPEN | — |
| REM-044 | AUD-L07 | `.gitignore` ignora `*.pdf` globalmente | Low | P3 | Regla amplia | Repositorio | Fixtures PDF posibles sin romper corpus | F13 | — | OPEN | — |
| REM-045 | AUD-L08 | READMEs secundarios mínimos | Low | P2 | Documentación parcial | Docs | Guía unificada | F13 | REM-029 | IN PROGRESS | Guías de instalación actualizadas en F1; quedan pantallazos por hacer |
| REM-046 | AUD-I01 | Arquitectura por capas correcta | Info | P3 | — | Backend | No aplica | — | — | CLOSED | Observación positiva; sin acción |
| REM-047 | AUD-I02 | Contrato de errores retrieval correcto | Info | P3 | — | Retriever | No aplica | — | — | CLOSED | Observación positiva; sin acción |
| REM-048 | AUD-I03 | Render Markdown seguro | Info | P3 | — | Frontend | No aplica | — | — | CLOSED | Observación positiva; sin acción |
| REM-049 | AUD-I04 | Manejo de secretos sólido | Info | P3 | — | Backend | No aplica | — | — | CLOSED | Observación positiva; sin acción |
| REM-050 | AUD-I05 | Suites ejecutadas en Fase 0 | Info | P3 | — | Tests | No aplica | — | — | CLOSED | Backend 49/51, frontend 52/52 (histórico) |

## 4. Residuales de Fase 1 y hallazgos nuevos de Fase 4

| Ticket | Finding | Descripción | Sev | Pri | Root cause | Componentes | Criterio de aceptación | Fase | Depende de | Estado | Evidencia |
|---|---|---|---|---|---|---|---|---|---|---|---|
| REM-051 | RES-01 | Hipótesis del benchmark de 500 conexiones | High | P1 | Cola de aceptación del SO (`somaxconn=128` en macOS); evidencia parcial | Tests | Hipótesis confirmada con experimentos controlados y criterio de capacidad definido | F9 | — | OPEN | 100/200 OK; 300/500 `ConnectError` no determinista. No cerrar hasta nuevos experimentos |
| REM-052 | RES-02 | Escaneo de CVEs Python | Medium | P1 | No ejecutado | Toolchain | `pip-audit` sin hallazgos o justificados | F9/F12 | REM-016 | VERIFIED | pip-audit en dev: 105 paquetes, 0 vulnerabilidades conocidas |
| REM-053 | RES-03 | Pruebas de integración reales completas | High | P1 | Solo dobles salvo ingesta | Tests | PostgreSQL/Ollama/API/Groq opt-in | F9 | REM-015 | IN PROGRESS | Integración PG/Ollama/E2E real ejecutada; falta Groq real (REM-072) |
| REM-054 | RES-04 | Pruebas end-to-end | High | P1 | Sin flujo completo automatizado | Tests | Frontend→API→RAG→LLM→citas→frontend | F9 | REM-015 | IMPLEMENTED | E2E ejecutado con LLM doble (HTTP→híbrido→PG→Ollama→citas); E2E con Groq real pendiente |
| REM-055 | RES-05 | Formateo global pendiente | Low | P2 | No aplicado para no tocar módulos protegidos | Repositorio | `ruff format` aplicado y suites verdes | F13 | — | OPEN | `ruff format --check`: 18 archivos pendientes |
| REM-056 | RES-06 | Upgrade mayor Vite/Vitest | Medium | P1 | Toolchain desactualizado | Frontend | `npm audit` sin críticas o excepción revisada | F12 | REM-031 | OPEN | Requiere `vitest@5`/`vite@8` |
| REM-057 | RES-07 | ESLint 9 frente a 10 | Low | P3 | `eslint-plugin-react` soporta hasta 9 | Frontend | Evaluar cuando haya soporte | F12 | — | DEFERRED | ESLint 9 instalado |
| REM-058 | RES-08 | Formato frontend (Prettier) | Low | P3 | Solo ESLint | Frontend | Decisión y configuración | F13 | REM-055 | OPEN | — |
| REM-059 | RES-09 | Política de versión de Node | Low | P3 | `engines >=18` y `.nvmrc` 22 | Frontend | Política única documentada | F13 | — | OPEN | — |
| REM-060 | P4-01 | Verificación real de embeddings Ollama | Medium | P1 | `nomic-embed-text` no estaba descargado | Integración | `pytest -m ollama` pasa cuando el modelo esté disponible | F9 | Autorización de descarga | VERIFIED | nomic-embed-text disponible; tests -m ollama en verde (3 passed) |
| REM-061 | P4-02 | Corpus histórico no disponible | High | P1 | `data/` ausente | Evaluación | Limitación documentada; no se presenta reconstrucción | F2 | — | DEFERRED | `BASELINE_CONFIGURATION.md`, `CORPUS_SPECIFICATION.md` |
| REM-062 | P4-03 | El retriever no valida metadatos del índice | High | P1 | Validación solo en escritura | Retriever | Rechaza colección incompatible al consultar | F8 | REM-018 | VERIFIED | F8: validate_collection_metadata al leer (rechazo de modelo/dimensión incompatible); ejercitado en E2E |
| REM-063 | P4-04 | `section` no se extrae | Medium | P2 | Los loaders no la aportan | Loader | Parser estructural o `null` documentado | F3/F4 | — | VERIFIED | Modo `--section-aware` implementado y probado; no usado en baseline para preservar comparabilidad |
| REM-064 | P4-05 | Warning BeautifulSoup con XHTML | Low | P3 | Parser por defecto | Loader | Sin warning o documentado | F4 | — | OPEN | Advertencia no bloqueante |
| REM-065 | P4-06 | Colección legada `tutor_c` | High | P1 | Sin metadatos de índice; no disponible aquí | Índice | Migración/rebuild autorizado | F4/F2 | Autorización | BLOCKED | Se rechaza sin modificarla |
| REM-066 | P4-07 | Duplicados históricos sin migrar | High | P1 | Datos previos a la corrección | Índice | Script de auditoría/limpieza autorizado | F4 | REM-065 | BLOCKED | No se tocaron datos existentes |
| REM-067 | P4-08 | Licencias del corpus completo | High | P1 | Solo se revisó el corpus demo | Corpus | Cada documento con licencia revisada | F2 | — | OPEN | 10 documentos demo verificados; cobertura completa pendiente |
| REM-068 | P2-01 | Contrato de metadatos ingesta↔retriever incompatible | High | P0 | La ingesta escribía `source_url` pero el retriever exige `title`/`source` | Ingesta, retriever | La recuperación no lanza `InvalidChunkMetadataError` | F2 | REM-005 | VERIFIED | Campos de compatibilidad añadidos; baseline ejecutado sin errores de metadatos |
| REM-069 | P2-02 | Dimensión de embeddings cacheada por proceso en PGVector | Medium | P2 | La clase ORM/tabla se reutiliza por proceso | Ingesta, tests | Una dimensión por proceso documentada; tests en procesos separados | F9 | — | OPEN | Se detectó con Vector(8) vs 768; documentado en DOCUMENT_PIPELINE |
| REM-070 | P2-03 | Anotación de un solo span/fuente puede penalizar alternativas válidas | Medium | P2 | Dataset v1.0.0 con una evidencia por caso | Dataset | Soportar múltiples spans con revisión | F2/F3 | REM-036 | OPEN | v1.1 sin cambios; multi-span soportado y probado; revisión independiente pendiente |
| REM-071 | P2-04 | Held-out de 20 casos: potencia estadística limitada | Medium | P2 | Split 80/20 sobre 101 casos | Evaluación | Documentar IC y no sobreinterpretar | F2 | REM-036 | VERIFIED | Held-out evaluado una vez tras congelar; IC documentados en HELDOUT_FINAL_EVALUATION.md |
| REM-072 | P2-05 | Generación y judge reales sin ejecutar | High | P1 | No se autorizan llamadas facturables | Evaluación | Ejecutar A/B con presupuesto aprobado y validar el judge | F2 | Autorización | BLOCKED | Presupuesto: 800,320 tokens estimados |
| REM-073 | P2-06 | Ground truth sin validación humana | High | P1 | Revisión solo documental | Dataset | Muestra revisada por persona y concordancia | F2 | Persona revisora | BLOCKED | `human_reviewed` no se usa |
| REM-074 | P3-01 | Cross-encoder reranking no evaluado (H6) | Medium | P2 | Sin modelo local ni autorización de descarga | Reranking | Comparar con/sin reranking y latencia | F3 | Autorización | VERIFIED | E11 ejecutado con MiniLM ONNX: primario negativo y latencia incumplida; vía cerrada con evidencia |
| REM-075 | P3-02 | Objetivos de calidad de chunk no alcanzados | High | P1 | Ninguna técnica probada supera R@5 0.70 / Hit 0.75 / MRR 0.55 | Evaluación | Alcanzar o documentar la brecha | F3/F9 | REM-002 | OPEN | C: R@5 0.578, Hit 0.578, MRR 0.394; techo ideal del pool 0.781 |
| REM-076 | P3-03 | Ventaja del híbrido no confirmada | Medium | P2 | Solo un IC (R@5 RRF10) excluye cero entre múltiples comparaciones | Evaluación | Confirmar en held-out o con más casos | F9 | REM-036 | CLOSED | Held-out final: RRF10 Hit@3 0.60 vs E0 0.65 (n=20); ventaja no confirmada, investigación cerrada |
| REM-077 | P3-04 | Expansión de contexto sin beneficio claro | Medium | P2 | Vecinos no contiguos; el parent diluye el presupuesto | Expansión | Mejorar cobertura sin dañar el ranking | F3/F9 | REM-069 | OPEN | ±1 en section: cobertura +0.109, +190 tokens; parent 0.258 vs 0.297 |
| REM-078 | DOCK-01 | Ingesta Docker recalcula embeddings sin cambios | Medium | P2 | Cada `docker compose up` que recrea `ingest` re-embebe los 360 chunks (~6 min CPU) aunque corpus e índice estén al día | Ingesta/Docker | Omitir la generación de embeddings cuando el manifiesto del índice coincide (corpus+chunking+modelo+dimensión) y la colección está completa | Docker-only | — | VERIFIED | Pipeline incremental: documento sin cambios → 0 upserts (test unitario) y 0,225 s en contenedor sobre colección al día (antes 341 s); invalidación por index_version (modelo/dimensión/chunking/pipeline) |
| REM-079 | DOCK-02 | Sin protección frente a ingestas concurrentes ni control fino de memoria | Medium | P2 | Dos procesos de ingesta simultáneos pueden agotar el límite de 2 GiB (observado exit 137 en prueba de interrupción con dos ingestas a la vez) | Ingesta/Docker | Bloqueo/advisory lock de ingesta única y límites de memoria por lote validados | Docker-only | REM-078 | VERIFIED | Advisory lock por colección en `PostgresVectorIndex` probado en integración PG aislada; en uso normal Compose ejecuta una sola ingesta antes del backend |
| REM-080 | DOCK-03 | Fingerprint BM25 solo por conteo: cambio de contenido sin cambio de nº de chunks no invalida el índice BM25 en caliente | Low | P3 | El refresco de `HybridRetriever` compara solo `count(*)`; una actualización documental que conserve el número de fragmentos no reconstruye el BM25 hasta reiniciar el backend | Retrieval | Fingerprint por contenido (agregado de content_hash) o TTL de reconstrucción | HybridRetriever | ACR-06 | OPEN | Registrado 2026-12-21 al publicar la estabilización; la recuperación densa no se ve afectada |
