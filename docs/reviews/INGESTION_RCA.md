# RCA de Ingesta Documental (AUD-C03)

- **Hallazgo:** AUD-C03 · La ingesta no es idempotente; los `chunk_id` deterministas no son los IDs reales de pgvector.
- **Severidad:** Critical (integridad de datos)
- **Fecha:** 2026-12-20
- **Commit de origen:** `4a83d67`
- **Estado:** Corregido y verificado contra PostgreSQL 18 + pgvector 1.0.0.

---

## 1. Síntoma

Ejecutar la ingesta dos veces sobre el mismo corpus incrementa los registros de `langchain_pg_embedding`. El `chunk_id` calculado (`<source>:p<page>:c<idx>`) parecía determinista, pero no evitaba los duplicados. La recuperación devolvería copias redundantes del mismo fragmento y cualquier evaluación dejaría de ser reproducible.

## 2. Evidencia en el código original

```python
# backend/scripts/ingesta.py (4a83d67), líneas 66-69 y 102-111
chunk.metadata["chunk_id"] = f"{rel_source}:p{page}:c{contadores[clave]}"
...
for inicio in range(0, total_chunks, batch_size):
    lote = chunks[inicio : inicio + batch_size]
    vector_store.add_documents(lote)   # sin ids=
```

`PGVector.add_documents` delega en `add_texts` y, cuando `ids` es `None`, `add_embeddings` genera `str(uuid.uuid4())` por cada texto. El `chunk_id` viajaba únicamente como metadato JSONB; la clave primaria era aleatoria en cada ejecución.

## 3. Hipótesis y verificación experimental

| Hipótesis | Experimento | Resultado |
|---|---|---|
| Sin IDs explícitos, cada ingesta inserta filas nuevas | `PGVector.add_documents(docs)` dos veces contra PostgreSQL real | **2 → 4 filas** (duplicadas) |
| Con IDs explícitos, el upsert actualiza | `add_documents(docs, ids=["d:c0","d:c1"])` dos veces | **2 → 2 filas** (idempotente) |
| El `id` es global y colisiona entre colecciones | Ingerir el mismo chunk en dos colecciones con el mismo ID lógico | La segunda ingesta actualizó la fila de la **primera** colección; la segunda quedó vacía |

Comandos/entorno: PostgreSQL 18 + pgvector 1.0.0 aislado en `127.0.0.1:55433` (base `rag_test`), embeddings deterministas de prueba de 8 dimensiones. No se usó Ollama porque `nomic-embed-text` no está descargado.

Salida reproducida:

```text
sin IDs explícitos: tras 1 ingesta=2, tras 2 ingestas=4
con IDs explícitos: tras 1 ingesta=2, tras 2 ingestas=2
```

## 4. Causa raíz

**Causa primaria:** el pipeline no pasaba identificadores explícitos al almacén vectorial. La clave primaria era un UUID aleatorio y el `chunk_id` no tenía poder de identidad sobre la fila.

**Causa secundaria (descubierta en Fase 4):** `langchain_pg_embedding.id` es una clave primaria **global** de la tabla, no por colección. Aunque se usaran IDs deterministas, dos colecciones (por ejemplo, índice original y reconstruido) con el mismo `chunk_id` colisionaban: `ON CONFLICT (id) DO UPDATE` actualizaba la fila existente sin cambiar `collection_id`. Esto invalidaba el rebuild y la separación de índices.

## 5. Impacto

- Crecimiento ilimitado del índice y del coste de recuperación.
- Contexto duplicado enviado al LLM.
- Métricas de evaluación contaminadas (el mismo chunk contado varias veces).
- Imposibilidad de reconstruir el índice sin pisar la colección anterior.
- Riesgo de mezclar embeddings de configuraciones distintas.

## 6. Corrección implementada

1. **Identidad lógica y física separadas:**
   - `chunk_id` lógico y estable: `<document_id>:c<idx:04d>` (metadato).
   - `vector_id` físico: `<index_version>:<chunk_id>` (clave primaria real).
2. **Upsert idempotente** con `add_texts(ids=[...])` (verificado `ON CONFLICT DO UPDATE`).
3. **Borrado de obsoletos** por documento tras el upsert.
4. **Poda opcional** (`--prune-removed`) para documentos ausentes del manifiesto.
5. **Manifiesto de índice** con corpus, documentos, chunking, modelo, dimensión, pipeline e índice; se guarda en `langchain_pg_collection.cmetadata` y en JSON local.
6. **Rechazo de colecciones incompatibles** o legadas con datos, sin borrarlas.
7. **Rebuild no destructivo** en `<colección>__<index_version>`.

## 7. Verificación posterior

| Verificación | Resultado |
|---|---|
| Dos ingestas idénticas (sintéticas, PostgreSQL real) | 5 → 5 filas, `documents_updated=0` |
| Dos ingestas del corpus demo (3 documentos, embeddings de prueba) | 278 → 278 filas |
| Actualización de un documento | Chunks obsoletos eliminados; solo queda la versión nueva |
| Eliminación con `--prune-removed` | Documento eliminado; los demás intactos |
| Modelo/dimensión incompatibles | `IndexCompatibilityError`; no se escribe |
| Rebuild | Ambas colecciones coexisten con sus propios registros |

Pruebas: `backend/tests/integration/test_ingestion_postgres.py` (5 passed, 1 skipped por Ollama) y `backend/tests/test_ingestion_unit.py` (18 passed).

## 8. Riesgos residuales

- La colección histórica `tutor_c` no está disponible en este entorno y no se migró: una colección legada con datos se rechaza y requiere rebuild autorizado.
- La migración de datos duplicados existentes no se ejecutó (requiere autorización).
- El retriever aún no valida los metadatos del índice al leer; queda para Fase 8.
- La verificación con embeddings reales de Ollama está bloqueada por la ausencia de `nomic-embed-text`.

## 9. Clasificación final

Defecto **High/Critical** de integridad de datos, con causa raíz demostrada experimentalmente y corrección verificada contra infraestructura real.
