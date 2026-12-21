# Evaluation Methodology

- **Versión:** 1.0.0 (2026-12-21)
- **Implementación:** `evaluation/metrics/`, `evaluation/dataset/`, `evaluation/runners/`
- **Datos:** `evaluation/datasets/{dev,heldout}.jsonl`

---

## 1. Alcance

Se evalúan por separado seis dimensiones:

1. Calidad de recuperación documental (retrieval).
2. Calidad de generación.
3. Calidad de citación.
4. Rendimiento del sistema.
5. Robustez.
6. Comportamiento ante fallos.

Una métrica de una dimensión no se usa como evidencia de otra. En particular, una recuperación correcta no demuestra una respuesta correcta, y una respuesta fluida no demuestra fundamentación.

## 2. Definiciones de retrieval

### 2.1 Qué es un resultado relevante

- **Nivel chunk:** un chunk indexado es relevante si su rango de caracteres solapa un `evidence_span` anotado en el documento, para la configuración de chunking evaluada (`evaluation/dataset/evidence.py`).
- **Nivel documento:** un documento es relevante si aparece en `relevant_document_ids`.
- La relevancia se anota sobre el texto del documento, no sobre un chunk concreto. Los `relevant_chunk_ids` se **derivan** para cada configuración, de modo que comparar estrategias de chunking no favorece a ninguna.
- Si un span no puede localizarse en el documento, se intenta un emparejamiento parcial por el mayor fragmento común (≥40 caracteres) para citas que cruzan límites de bloque; si tampoco se localiza, la derivación falla. No se marca un chunk por aproximación.
- Este fallback es una mejora del **instrumento** de evaluación, no del retrieval, y se documenta como tal.

### 2.2 Deduplicación

- En `retrieved`, los IDs repetidos se colapsan conservando la primera posición.
- Para métricas a nivel documento se deduplican los chunks por `document_id`, conservando el primer rango.
- Un mismo documento puede aportar varios chunks; a nivel documento cuenta una sola vez.

### 2.3 Consultas sin evidencia

Si `relevant` está vacío (casos `unanswerable`, `out_of_domain`, `ambiguous`), las métricas dependientes de evidencia devuelven `None` y se excluyen de los agregados. Se cuentan por separado y se documenta su número. No se les asigna un cero artificial.

### 2.4 Varios fragmentos relevantes

`Recall@k` usa el conjunto completo de chunks relevantes. `nDCG@k` usa ganancias binarias (1 si el chunk es relevante) e IDCG con `min(|relevant|, k)` ganancias ideales.

### 2.5 Comparación entre configuraciones de chunking

- **Métrica primaria de comparación:** document-level (independiente de la granularidad del chunk).
- **Métrica secundaria:** chunk-level, interpretada con cautela: con chunks más pequeños es más fácil que un top-k cubra evidencia, y `Precision@k` baja mecánicamente al crecer el número de chunks.
- Cada configuración debe derivar sus propios `relevant_chunk_ids` y quedar registrada en el manifiesto de índice.

### 2.6 Fórmulas

Con `top_k` la lista deduplicada truncada a `k`, `Rel` el conjunto relevante:

```text
Precision@k = |top_k ∩ Rel| / k
Recall@k    = |top_k ∩ Rel| / |Rel|
Hit@k       = 1 si |top_k ∩ Rel| > 0, 0 en otro caso
MRR         = 1 / rango del primer relevante (0 si no aparece)
DCG@k       = Σ_{i=1..k} rel_i / log2(i + 1)
nDCG@k      = DCG@k / IDCG@k
```

`Precision@k` divide entre `k`, no entre `min(k, |retrieved|)`: un sistema que devuelve menos de `k` resultados se penaliza. Se documenta para evitar comparaciones engañosas.

## 3. Métricas de generación

### 3.1 Deterministas

| Métrica | Definición | Limitación |
|---|---|---|
| Citation Accuracy | Fracción de `[n]` citados que existen en el contexto | No verifica que la fuente respalde la afirmación |
| Citation Completeness | Fracción de fuentes obligatorias citadas | Depende de una anotación de fuentes esperadas |
| Abstention Accuracy | Acierto al abstenerse en casos sin evidencia o al responder en casos con evidencia | Binaria; no mide matiz |
| Version Compatibility | Heurística: si el caso fija estándar, la respuesta lo menciona o reconoce no poder confirmarlo | No demuestra corrección técnica |

### 3.2 Con juicio (LLM-as-a-Judge o humano)

Métricas: Technical Correctness, Faithfulness, Groundedness, Answer Relevancy, Citation Accuracy/Completeness, Educational Usefulness, Abstention Accuracy, Version Compatibility.

- Rúbricas 0-5 en `evaluation/metrics/generation.py`.
- El judge debe registrar modelo, versión, temperatura, prompt y configuración.
- Su concordancia con una muestra humana debe medirse antes de usarlo como evidencia.
- Un score de judge **no** se presenta como verdad absoluta ni como única evidencia de exactitud técnica.
- No se ejecutaron llamadas al judge en esta fase.

### 3.3 Citación

- `citation_accuracy` a nivel de número: existe en el contexto.
- `citation_completeness`: cobertura de fuentes esperadas.
- La validación de que la fuente respalde la afirmación requiere revisión humana o judge validado.

## 4. Métricas operacionales

- Latencia por consulta medida con `time.perf_counter()` alrededor de `retrieve()`; en evaluación de generación se medirá retrieval y generación por separado.
- Agregados: media, p50, p95 y p99 por interpolación lineal, máximo, n.
- Tokens de entrada/salida: conteo real cuando el proveedor lo devuelva; estimación documentada cuando no.
- Errores, reintentos y tasa de éxito: se registran por caso.
- Coste: solo si hay precios verificables; no se inventa.

Las latencias de componentes simulados (`FakeVectorStore`, cliente Groq falso) se etiquetan como tales y no se extrapolan al sistema real.

## 5. Robustez y comportamiento ante fallos

- Injection: se evalúa que el contenido recuperado no cambie instrucciones ni revele secretos.
- Entradas largas: validación 1..4000 y truncado de historial.
- Dependencias caídas: 503/504 controlados, no 500.
- Evidencia insuficiente: abstención o marca explícita.
- Documentación contradictoria: conservar referencias y no fusionar afirmaciones incompatibles.

## 6. Agregación e incertidumbre

- Media y desviación estándar por grupo (global, categoría, dificultad, configuración, split).
- Intervalo de confianza al 95 % con aproximación normal (`1.96 · s/√n`). Es indicativo con n pequeño.
- No se comparan dos configuraciones como «mejores» si sus intervalos se solapan ampliamente y la diferencia no tiene un criterio de decisión predefinido.
- La prueba celebrada es el split de desarrollo; el held-out se reserva para una evaluación final.

## 7. Limitaciones documentadas

- Muestra pequeña (64 casos evaluables en dev, 20 held-out).
- Anotación asistida por IA, sin validación de experto humano.
- Un solo span/fuente por caso en la mayoría de los casos.
- Corpus de demostración, no el corpus histórico completo.
- Generación y judge no ejecutados: requieren autorización de gasto.
- El corpus no incluye el estándar ISO C completo por restricciones de licencia.

## 8. Criterios de aplicación

Una métrica se reporta solo si:

1. su entrada existe y está verificada;
2. su definición está documentada aquí;
3. el artefacto de la ejecución la contiene junto con su configuración;
4. no se usa para tomar una decisión sobre held-out.

Si falta cualquiera, se reporta como `n/a` con la razón.
