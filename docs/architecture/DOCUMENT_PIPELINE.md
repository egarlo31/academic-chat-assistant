# Document Pipeline Architecture

- **Estado:** implementado en Fase 4 (2026-12-20).
- **Código:** `backend/app/ingestion/`, CLI `backend/scripts/ingesta.py`, obtención del corpus `scripts/fetch_demo_corpus.py`.
- **Configuración de chunking:** idéntica a la línea base (1000/200); no se optimiza en esta fase.
- **Evidencia:** `docs/reviews/INGESTION_RCA.md`, `docs/reviews/PHASE_04_REPORT.md`, `docs/evaluation/BASELINE_CONFIGURATION.md`.

---

## 1. Objetivos

- Ingesta **idempotente**: repetirla no duplica registros.
- **Trazabilidad** documento → chunk → fila del índice.
- **Integridad**: hashes verificables y metadatos validados.
- **Versionado**: corpus, chunking, embedding, pipeline e índice identificables.
- **No destructiva**: nunca elimina colecciones existentes sin autorización.
- **Reproducible**: manifiesto versionado + verificación SHA-256 + lockfile.

## 2. Principios

1. Los IDs deterministas solo son útiles si se usan como IDs reales en el almacén; se verifica contra PostgreSQL, no se asume.
2. Un campo desconocido es `null`, nunca una suposición.
3. Un documento no aprobado no se indexa.
4. Un fallo por documento no invalida el resto; se reporta y se puede reintentar.
5. La colección original no se modifica ni se elimina.

---

## 3. Componentes

```mermaid
flowchart TD
    M["CorpusManifest\n(data/manifests/*.json)"] --> V["Validación\nPydantic"]
    V --> L["Loader\nPDF / HTML / TXT / MD"]
    L --> C["Chunking\n1000/200 (línea base)"]
    C --> H["Hashing\nSHA-256 documento y chunk"]
    H --> K["ChunkMetadata\nvalidado"]
    K --> P["IngestionPipeline"]
    P --> I["PostgresVectorIndex\npgvector"]
    I --> DB[("PostgreSQL\nlangchain_pg_collection\nlangchain_pg_embedding")]
    I --> IM["IndexManifest\n(cmetadata + JSON)"]
    F["fetch_demo_corpus.py"] --> D[("data/corpus/\n(ignorado por Git)")]
    D --> L
```

| Módulo | Responsabilidad |
|---|---|
| `models.py` | Esquemas Pydantic de manifiesto, metadatos de chunk, manifiesto de índice y estadísticas. |
| `hashing.py` | SHA-256 de bytes, texto y archivo. |
| `manifest.py` | Carga/guardado/validación; resolución segura de rutas. |
| `loader.py` | Carga de formatos soportados y extracción de segmentos (página, título). |
| `chunking.py` | Fragmentación determinista y cálculo de offsets y `content_hash`. |
| `index.py` | Adaptador pgvector: upsert, borrado, validación de compatibilidad, manifiesto. |
| `pipeline.py` | Orquestación, deduplicación, actualización, poda y verificación de integridad. |
| `ingesta.py` | CLI: manifiesto, dry-run, rebuild, prune, init-manifest, salida JSON. |
| `fetch_demo_corpus.py` | Descarga de documentos aprobados con verificación de hash. |

---

## 4. Modelo de identidad

```text
document_id     Identidad lógica del documento (estable entre versiones)
document_hash   SHA-256 del archivo completo (cambia si cambia el contenido)
chunk_id        Identidad lógica del fragmento: <document_id>:c<idx:04d>
content_hash    SHA-256 del texto del fragmento
vector_id       Identidad física en la tabla: <index_version>:<chunk_id>
```

- `document_id` y `chunk_id` son estables y sirven para evaluar (etiquetas de relevancia).
- `vector_id` es único globalmente y evita colisiones entre colecciones.
- La versión del índice forma parte del ID físico, no del lógico.

## 5. Metadatos de chunk

Persistidos en `langchain_pg_embedding.cmetadata` y validados por `ChunkMetadata`:

| Campo | Origen | Puede ser null |
|---|---|---|
| `chunk_id` | Calculado | No |
| `document_id` | Manifiesto | No |
| `document_hash` | SHA-256 del archivo | No |
| `document_version` | Manifiesto | Sí |
| `chunk_index` | Calculado | No |
| `section` | Loader (no se inventa) | Sí |
| `page` | Loader PDF (0-based) | Sí |
| `start_offset` | Localización del fragmento en el segmento | Sí |
| `end_offset` | Localización del fragmento en el segmento | Sí |
| `content_hash` | SHA-256 del texto | No |
| `language_standard` | Manifiesto | Sí |
| `source_url` | Manifiesto | Sí |
| `title` | Manifiesto (contrato de `RetrievedChunk`) | No |
| `source` | `source_url` o `document_id` (compatibilidad con el retriever) | No |
| `embedding_model` | Configuración del índice | No |
| `embedding_dimension` | Configuración del índice | No |
| `chunking_configuration` | Configuración del pipeline | No |
| `ingestion_timestamp` | Reloj UTC al inicio de la ejecución | No |

Los offsets son relativos al segmento cargado (p. ej., una página). `page` identifica el segmento cuando aplica.

## 6. Manifiesto del corpus

`CorpusManifest` (`data/manifests/*.json`):

| Campo | Semántica |
|---|---|
| `corpus_version` | Versión lógica del conjunto |
| `documents[]` | Entradas de documento |
| `document_id` | Identidad lógica |
| `title` | Título |
| `publisher` | Editor o `null` |
| `source_url` | URL verificada o `null` |
| `document_version` | Versión declarada o `null` |
| `retrieval_date` | Fecha de obtención (ISO) o `null` |
| `document_hash` | SHA-256 esperado o `null` |
| `file_type` | `pdf`/`html`/`text`/`markdown` o `null` |
| `language` | `C` |
| `language_standard` | Estándar aplicable o `null` |
| `compiler`, `compiler_version` | Implementación o `null` |
| `license` | Licencia verificada o `null` |
| `redistribution_allowed` | `true`/`false`/`null` |
| `review_status` | `pending`/`approved`/`rejected` |
| `relative_path` | Ruta relativa dentro de `data/` (obligatoria si activo) |
| `active` | Si participa en la ingesta |
| `notes` | Aclaraciones |

Validaciones: `document_id` único, hash de contenido único entre activos, ruta sin escapes, documento aprobado con licencia declarada.

## 7. Manifiesto del índice y versionado

`index_version = sha256(corpus_version | chunking | embedding_model | embedding_dimension | pipeline_version)[:12]`

Se registra en `langchain_pg_collection.cmetadata` y en `data/indexes/<colección>.json`:

```json
{
  "index_version": "...",
  "corpus_version": "...",
  "document_versions": {"document_id": "versión o null"},
  "chunking_configuration": "recursive-character|size=1000|overlap=200|version=1",
  "embedding_model": "nomic-ai/nomic-embed-text-v1.5@e9b6763023c676ca8431644204f50c2b100d9aab",
  "embedding_dimension": 768,
  "pipeline_version": "1.0.0",
  "collection_name": "tutor_c_hf_v15",
  "created_at": "...",
  "document_count": 0,
  "chunk_count": 0
}
```

Reglas:

- Una colección solo admite una configuración. Si los metadatos no coinciden → `IndexCompatibilityError`.
- Una colección legada con datos y sin metadatos se rechaza; no se modifica.
- `--rebuild` usa `<colección>__<index_version>` y no elimina la original.
- Cambiar el modelo de embeddings exige un índice nuevo. El proveedor por
  defecto es Hugging Face ONNX (`nomic-embed-text-v1.5`, revisión fijada);
  la colección histórica `tutor_c` (Ollama) se conserva intacta y la nueva
  vive en `tutor_c_hf_v15`. En Docker, este pipeline lo ejecuta el servicio
  `ingest` antes de que arranque el backend (ver `DEPLOYMENT_DOCKER.md`).

## 8. Semántica de idempotencia

Por documento:

```text
1. cargar y hashear el archivo
2. validar hash, tipo, revisión y duplicados
3. fragmentar y construir metadatos
4. estado_actual = SELECT id, content_hash de los chunks del documento
5. upsert por lotes de 64 con vector_id
6. obsoletos = ids_actuales - ids_nuevos → delete
```

Propiedades:

- Dos ejecuciones idénticas dejan el mismo número de filas.
- Una actualización reescribe los chunks cambiados y elimina los sobrantes.
- Un fallo a mitad de documento conserva la versión anterior hasta que se reintenta con éxito.
- La poda de documentos ausentes es opt-in (`--prune-removed`) y protege todos los documentos del manifiesto.

## 9. Manejo de errores

| Error | Tratamiento |
|---|---|
| Documento ausente o formato no soportado | Se registra; el resto continúa |
| Hash distinto al manifiesto | Se rechaza el documento |
| Contenido duplicado | Se detecta y se omite |
| Estado de revisión distinto de `approved` | Se omite con aviso |
| Colección incompatible | Falla la ejecución antes de escribir |
| Fallo de embeddings/BD en un documento | Se registra; no se borran sus chunks previos |
| Verificación de integridad posterior | Se reporta en `errors` |

Las estadísticas (`IngestionStats`) incluyen documentos procesados/actualizados/omitidos/fallidos, chunks generados/upsertados/eliminados, duplicados, registros antes/después, errores y duración.

## 10. Comandos

```sh
# Crear borrador de manifiesto desde data/
uv run python backend/scripts/ingesta.py --init-manifest

# Revisar licencias y aprobar documentos en el JSON; luego:
uv run python backend/scripts/ingesta.py --manifest data/manifests/corpus.demo.json --dry-run
uv run python backend/scripts/ingesta.py --manifest data/manifests/corpus.demo.json
uv run python backend/scripts/ingesta.py --manifest data/manifests/corpus.demo.json --prune-removed
uv run python backend/scripts/ingesta.py --manifest data/manifests/corpus.demo.json --rebuild

# Corpus de demostración
uv run python scripts/fetch_demo_corpus.py

# Variantes de preprocesamiento (no son la línea base):
uv run python backend/scripts/ingesta.py --section-aware
uv run python backend/scripts/ingesta.py --clean-boilerplate
```

## 11. Pruebas

| Suite | Cobertura |
|---|---|
| `backend/tests/test_ingestion_unit.py` | IDs, metadatos, manifiestos, duplicados, rutas, repetición, actualización, borrado, fallos parciales, dry-run, versión de índice |
| `backend/tests/integration/test_ingestion_postgres.py` | PostgreSQL/pgvector real: repetición, actualización, poda, incompatibilidad, rebuild, corpus demo |
| `pytest -m integration` | Requiere `TEST_POSTGRES_URL` |
| `pytest -m ollama` | Solo proveedor histórico Ollama (opcional); el despliegue por defecto usa HF ONNX en Docker |

## 12. Limitaciones y trabajo futuro

- `section` solo se extrae con `--section-aware` (HTML por encabezados); el modo por defecto lo deja en `null` para preservar la línea base.
- Los offsets son por segmento, no globales al documento.
- El retriever no valida todavía `cmetadata` del índice al consultar (Fase 8).
- La colección histórica `tutor_c` (Ollama) se conserva sin tocar; la activa por defecto con el proveedor HF es `tutor_c_hf_v15`. Los datos legados adicionales requieren rebuild autorizado.
- **Dimensión de embeddings por proceso:** `PGVector` reutiliza la definición de tabla de la primera instanciación del proceso. No deben mezclarse dimensiones (p. ej. 8 y 768) en el mismo proceso; las pruebas reales usan una base y un proceso separados. En producción hay una sola dimensión configurada.
- El corpus de demostración tiene 10 documentos y no cubre toda la biblioteca estándar ni el texto normativo ISO C.
- La optimización de chunking/retrieval corresponde a la Fase 3.
