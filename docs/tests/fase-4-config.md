# Plan y Reporte de Pruebas — Fase 4 (Configuración Tipada, Redacción de Logs y Resiliencia)

- **Sistema:** Academic Chat Assistant (Tutor de Programación en C)
- **Módulos Evaluados:** `backend/app/config/settings.py`, `backend/app/rag/retriever.py`, `backend/main.py`, `scripts/spike_phase0.py`
- **Suite Automatizada:** `backend/tests/test_fase4_config.py`
- **Responsable:** Gabriel Guerra Ruiz
- **Fecha de ejecución:** 5 de diciembre de 2026

## 1. Evidencia del Spike y Justificación Técnica (`F4-05`)

Se ejecutó `scripts/spike_phase0.py` apuntando `POSTGRES_PORT=59999` (sin servicio PostgreSQL escuchando) para observar el comportamiento real del arranque y manejo de conexiones:

```text
== Fase 0: spike experimental ==
1. Creación del motor async con la URL actual:
   OK dialect=postgresql driver=psycopg
2. Arranque con PostgreSQL no disponible (retriever real):
2026-12-05 19:41:10,301 [INFO] main: ChatService, GroqProvider y PostgresRetriever inicializados correctamente.
2026-12-05 19:41:10,311 [INFO] httpx2: HTTP Request: GET http://testserver/health "HTTP/1.1 200 OK"
2026-12-05 19:41:10,313 [INFO] main: Cliente de Groq cerrado.
2026-12-05 19:41:10,313 [INFO] main: Conexiones del retriever PostgreSQL cerradas.
   OK health=200
   logs contienen la contraseña: False
3. Arranque con fallo en la construcción del retriever:
2026-12-05 19:41:10,592 [INFO] main: Cliente de Groq cerrado.
   ERROR RuntimeError: retriever no disponible (spike)
4. La URL construida contiene la contraseña:
   True (no implica que se registre en logs)
== Fin del spike ==