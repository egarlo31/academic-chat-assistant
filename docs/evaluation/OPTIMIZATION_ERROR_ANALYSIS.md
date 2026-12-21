# Optimization Error Analysis

- **Configuración analizada:** C candidata, Hybrid RRF(10) (`E9-H-rrf10`).
- **Comparación:** E0 baseline.
- **Dataset:** dev v1.0.0, n=64.
- **Método:** misma clasificación heurística de `ERROR_ANALYSIS.md`: si el primer chunk relevante aparece → `ranking_failure`; si el documento esperado no está en top-10 → `missing_document`; si hay un chunk adyacente → `incorrect_chunk_boundaries`; en otro caso → `within_document_retrieval_failure`.
- **Aviso:** clasificación asistida por IA, no validación humana. Las categorías no son mutuamente excluyentes.

---

## 1. Comparación de fallos (hit@3 = 0)

| Categoría | E0 baseline | C candidata | Cambio |
|---|---:|---:|---:|
| `ranking_failure` | 15 | 9 | −6 |
| `within_document_retrieval_failure` | 13 | 13 | 0 |
| `incorrect_chunk_boundaries` | 8 | 7 | −1 |
| `missing_document` | 2 | 4 | +2 |
| `annotation_coverage_limitation` | 1 | — | −1 |
| **Total** | **39** | **33** | **−6** |

La fusión reduce principalmente fallos de ranking, que es su función esperada. No reduce los fallos de recuperación dentro del documento ni los de frontera de chunk.

## 2. Fallos residuales de la candidata

### 2.1 Dentro del documento (13)

- **Evidencia:** el documento correcto aparece en top-1/2, pero ningún chunk relevante entra en top-10. Ejemplos: PTR-001, PTR-002, PTR-005, PTR-006.
- **Impacto:** el LLM recibe contexto del documento correcto pero no el pasaje que respalda la respuesta.
- **Causa probable:** manuales largos con muchas secciones semánticamente próximas; el embedding de la consulta no distingue el pasaje exacto.
- **Hipótesis:** reranking cross-encoder, chunking por secciones con preservación de definiciones, hybrid con mayor peso a términos exactos.

### 2.2 Ranking (9)

- **Evidencia:** el chunk relevante está en top-10 pero fuera de top-3. Ejemplos: TYP-004, CTL-003, MEM-001, MEM-007.
- **Impacto:** con top-k operativo 3, la evidencia queda fuera del prompt.
- **Causa probable:** ordenación imperfecta de candidatos; el chunk existe pero no en la cabeza.
- **Hipótesis:** reranking, ajuste de la constante RRF, deduplicación de candidatos.

### 2.3 Fronteras de chunk (7)

- **Evidencia:** se recupera un chunk contiguo al relevante. Ejemplos: ARR-003, STU-001, STU-002, STU-003.
- **Causa probable:** el span cruza el límite de 1000 caracteres.
- **Hipótesis:** chunking estructural (aunque E2 empeoró globalmente), mayor overlap valorado con métricas (E3 mostró que 1000/200 conserva mejor MRR).

### 2.4 Documento ausente (4)

- **Evidencia:** ARR-004, MEM-002, CMP-001, CODE-005 no tienen ningún chunk del documento esperado en top-10.
- **Causa probable:** consultas cortas/genéricas y anotación de una sola fuente; en ARR-004 la sección de arrays del manual GNU responde razonablemente.
- **Hipótesis:** ampliar fuentes anotadas por caso (dataset v1.1), filtros por metadatos cuando existan, hybrid con mejor señal léxica.

## 3. Errores que persisten con la mejor configuración

1. **Punteros y arreglos siguen en recall@5 = 0** en todas las configuraciones probadas.
2. **Manual GNU**: muchos top-1 son navegación/licencia/índice; la limpieza de boilerplate no mejoró el ranking global (E1), pero podría combinarse con secciones (no probado).
3. **Evidencia partida**: el overlap de 200 no resuelve todos los límites.
4. **Anotación única**: algunos «fallos» pueden ser evidencia alternativa válida (ARR-004, MEM-001).

## 4. Limitaciones

- No hay verificación humana de las etiquetas de error.
- Un mismo caso puede cambiar de categoría por un único chunk de diferencia.
- No se analizaron los casos que aciertan (sesgo hacia el fallo).
- n=64 y ninguna diferencia de error se ha sometido a prueba estadística.
