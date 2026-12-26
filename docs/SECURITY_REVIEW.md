# Revisión de seguridad — 2026-12-21

## Hallazgos revisados

| Área | Estado | Evidencia |
|---|---|---|
| Secretos | Sin secretos en repo/imágenes/logs: `.env` ignorado, redacción en logging (`RedactingFormatter`), claves solo por entorno | `settings.py`, `.gitignore`, escaneo del diff |
| Dependencias | `pip-audit` sin vulnerabilidades; `npm audit` 0 (jsdom actualizado a ^31 por `parse5`, ACR-09) | CI + comandos locales |
| Entradas | Validación Pydantic en API (422), límites de historial/contexto, rate-limit por IP opcional | suites de rutas |
| CORS | Cerrado por defecto (`CORS_ALLOW_ORIGINS` vacío = sin CORS cross-origin) | `main.py` |
| Markdown/HTML | El frontend renderiza Markdown propio con `sanitizeUrl` (bloquea `javascript:` etc.); sin `dangerouslySetInnerHTML` | `frontend/src/utils/markdown.js` + tests |
| Contenedores | Servicios con usuario no root (backend/diagnostics), `diagnostics` read_only + `cap_drop: ALL`, PG solo en loopback, límites de recursos | `docker-compose.yml`, Dockerfiles |
| Diagnóstico C | Sin ejecución del código del usuario, sin shell, tmp privado, env mínimo, timeout y topes de tamaño/salida, sin BD ni secretos en su entorno | `backend/app/diagnostics/cdiag.py` |
| Prompt injection desde corpus | El contexto recuperado va delimitado y numerado; el system prompt separa instrucciones de documentos | `ContextBuilder`, threat model |
| Proveedores | Sin fallback automático entre proveedores LLM; errores tipados sin filtrar secretos ni trazas al usuario | `factory.py`, rutas chat |
| Health checks | `/ready` no realiza llamadas facturables (Groq: solo configuración; local: `GET /health`) | `ChatService.ready`, `LocalLLMProvider.health` |

## Riesgos residuales

- El corpus demo se descarga de fuentes oficiales y se verifica por SHA-256; un manifiesto comprometido sigue siendo un riesgo de integridad de contenido (mitigado por hashes fijados en el manifiesto versionado).
- El servicio `llm` local escucha en loopback sin API key (solo despliegue local); no publicar en Internet tal cual.
- `POSTGRES_PASSWORD` por defecto de desarrollo en Compose: cambiarla en cualquier despliegue expuesto (documentado).
