# Phase 04 Report — Ingeniería de datos e ingesta documental

- **Fase:** 4 (autorizada; F2/F3 no iniciadas)
- **Rama:** `feature/project-completion` (sin commits ni pushes)
- **Fecha:** 2026-12-20
- **Estado:** Completada con bloqueos documentados (embeddings reales, corpus histórico, colección legada)
- **Entregables:** este reporte, `INGESTION_RCA.md`, `DOCUMENT_PIPELINE.md`, `CORPUS_SPECIFICATION.md`, `REMEDIATION_TRACKER.md`

---

## 1. Resumen

Se sustituyó la ingesta monolítica por un pipeline guiado por manifiesto, con IDs deterministas usados como claves reales, upsert idempotente, borrado de obsoletos, versión de índice validada y corpus de demostración reproducible con licencias verificadas. La corrección se comprobó contra PostgreSQL 18 + pgvector 1.0.0 reales, no solo con dobles.

No se modificaron chunk size, overlap, modelo de embeddings, algoritmo de retrieval, top-k, umbrales, system prompt ni parámetros de generación. `docs/evaluation/BASELINE_CONFIGURATION.md` permanece intacto.

## 2. Entorno

| Elemento | Valor |
|---|---|
| SO | macOS (darwin, arm64) |
| Python | 3.12.13 (uv 0.13.15) |
| Node / npm | 22.23.5 / 10.9.9 |
| PostgreSQL | 18 (clúster aislado en `127.0.0.1:55433`) |
| pgvector | 1.0.0 (`CREATE EXTENSION vector`) |
| Base de pruebas | `rag_test`, efímera, creada para esta fase |
| Ollama | Activo, **sin `nomic-embed-text`** |
| Groq | No usado; sin llamadas facturables |

### 2.1 Reproducir el entorno de integración

```sh
PG18=/opt/homebrew/opt/postgresql@18/bin   # ajustar a la instalación local
PGROOT=/tmp/academic-chat-pg18
$PG18/initdb -D "$PGROOT/data" -U postgres --auth=trust
$PG18/pg_ctl -D "$PGROOT/data" -o "-p 55433 -k $PGROOT -c listen_addresses=127.0.0.1" start
$PG18/createdb -h 127.0.0.1 -p 55433 -U postgres rag_test
$PG18/psql -h 127.0.0.1 -p 55433 -U postgres -d rag_test -c "CREATE EXTENSION vector;"

TEST_POSTGRES_URL='postgresql+psycopg://postgres@127.0.0.1:55433/rag_test' \
  uv run pytest -m integration backend/tests/integration
```

Requiere PostgreSQL 18+ y pgvector. El clúster es efímero y no contiene datos del proyecto.

## 3. Archivos creados y modificados

### 3.1 Nuevos

| Archivo | Propósito |
|---|---|
| `backend/app/ingestion/__init__.py` | API pública del paquete |
| `backend/app/ingestion/models.py` | Esquemas de manifiesto, metadatos, índice y estadísticas |
| `backend/app/ingestion/hashing.py` | SHA-256 de bytes/texto/archivo |
| `backend/app/ingestion/manifest.py` | Carga/guardado y resolución segura de rutas |
| `backend/app/ingestion/loader.py` | Carga PDF/HTML/TXT/MD en segmentos |
| `backend/app/ingestion/chunking.py` | Chunking 1000/200, IDs y offsets |
| `backend/app/ingestion/index.py` | Adaptador pgvector con IDs físicos y versionado |
| `backend/app/ingestion/pipeline.py` | Orquestación idempotente |
| `backend/tests/test_ingestion_unit.py` | 18 pruebas unitarias |
| `backend/tests/integration/test_ingestion_postgres.py` | 5 pruebas de integración + 1 opt-in Ollama |
| `scripts/fetch_demo_corpus.py` | Obtención verificada del corpus demo |
| `data/manifests/corpus.demo.json` | Manifiesto del corpus de demostración |
| `docs/architecture/DOCUMENT_PIPELINE.md` | Arquitectura del pipeline |
| `docs/evaluation/CORPUS_SPECIFICATION.md` | Especificación y licencias del corpus |
| `docs/reviews/INGESTION_RCA.md` | RCA de AUD-C03 |
| `docs/project/REMEDIATION_TRACKER.md` | 67 tickets de remediación |

### 3.2 Modificados

| Archivo | Cambio |
|---|---|
| `backend/scripts/ingesta.py` | Reescrito como CLI del pipeline (manifiesto, dry-run, rebuild, prune, init-manifest) |
| `backend/app/config/settings.py` | `OLLAMA_EMBEDDING_DIMENSION` (768, configurable) |
| `backend/.env.example` | Documenta la dimensión |
| `pytest.ini` | Markers `integration` y `ollama`; exclusión por defecto |
| `pyproject.toml` | Per-file ignores de Ruff para scripts que ajustan `sys.path` |
| `.gitignore` | Permite versionar `data/manifests/` sin abrir el corpus |
| `backend/tests/test_fase3_rag.py` | Prueba de importación adaptada al nuevo CLI |
| `backend/tests/test_api_no_funcionales.py` | Marker `stress` (Fase 1, sin cambios en Fase 4) |

## 4. Decisiones técnicas

| ID | Decisión | Justificación |
|---|---|---|
| T4-01 | Ingesta guiada por manifiesto en lugar de escanear `data/` | Permite revisión, licencias, versiones y trazabilidad |
| T4-02 | Solo `review_status=approved` se indexa | Cumple FR-15; evita incorporar documentación no revisada |
| T4-03 | `document_id`/`chunk_id` lógicos y `vector_id` físico | El ID de tabla es global; el lógico debe ser estable para evaluación |
| T4-04 | Upsert con IDs explícitos + borrado de obsoletos | Idempotencia verificada contra pgvector |
| T4-05 | Poda de documentos ausentes opt-in | Evita borrados destructivos implícitos |
| T4-06 | Rebuild en colección nueva `<nombre>__<index_version>` | No elimina la colección existente |
| T4-07 | Rechazo de colecciones incompatibles o legadas | No se mezclan embeddings ni se modifican datos sin autorización |
| T4-08 | Metadatos del índice en `langchain_pg_collection.cmetadata` | Persistencia y validación dentro de la propia base |
| T4-09 | Chunking de línea base sin cambios | Fase 3 es la responsable de optimizar |
| T4-10 | Corpus demo con documentos oficiales pequeños, no versionados | Licencias compatibles y descarga acotada |
| T4-11 | Embeddings deterministas de prueba en integración | `nomic-embed-text` no está disponible; se distingue de una prueba real |
| T4-12 | Pruebas de integración opt-in vía `TEST_POSTGRES_URL` | No dependen de una base fija ni de CI |

## 5. RCA de AUD-C03

Resumen (detalle en `docs/reviews/INGESTION_RCA.md`):

- **Causa primaria:** `add_documents()` sin `ids`; `PGVector` generaba UUID aleatorios. El `chunk_id` determinista era solo un metadato.
- **Causa secundaria:** `langchain_pg_embedding.id` es una clave primaria global. El mismo `chunk_id` en dos colecciones hacía que el upsert actualizara la fila de la primera colección en vez de insertar en la segunda.
- **Demostración experimental contra PostgreSQL real:** sin IDs, 2 → 4 filas tras dos ingestas; con IDs, 2 → 2.
- **Corrección:** IDs físicos `<index_version>:<chunk_id>`, upsert explícito, reconciliación por documento, manifiesto y validación de compatibilidad.

## 6. Comportamiento real de PGVector verificado

| Operación | Comportamiento observado |
|---|---|
| `add_texts(ids=[...])` dos veces | `ON CONFLICT (id) DO UPDATE`: no duplica |
| `delete(ids=[...], collection_only=True)` | Borra solo esos IDs de la colección |
| `collection_metadata` | Persiste en `langchain_pg_collection.cmetadata` |
| `PGVector.__init__` | Crea tablas y colección automáticamente; el adaptador es perezoso para no escribir en dry-run |
| Mismo `chunk_id` en dos colecciones | Colisión de PK; resuelta con prefijo de versión |

## 7. Corpus documental

Detalle en `docs/evaluation/CORPUS_SPECIFICATION.md`.

| document_id | Fuente | Licencia | Tamaño | Estado |
|---|---|---|---:|---|
| `gnu-c-reference-manual` | GNU C Reference Manual | GFDL-1.3+ | 368,878 B | Aprobado |
| `glibc-memory-allocation` | glibc Manual | GFDL-1.3+ | 3,198 B | Aprobado |
| `clang-ubsan` | Clang UBSan | Apache-2.0 WITH LLVM-exception | 85,459 B | Aprobado |
| `posix-1-2024-reference` | POSIX.1-2024 | Restringida | — | Inactivo, solo referencia |

- ISO C: solo referencia bibliográfica; no se descarga ni redistribuye.
- El corpus descargado vive en `data/corpus/` (ignorado por Git).
- Se descargaron y verificaron los 3 documentos con `fetch_demo_corpus.py --force --ipv4`: `descargados=3, fallidos=0`.

## 8. Manifiesto y metadatos

- Manifiesto del corpus: sección 6 de `DOCUMENT_PIPELINE.md`.
- Metadatos de chunk: 16 campos, con `null` explícito cuando no pueden obtenerse.
- No se inventaron páginas, secciones ni offsets: `section` es `null` salvo que el loader la aporte; los offsets son relativos al segmento y pueden ser `null`.

## 9. Versionado del índice

`index_version = sha256(corpus_version | chunking | embedding_model | embedding_dimension | pipeline_version)[:12]`.

Se valida al escribir contra `cmetadata`. Una colección con modelo o dimensión distinta produce `IndexCompatibilityError`. El rebuild crea una colección nueva y conserva la anterior.

## 10. Pruebas ejecutadas

```text
$ uv run pytest -q
68 passed, 7 deselected

$ TEST_POSTGRES_URL=postgresql+psycopg://postgres@127.0.0.1:55433/rag_test \
  uv run pytest -m integration backend/tests/integration -q -s
5 passed, 1 skipped
SKIPPED: El modelo de embeddings 'nomic-embed-text' no está descargado en Ollama.

$ uv run ruff check .
All checks passed!

$ cd frontend && npm run test:run
Test Files 6 passed (6); Tests 52 passed (52)

$ npm run build
✓ built in 209ms
```

No se ejecutaron pruebas reales de Groq. La prueba de Ollama se omitió por falta del modelo. Las pruebas de integración usan embeddings deterministas de prueba, no `nomic-embed-text`.

## 11. Evidencia cuantitativa

### 11.1 Corpus de demostración (3 documentos reales, embeddings de prueba)

| Métrica | Valor |
|---|---:|
| Documentos | 3 |
| Chunks generados (dry-run, 1000/200) | 278 |
| Tiempo dry-run | 0.674 s |
| Registros antes de la 1.ª ingesta | 0 |
| Registros después de la 1.ª ingesta | 278 |
| Registros después de la 2.ª ingesta | 278 |
| Duplicados detectados | 0 |
| Documentos actualizados en la 2.ª | 0 |
| Errores | 0 |
| Tiempo de ingesta (embeddings de prueba) | 0.13 s |

### 11.2 Prueba sintética contra PostgreSQL

| Métrica | Primera | Segunda |
|---|---:|---:|
| Chunks upsertados | 5 | 5 |
| Filas en la colección | 5 | 5 |
| Duración | 0.023 s | 0.005 s |

Poda: 2 chunks eliminados. Actualización: documento con múltiples chunks reducido a 1; los obsoletos se eliminaron.

### 11.3 Experimento de RCA

```text
sin IDs explícitos: tras 1 ingesta=2, tras 2 ingestas=4
con IDs explícitos: tras 1 ingesta=2, tras 2 ingestas=2
```

## 12. Resultados anteriores y posteriores

| Aspecto | Antes (4a83d67) | Después |
|---|---|---|
| Reingesta | Duplicaba | No duplica (verificado) |
| ID de fila | UUID aleatorio | `index_version:chunk_id` determinista |
| Metadatos | 4 campos | 16 campos validados |
| Revisión documental | Ninguna | Solo `approved` |
| Actualización/borrado | No | Sí, con poda opt-in |
| Compatibilidad de embeddings | No se validaba | Rechazo explícito |
| Rebuild | No existía | Colección nueva no destructiva |
| Corpus | No reproducible | Manifiesto + fetch verificado por hash |
| Pruebas de integración | 0 | 5 contra PostgreSQL real (1 opt-in Ollama omitida) |
| Suite por defecto | 49/51 | 68/68 (7 opt-in deseleccionadas) |
| Frontend | 52/52 | 52/52 |

## 13. Criterios de aceptación

| # | Criterio | Estado | Evidencia |
|---|---|---|---|
| 1 | Dos ingestas idénticas no incrementan registros | ✅ | 278 → 278; 5 → 5 |
| 2 | IDs de documentos y chunks reproducibles | ✅ | Pruebas unitarias de determinismo |
| 3 | Chunks vinculados con su documento original | ✅ | `document_id` + manifiesto; aserción de integración |
| 4 | Actualizaciones sin registros obsoletos | ✅ | Pruebas de actualización y poda |
| 5 | Licencias y procedencia documentadas | ✅ | `CORPUS_SPECIFICATION.md` |
| 6 | Corpus demo reconstruible | ✅ | `--force --ipv4`: 3/3 verificados |
| 7 | Índice reconstruible | ✅ | Rebuild con dos colecciones coexistentes |
| 8 | Sin mezclar embeddings incompatibles | ✅ | `IndexCompatibilityError` |
| 9 | Pruebas de integración relevantes correctas | ✅ | 5 passed; Ollama bloqueado y omitido |
| 10 | Sin regresiones | ✅ | 68 backend + 52 frontend + build |
| 11 | Configuración RAG original identificable | ✅ | `BASELINE_CONFIGURATION.md` sin cambios |
| 12 | Tickets remediados con evidencia | ✅ | `REMEDIATION_TRACKER.md` |

## 14. Riesgos residuales

| ID | Riesgo | Nivel | Estado |
|---|---|---|---|
| P4-R1 | Embeddings reales de Ollama no verificados | Medio | Bloqueado por falta de `nomic-embed-text` |
| P4-R2 | Corpus histórico no disponible | Alto | Documentado; no se reconstruye |
| P4-R3 | Colección legada sin metadatos | Alto | Se rechaza; migración requiere autorización |
| P4-R4 | Duplicados históricos no limpiados | Alto | Requiere autorización |
| P4-R5 | Retriever no valida el índice al leer | Alto | Planificado F8 |
| P4-R6 | `section` no se extrae | Medio | `null` explícito |
| P4-R7 | Warning BeautifulSoup con XHTML | Bajo | No bloqueante |
| P4-R8 | Cobertura del corpus limitada | Alto | Ampliación con F2 |

## 15. Bloqueos

1. **Embeddings reales:** Ollama no tiene `nomic-embed-text`; descargarlo (~274 MB) requiere autorización.
2. **Corpus histórico:** no está en el repositorio; no se puede reproducir exactamente.
3. **Colección `tutor_c` legada:** no disponible en este entorno; no se modifica sin autorización.
4. **Migración de datos:** operación destructiva; requiere autorización explícita.

## 16. Decisiones pendientes

| ID | Decisión | Recomendación |
|---|---|---|
| P4-D1 | Autorizar `ollama pull nomic-embed-text` | Sí, para verificar embeddings reales |
| P4-D2 | Migrar/reconstruir la colección legada | Rebuild no destructivo con autorización |
| P4-D3 | Validación del índice en el retriever | Implementar en F8 |
| P4-D4 | Extracción de `section` | Parser estructural en F3/F4 |
| P4-D5 | Ampliar fuentes del corpus | GCC/Clang/cppreference con licencias revisadas |
| P4-D6 | Limpiar duplicados históricos | Script auditado y autorizado |

## 17. Conformidad con restricciones

- Solo Fase 4: no se inició F2 ni F3.
- No se optimizó el RAG ni se alteró la línea base.
- Sin commits ni pushes; `main` en `4a83d67`.
- No se eliminaron datos existentes.
- Sin operaciones facturables.
- No se declararon pruebas como exitosas sin ejecutarlas; las omitidas y bloqueadas se reportan como tales.
