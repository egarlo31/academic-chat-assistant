# Instrucciones para agentes (y humanos) — Academic Chat Assistant

## Restricciones permanentes

- No commits/pushes/merges a `main` sin autorización expresa del usuario.
- No usar credenciales reales ni llamadas facturables (Groq) sin autorización.
- No destruir volúmenes ni colecciones históricas (`tutor_c` intacta); la activa es `tutor_c_hf_v15`.
- No modificar retrospectivamente resultados experimentales ni reutilizar el held-out para optimizar.
- RRF(10) y chunking 1000/200 se conservan salvo evidencia experimental documentada en dev.
- No debilitar pruebas para ocultar defectos; todo defecto corregido deja regresión permanente.

## Definition of Done (obligatoria)

Toda nueva funcionalidad debe:

1. Tener requisitos y criterios de aceptación definidos.
2. Respetar los contratos existentes (`LLMProvider`, `EmbeddingProvider`, `DocumentRetriever`, API REST, citas/fuentes).
3. Incluir pruebas unitarias; de integración si toca servicios reales; de regresión si corrige un defecto.
4. Mantener en verde las pruebas existentes y no bajar la cobertura (ver `docs/TESTING_STRATEGY.md`).
5. Superar `make verify` (lint, tests, cobertura, auditorías, build, Compose válido) o CI equivalente.
6. Actualizar documentación y diagramas Mermaid afectados en el mismo cambio.
7. Documentar impacto en rendimiento, memoria y seguridad cuando aplique.
8. No declarar verificado lo que solo se probó con mocks: distinguir explícitamente fake/local/real en la evidencia.

## Comandos

- Despliegue: `docker compose up -d --build` (único requisito del host: Docker).
- Verificación: `make verify`; por niveles: `make test-unit|test-contract|test-regression|test-integration|test-e2e|test-rag|test-llm`.
- Diagnóstico C: perfiles `diagnostics` (gcc aislado) y `local-llm` (llama.cpp) de Compose, desactivados por defecto.
