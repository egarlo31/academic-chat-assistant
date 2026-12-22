# Deuda técnica restante

| ID | Deuda | Impacto | Mitigación actual / siguiente paso |
|---|---|---|---|
| REM-072 | Generación real con Groq sin ejecutar (sin clave/presupuesto) | La calidad de generación y citación con LLM real sigue sin medir | Proveedor local disponible como alternativa; ejecutar A/B con presupuesto aprobado |
| REM-078 | Ingesta Docker recalculaba embeddings aunque nada cambiara (~6 min CPU) | Arranques lentos al recrear `ingest` | RESUELTO (VERIFIED): skip por documento sin cambios en el pipeline (0 upserts, 0,225 s en contenedor); mejora menor opcional: skip total a nivel de servicio |
| REM-079 | Ingestas concurrentes: lock implementado, sin límite fino de memoria por lote | Posible OOM con ejecuciones simultáneas fuera de Compose | RESUELTO (VERIFIED): advisory lock por colección activo; ajustar batch/límites según perfil de memoria si el corpus crece |
| TD-01 | Mutation testing no adoptado | Las métricas de cobertura pueden ocultar aserciones débiles | Diferido: Hypothesis cubre invariantes críticas; evaluar `mutmut` sobre citas/RRF cuando la suite crezca |
| TD-02 | Benchmark C sin validación humana (106/106 pending) y ejecución real completa pendiente | Puntuación determinista aproximada, no verdad de oro | Subconjunto con LLM local ejecutado; revisión humana y corrida completa con proveedor real |
| TD-03 | E2E con Playwright no adoptado | UX visual no cubierta por navegador real | E2E determinista HTTP vía Nginx con fake; Playwright como paso futuro justificado |
| TD-04 | BM25 en memoria construido desde la colección completa | Coste al crecer el corpus | Refresco por fingerprint ya implementado; persistir índice si el corpus crece órdenes de magnitud |
| TD-05 | Diagnóstico C no invocado automáticamente por defecto | La evidencia de compilador no acompaña cada respuesta con código | Integración opcional implementada (`C_DIAGNOSTICS_URL`); activación por defecto tras validar latencia en despliegue real |
| TD-06 / REM-080 | Invalidación BM25 solo por conteo de fragmentos: si cambia el contenido sin cambiar el número de chunks, el fingerprint no detecta el cambio y el índice BM25 queda obsoleto hasta reiniciar el backend | Recuperación léxica desactualizada en ese caso concreto (la densa sí se actualiza al no depender de caché en proceso) | Pendiente registrado 2026-12-21: fingerprint por contenido (p. ej. max(content_hash)/agregado de hashes) o TTL forzado; sin prisa mientras la ingesta en caliente sea excepcional |
