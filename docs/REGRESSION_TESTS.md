# Pruebas de regresión permanentes

Cada defecto corregido conserva su prueba. Procedimiento seguido en cada caso: reproducir → prueba que falla → corrección → verde + suite completa.

| Defecto | Prueba | Qué verifica |
|---|---|---|
| ACR-01 Citas borraban/aceptaban índices C como citas | `backend/tests/test_citation_regression.py` (6 casos) + propiedades en `test_properties.py` | `a[10]`, `matrix[1][2]`, `buffer[256]`, `argv[1]`, `int values [5];`, fences e inline intactos; citas válidas/consecutivas conservadas; inventadas eliminadas |
| ACR-02 Ingesta recalculaba todo (REM-078) | `test_ingestion_unit.py::test_ingesta_repetida_no_crece` reforzada + `integration/test_ingest_pg_contract.py` | 2ª pasada: `chunks_upserted == 0`, sin escrituras |
| ACR-03 Ingestas concurrentes sin protección (REM-079) | `integration/test_ingest_pg_contract.py` | Advisory lock: segunda instancia rechazada mientras la primera lo retiene |
| ACR-06 BM25 obsoleto tras re-ingesta | `test_final_system.py::test_hybrid_rebuilds_bm25_when_corpus_changes` | Al cambiar el fingerprint se reconstruye el índice |
| ACR-04/05 Proveedores/readiness | `test_llm_contract.py` | Factory sin fallback; fake/local/groq-mock cumplen contrato; health sin llamadas facturables |
| ACR-07 Diagnóstico inseguro/ausente | `test_diagnostics.py` | Compila correcto/error detectado; entrada sobredimensionada rechazada; el chat continúa si el servicio cae |
| ACR-08 Mensaje 503 en frontend | `chatClient.test.js`, `useChat.test.jsx` | 503 → mensaje comprensible sin detalle interno |
| ACR-09 `parse5`/`jsdom` vulnerables | CI `npm audit` = 0 | Dependencia fijada corregida |
