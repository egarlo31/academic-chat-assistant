# Corpus Specification — Documentación C

- **Alcance:** exclusivamente lenguaje C (decisión D1, v1.0.0).
- **Versión del manifiesto de demostración:** `demo-2026-12-20`.
- **Manifiesto:** `data/manifests/corpus.demo.json`.
- **Fecha de revisión:** 2026-12-20.

---

## 1. Objetivo

Definir qué documentación puede formar parte del corpus del asistente, cómo se revisa, cómo se registra su procedencia y cómo se obtiene de forma reproducible sin redistribuir material restringido.

## 2. Criterios de selección

1. **Confiabilidad:** documentación oficial del estándar, del compilador, de la biblioteca estándar o del sistema operativo; o material técnico de calidad verificable.
2. **Relevancia para C:** debe tratar el lenguaje C, su biblioteca, sus compiladores o su comportamiento.
3. **Verificabilidad:** contenido contrastable con el estándar o con implementaciones de referencia.
4. **Vigencia:** se prefiere documentación actual; si es histórica, se declara versión/estándar.
5. **Licencia:** compatible con el uso local y con la política de la sección 3.
6. **Integridad:** el archivo descargado se verifica por SHA-256.

## 3. Política de licencias

| Categoría | Ejemplos | Uso permitido |
|---|---|---|
| Compatible para corpus activo | GFDL (con aviso), Apache-2.0 WITH LLVM-exception, CC-BY-SA 4.0 (con atribución), dominio público/CC0 | Indexar localmente; el archivo no se versiona si es grande o restringido |
| Referencia únicamente | ISO/IEC 9899 (copyright ISO), POSIX (The Open Group), documentación con redistribución restringida | Se enlaza y se consulta; **no se descarga ni se indexa** sin autorización |
| Incompatible / desconocida | Sin licencia clara o que prohíba el uso | Excluida |

Reglas:

- La licencia se verifica en la propia fuente antes de aprobar un documento.
- Cuando no sea posible redistribuir, se usa manifiesto + URL + hash de referencia y obtención autorizada.
- No se incorporan documentos con licencias incompatibles.
- El corpus descargado vive en `data/` (ignorado por Git); solo los manifiestos se versionan.

## 4. Fuentes aprobadas para el corpus de demostración

| document_id | Título | Editor | Licencia | Tamaño |
|---|---|---|---:|
| `gnu-c-reference-manual` | GNU C Reference Manual | Free Software Foundation | GFDL-1.3-or-later | 368,878 B |
| `gcc-standards` | Standards (GCC Manual) | Free Software Foundation | GFDL-1.3-or-later | 28,590 B |
| `gcc-c-dialect-options` | C Dialect Options (GCC Manual) | Free Software Foundation | GFDL-1.3-or-later | 37,294 B |
| `gcc-link-options` | Link Options (GCC Manual) | Free Software Foundation | GFDL-1.3-or-later | 34,096 B |
| `clang-ubsan` | UndefinedBehaviorSanitizer | LLVM Project | Apache-2.0 WITH LLVM-exception | 85,459 B |
| `glibc-basic-allocation` | Basic Allocation (glibc Manual) | Free Software Foundation | GFDL-1.3-or-later | 5,819 B |
| `glibc-malloc-examples` | Malloc Examples (glibc Manual) | Free Software Foundation | GFDL-1.3-or-later | 5,975 B |
| `glibc-freeing-after-malloc` | Freeing after Malloc (glibc Manual) | Free Software Foundation | GFDL-1.3-or-later | 9,489 B |
| `glibc-string-length` | String Length (glibc Manual) | Free Software Foundation | GFDL-1.3-or-later | 10,432 B |
| `glibc-formatted-output-basics` | Formatted Output Basics (glibc Manual) | Free Software Foundation | GFDL-1.3-or-later | 6,320 B |

Total: **10 documentos activos, 592,352 bytes**, **360 chunks** con la configuración de línea base. Los SHA-256 de cada documento están en `data/manifests/corpus.demo.json`.

Observaciones:

- Son fuentes oficiales y pequeñas; no constituyen una descarga masiva.
- Las licencias GFDL/Apache permiten la distribución con condiciones; aun así los archivos no se versionan.
- La cobertura por dominio y sus huecos se documentan en `CORPUS_COVERAGE.md`.
- Los embeddings reales (`nomic-embed-text`, 768d) y el índice baseline se verificaron en la Fase 2.

## 5. Fuentes de referencia (no incluidas)

| Fuente | Motivo | Estado |
|---|---|---|
| ISO/IEC 9899 (C17/C23) | Copyright ISO; no redistribuible libremente | Referencia bibliográfica; no se descarga |
| POSIX.1-2024 (The Open Group) | Redistribución restringida | Entrada inactiva en el manifiesto con URL verificada |
| cppreference (sección C) | CC-BY-SA 4.0; candidata | No incluida en esta fase |
| GCC manual | GFDL | Incluido parcialmente: `standards`, `C dialect options`, `link options` |
| Clang Diagnostics Reference | Apache-2.0 WITH LLVM-exception; candidata | No incluida en esta fase |
| glibc manual completo | GFDL; extenso | Incluidas 5 secciones (memoria, string, printf) |

## 6. Esquema del manifiesto

Cada documento declara:

`document_id`, `title`, `publisher`, `source_url`, `document_version`, `retrieval_date`, `document_hash`, `file_type`, `language`, `language_standard`, `compiler`, `compiler_version`, `license`, `redistribution_allowed`, `review_status`, `relative_path`, `active`, `notes`.

Política de valores:

- Desconocido → `null`.
- No aplica → `null` con nota si puede confundirse.
- Nunca se inventan versión, página, sección, estándar ni compilador.
- `language` es `C` por alcance.

## 7. Metadatos de chunk

Además de los del manifiesto, cada chunk registra: `chunk_id`, `chunk_index`, `content_hash`, `start_offset`, `end_offset`, `page` (si el loader la aporta), `section` (si el loader la aporta), `title`, `source` (compatibilidad con `RetrievedChunk`), `embedding_model`, `embedding_dimension`, `chunking_configuration`, `ingestion_timestamp`.

## 8. Procedimiento de revisión

1. Identificar la fuente y su licencia.
2. Descargar solo el documento necesario.
3. Calcular SHA-256 y registrarlo.
4. Revisar relevancia técnica, vigencia, estándar y posibles contradicciones.
5. Registrar `review_status` (`pending` → `approved`/`rejected`).
6. Aprobar solo si la licencia y la calidad son aceptables.
7. Ejecutar la ingesta; los `pending` se omiten.

## 9. Obtención y verificación

```sh
uv run python scripts/fetch_demo_corpus.py
# Hosts con IPv6 defectuoso (p. ej. gnu.org en algunas redes):
uv run python scripts/fetch_demo_corpus.py --ipv4
```

El script:

- lee únicamente documentos activos del manifiesto;
- descarga uno a uno desde la URL declarada, con reintentos acotados;
- verifica el SHA-256 antes de escribir;
- no sobrescribe un archivo con hash distinto sin `--force`;
- no versiona los documentos en Git.

Si el host resuelve a IPv6 y la conexión se reinicia, `--ipv4` intenta IPv4 primero.

## 10. Limitaciones

- No se dispone del corpus histórico del proyecto; no se reconstruye ni se presenta como equivalente.
- Los embeddings reales se verificaron con `nomic-embed-text` (768d) en la Fase 2; el corpus demo está indexado en una colección aislada.
- La cobertura es limitada y no representa todo el lenguaje C (ver `CORPUS_COVERAGE.md`).
- Algunas fuentes oficiales cambian con el tiempo; el hash detecta cambios, pero exige actualizar el manifiesto.

## 11. Plan de ampliación

1. Añadir documentación de biblioteca estándar (stdio, stdlib, string, math, time, limits, stdint) y diagnósticos de compilador.
2. Evaluar cppreference con atribución CC-BY-SA.
3. Incorporar estándar C solo si se obtiene una copia autorizada.
4. Etiquetar `language_standard`, `compiler` y `compiler_version` cuando la fuente lo declare.
5. Revisar el corpus con el framework de evaluación (Fase 2) y congelar cada versión antes de experimentos.
