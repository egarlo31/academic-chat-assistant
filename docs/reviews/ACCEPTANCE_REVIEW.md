# Acceptance Review — Academic Chat Assistant

- **Fecha:** 2026-12-21
- **Rama:** `feature/project-completion` (sin commits ni pushes; `main` en `4a83d67`)
- **Modo:** ejecución integral autónoma autorizada (sin microfases). Restricciones cumplidas:
  held-out evaluado una sola vez tras congelar la selección; ninguna anotación modificada;
  protocolo de reranking pre-registrado no alterado; sin APIs de pago consumidas.

## Veredicto: CONDITIONAL PASS

El sistema es funcional, reproducible, probado y documentado, y la selección de
configuración está sustentada experimentalmente. No procede PASS pleno porque:
(1) los objetivos de calidad de retrieval definidos en la Fase 2/3 no se alcanzan
(R@5 ≥ 0.70, Hit@5 ≥ 0.75, MRR ≥ 0.55); (2) la generación real (A/B/C con Groq)
no se ha medido por falta de presupuesto autorizado (REM-072); (3) el ground
truth carece de validación humana (REM-073).

## 1. Requisitos funcionales

| Requisito | Estado | Evidencia |
|---|---|---|
| Chat RAG en C con fuentes | Verificado | `POST /api/v1/chat` → respuesta + sources + citations; E2E real |
| Ingesta idempotente y trazable | Verificado | Pipeline por manifiesto; integración PG real (5 passed) |
| Retrieval híbrido RRF(10) en producción | Verificado | `HybridRetriever`; E2E contra pgvector + Ollama reales |
| Citas verificables | Verificado (con doble LLM) | Contexto numerado + validador; precisión con LLM real pendiente (REM-072) |
| Contexto conversacional | Verificado | `history` opcional, presupuestos, reformulación; segundo turno en E2E |
| Abstención sin evidencia | Verificado | Tests unitarios; calibración documentada en el threat model |
| Salud/readiness | Verificado | `/health`, `/ready` con ping (tests) |
| Despliegue reproducible | Verificado localmente | `docker build` OK ×2; compose levantado (health/ready/frontend 200; chat 502 solo por clave Groq dummy) |

## 2. Calidad y rendimiento (evidencia experimental)

| Split | Configuración | Hit@3 | R@5 | MRR | p95 |
|---|---|---:|---:|---:|---:|
| Dev (64) | E0 dense | 0.391 | 0.508 | 0.373 | 38.8 ms |
| Dev (64) | **RRF(10) final** | 0.484 | 0.578 | 0.394 | 39.4 ms |
| Held-out (20) | **RRF(10) final** | 0.60 | 0.65 | 0.535 | 44.1 ms |

- Objetivos de calidad: **no alcanzados** en dev ni en held-out (ver §Veredicto).
- Latencia y Document Recall@5: cumplidos en ambos splits.
- Reranking (E11, protocolo pre-registrado): **rechazado** — ΔHit@3 −0.031
  [−0.109, +0.047] y ~588 ms de reranking ≫ presupuesto. Pool-10 exploratorio: sin ganancia.
- Generación/judge: **no ejecutados** (REM-072).

## 3. Pruebas ejecutadas (2026-12-21)

| Suite | Resultado |
|---|---|
| `uv run pytest -q` (unitarias/API herméticas) | **157 passed**, 9 deselected |
| Frontend `npm run test:run` | **53 passed** |
| Lint Ruff + ESLint, `npm run build` | OK |
| Integración `-m integration` (PG18+pgvector, embeddings dobles 8d) | 5 passed |
| Ollama/E2E `-m ollama` (embeddings reales 768d; incluye E2E HTTP→híbrido→PG→Ollama) | 3 passed |
| `pip-audit` | 0 vulnerabilidades (105 paquetes) |
| `npm audit --omit=dev` | 0 vulnerabilidades (6 en devDependencies, ya justificadas) |

Nota: las suites de 8 y 768 dimensiones deben correr en invocaciones separadas
(`langchain-postgres` fija la dimensión de tabla por proceso).

## 4. Tickets (77)

VERIFIED 29 · IMPLEMENTED 8 · IN PROGRESS 5 · CLOSED 6 · DEFERRED 2 · **OPEN 23** · **BLOCKED 4**.
Detalle y evidencia por ticket: `docs/project/REMEDIATION_TRACKER.md`.
Bloqueados reales: REM-065/066 (migración legada, requiere autorización destructiva),
REM-072 (presupuesto Groq), REM-073 (persona revisora).

## 5. Limitaciones conocidas

- Calidad de retrieval por debajo de los objetivos; el techo del pool en dev es
  Hit@3 0.781 y los fallos restantes son de corpus/chunking (14/64 fuera del pool).
- Sin medición de generación real ni de precisión de citación con el LLM real.
- Ground truth single-span sin validación humana; corpus demo de 10 documentos.
- BM25 en memoria por proceso (válido a escala demo); sin autenticación en v1.
- Licencia del proyecto sin decidir (D8); CI definida pero no ejecutada en GitHub (sin push).

## 6. Reproducibilidad

- Dependencias fijadas: `uv.lock` (verificado con `uv sync --frozen`), `package-lock.json`.
- Corpus demo reconstruible con hash (`make fetch-corpus`); índice reconstruible (`make ingest`, idempotente).
- Experimentos con artefactos versionables en `reports/experiments/` (config, por consulta, métricas, metadatos con commit y code_hash).
- Held-out: una única evaluación final registrada en `docs/evaluation/HELDOUT_FINAL_EVALUATION.md`;
  ningún ajuste posterior puede justificarse con ese split.

## 7. Recomendación

**CONDITIONAL PASS.** Para PASS pleno faltan, por orden: (1) autorizar el presupuesto
de generación A/B/C y medir calidad de respuesta y citación con el LLM real;
(2) validación humana de una muestra del ground truth e instrumento multi-span v2;
(3) ampliar corpus/chunking para cerrar la brecha de Recall@5 — aceptando que el
techo actual del pool lo impide sin cambios de corpus. Commits/push quedan pendientes
de autorización expresa (restricción vigente durante todo el trabajo).

---

## Addendum de estabilización (2026-12-21)

**Veredicto: CONDITIONAL PASS** (se conserva; no procede PASS pleno).

Mejoras verificadas en esta pasada (detalle en `docs/architecture/ARCHITECTURE_REVIEW.md` y `docs/TEST_MATRIX.md`):

- Validador de citas ya no altera código C (regresiones + propiedades).
- Ingesta incremental real: segunda pasada sin cambios = 0 upserts (0,225 s frente a 341 s) y advisory lock contra ingestas concurrentes (REM-078/079 VERIFIED).
- Proveedores LLM desacoplados: Groq (defecto), local llama.cpp y fake determinista, sin fallback; readiness distingue degradado sin llamadas facturables.
- Servicio aislado de diagnóstico C (gcc `-fsyntax-only`) integrado opcionalmente y etiquetado como verificado.
- BM25 con refresco por fingerprint; benchmark del tutor de C (106 casos, 24 categorías) con validación determinista; LLM local ejecutado en subconjunto (13/20, 65 %).
- 188 tests backend + 54 frontend en verde; cobertura medida (backend líneas 82,0 % / ramas 69,6 %; frontend líneas 91,5 %) todavía por debajo de los objetivos 85/80 del backend.

Pendiente para PASS pleno: (1) REM-072, generación real con Groq (sin clave ni presupuesto; el local es funcional pero su evaluación completa y la validación humana del benchmark están pendientes); (2) objetivos de calidad de retrieval (REM-075) y resto de limitaciones ya documentadas; (3) cerrar la distancia de cobertura del backend. La deuda restante está en `docs/project/TECHNICAL_DEBT.md`.
