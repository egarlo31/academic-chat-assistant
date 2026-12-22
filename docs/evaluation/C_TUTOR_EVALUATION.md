# Benchmark del tutor de C

- **Dataset:** `evaluation/benchmark_c/cases.jsonl` — **106 casos originales**
  en 24 categorías (sintaxis, tipos, operadores, condicionales, ciclos,
  funciones, recursividad, arreglos, matrices, cadenas, punteros, punteros
  dobles, memoria dinámica, estructuras, uniones, enumeraciones, archivos,
  preprocesador, compilación, enlazado, comportamiento indefinido,
  complejidad, depuración y estándares), con dificultades basic/
  intermediate/advanced. Generador determinista: `generate_cases.py`.
- **Campos por caso:** id, categoría, dificultad, pregunta, código (si
  aplica), comportamiento/diagnóstico esperado, grupos de conceptos
  obligatorios (alternativas), afirmaciones prohibidas, evidencia
  documental del corpus demo, método de evaluación y
  `human_validation_status` (**pending en todos**).
- **Métodos deterministas:** `compile-ok`/`compile-error` se verifican con
  GCC `-fsyntax-only` en la validación del dataset (los fragmentos se
  reclasifican a `keywords`); el resto se puntúa por conceptos + ausencia
  de afirmaciones prohibidas. **No se usa otro LLM como juez.**
- **Runner:** `evaluation/runners/c_benchmark.py`
  (`--provider fake|local|groq`, `--limit N`, `--validate-only`).
  Artefactos en `reports/experiments/c_benchmark/`.

## Resultados disponibles

| Proveedor | Alcance | Resultado |
|---|---|---|
| fake (determinista) | 106 casos | Pipeline completo ejecutado (14/106 «aprobados», esperado: el fake no responde preguntas) |
| local (Qwen2.5-Coder-3B Q4_K_M) | subconjunto `--limit 20` | **13/20 correctos (65 %)**, 167 s (~8,3 s/caso, ~31 tok/s); detalle en `results_local.json` |
| groq | — | No ejecutado: sin clave/presupuesto (REM-072) |

## Limitaciones

- Validación humana pendiente en los 106 casos: los conceptos/afirmaciones
  prohibidas son una primera aproximación determinista, no verdad de oro.
- La ejecución completa (106 casos) con inferencia real aún no se ha
  realizado — solo un subconjunto de 20 con el LLM local (65 %); no se
  afirma dominio de C por parte del tutor. Repetir con
  `uv run python evaluation/runners/c_benchmark.py --provider local` (sin
  `--limit`) cuando se disponga de ventana de CPU.
- El benchmark es independiente del held-out de retrieval y no lo reutiliza.
