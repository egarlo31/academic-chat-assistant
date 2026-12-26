# Contribuir

## Entorno

- **Despliegue:** solo Docker — `docker compose up -d --build` → <http://127.0.0.1:8080>.
- **Desarrollo:** Python 3.12 + `uv` y Node 22 en el host para suites locales (`make setup`).

## Flujo

1. Rama desde `main`: `feature/<tema>`. Nunca commits directos en `main`.
2. Antes de abrir PR: `make verify` (lint + tests + cobertura + auditorías + build + validación Compose) o, sin herramientas del host, al menos abrir el PR y dejar que CI lo verifique.
3. Cada defecto corregido debe venir con su prueba de regresión permanente y entrada en `docs/architecture/ARCHITECTURE_REVIEW.md` si es hallazgo de revisión.
4. No modifiques resultados experimentales históricos ni uses el held-out para optimizar; si cambias retrieval, evalúa en dev y conserva RRF(10) salvo evidencia contraria documentada.
5. Actualiza documentación y diagramas Mermaid afectados en el mismo PR.

## Definition of Done

Ver `AGENTS.md`. En resumen: requisitos y criterios de aceptación claros,
contratos respetados, pruebas nuevas (unitarias/integración/regresión
según aplique), cobertura sin bajar, lint/build/CI en verde, documentación
y diagramas al día, impacto en rendimiento/seguridad registrado.
