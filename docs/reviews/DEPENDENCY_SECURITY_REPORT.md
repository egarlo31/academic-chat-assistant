# Dependency Security Report

- **Fecha:** 2026-12-20
- **Rama:** `feature/project-completion`
- **Alcance:** dependencias Python y Node.js del repositorio `academic-chat-assistant`
- **Comandos usados:** `npm audit`, `npm audit --omit=dev`, `npm ls`, `pip check`, `uv lock`
- **Restricción respetada:** no se ejecutó `npm audit fix --force`.

---

## 1. Resumen

| Ecosistema | Vulnerabilidades | Exposición de producción | Estado |
|---|---:|---|---|
| Frontend (npm) | **6** (3 moderate, 3 critical) | **0** (`npm audit --omit=dev`: 0) | Mitigadas + justificadas (upgrade mayor pendiente) |
| Backend (Python/uv) | 0 reportadas por `pip check` | Runtime | Lockfile creado (`uv.lock`) |

Todas las vulnerabilidades npm están en `devDependencies` o son transitivas de ellas (`vite`, `vitest`, `esbuild`, `tinypool`, `@vitest/mocker`, `vite-node`). El bundle de producción contiene solo React y código propio; `npm audit --omit=dev` no reporta ninguna.

> Limitación: `pip check` valida consistencia de dependencias, no vulnerabilidades. No se ejecutó un escáner de CVEs de Python (p. ej. `pip-audit`) en esta fase; queda como pendiente para la Fase 9/12.

---

## 2. Inventario de vulnerabilidades npm

Versiones instaladas antes de la remediación:

```text
vite@5.4.21 · vitest@2.1.9 · vite-node@2.1.9 · @vitest/mocker@2.1.9
tinypool@1.1.1 · esbuild@0.21.5
```

### VULN-01 · tinypool

| Campo | Valor |
|---|---|
| Identificadores | GHSA-5gmw-xhrv-c9v3 · GHSA-85c8-ppgw-ccpr |
| Dependencia afectada | `tinypool` |
| Tipo | Transitiva (`vitest` → `tinypool`) |
| Severidad | **Critical** |
| Rango afectado | `<=2.1.0` y `<2.1.2` (instalada: `1.1.1`) |
| Exposición real | Herramienta de workers de Vitest, solo en desarrollo/CI. No se incluye en el build de producción. |
| Remediación | Actualizar `vitest` (arrastra tinypool corregido). El fix indicado es `vitest@5.1.2`. |
| Riesgo de regresión | Alto: salto mayor de Vitest 2 → 5. |

### VULN-02 · vite

| Campo | Valor |
|---|---|
| Identificadores | GHSA-p4f5-76q4-ffq7 (critical) y otros 8 avisos (high/moderate/low) |
| Dependencia afectada | `vite` |
| Tipo | **Directa** (`devDependencies`) |
| Severidad | **Critical** |
| Rango afectado | `<=6.4.5` (instalada: `5.4.21`) |
| Exposición real | Dev server / preview server. El aviso crítico requiere que el servidor esté expuesto a la red. El proyecto lo iniciaba en `0.0.0.0`; **se cambió el valor por defecto a `127.0.0.1`** con override explícito `VITE_DEV_HOST`. |
| Remediación | `vite@8.4.4` (salto mayor) + `@vitejs/plugin-react` compatible. |
| Riesgo de regresión | Alto: Vite 8 exige Node moderno (disponible: 22) y puede requerir ajustes de configuración/plugins. |

### VULN-03 · vitest

| Campo | Valor |
|---|---|
| Identificadores | GHSA-5xrq-8626-4rwp (critical), GHSA-82fw-gwwq-j7x9 (moderate) + transitivas |
| Dependencia afectada | `vitest` |
| Tipo | **Directa** (`devDependencies`) |
| Severidad | **Critical** |
| Rango afectado | `<=4.1.10` (instalada: `2.1.9`) |
| Exposición real | Runner de pruebas y su UI opcional. El proyecto no usa `--ui`; solo se ejecuta en desarrollo/CI. |
| Remediación | `vitest@5.1.2` (salto mayor). |
| Riesgo de regresión | Alto: cambios de API/config entre majors; validar con la suite (52 tests) y el build. |

### VULN-04 · @vitest/mocker

| Campo | Valor |
|---|---|
| Identificadores | GHSA-82fw-gwwq-j7x9 · GHSA-qxg6-89mg-rqv8 |
| Dependencia afectada | `@vitest/mocker` |
| Tipo | Transitiva (`vitest`) |
| Severidad | Moderate |
| Rango afectado | `>=2.1.0 <4.1.11` / `>=2.1.0-beta.7 <4.1.12` (instalada: `2.1.9`) |
| Exposición real | Mocks de pruebas; requiere ejecutar la suite con contenido no confiable. |
| Remediación | Se corrige al actualizar `vitest`. |
| Riesgo de regresión | Medio (incluido en el salto de Vitest). |

### VULN-05 · esbuild

| Campo | Valor |
|---|---|
| Identificador | GHSA-67mh-4wv8-2f99 |
| Dependencia afectada | `esbuild` |
| Tipo | Transitiva (`vite`) |
| Severidad | Moderate |
| Rango afectado | `<=0.24.2` (instalada: `0.21.5`) |
| Exposición real | Servidor de desarrollo de Vite: una web maliciosa podría enviar peticiones y leer respuestas. Mitigado al escuchar en loopback. |
| Remediación | Se corrige al actualizar `vite`. |
| Riesgo de regresión | Medio (incluido en el salto de Vite). |

### VULN-06 · vite-node

| Campo | Valor |
|---|---|
| Dependencia afectada | `vite-node` |
| Tipo | Transitiva (`vitest`) |
| Severidad | Moderate |
| Rango afectado | `<=2.2.0-beta.2` (instalada: `2.1.9`) |
| Exposición real | Ejecución de módulos en tests; no en producción. |
| Remediación | Se corrige al actualizar `vitest`. |
| Riesgo de regresión | Medio (incluido en el salto de Vitest). |

---

## 3. Mitigación aplicada en esta fase

1. **Dev/preview server en loopback por defecto.** `frontend/vite.config.js` usa `127.0.0.1` salvo `VITE_DEV_HOST` explícito; `package.json` ya no fuerza `--host 0.0.0.0`. Esto reduce directamente la exposición del aviso crítico GHSA-p4f5-76q4-ffq7.
2. **Sin `npm audit fix --force`.** No se introdujo una actualización mayor no verificada.
3. **Lockfile válido.** `npm ci` reinstala exactamente las versiones auditadas y la suite/build pasan.
4. **Registro de la línea base.** Las versiones afectadas quedan documentadas para comparar después del upgrade.

---

## 4. Justificación de la remediación diferida

La corrección real exige un salto mayor coordinado:

```text
vite 5.4.21 → 8.4.4
vitest 2.1.9 → 5.1.2
@vitejs/plugin-react 4.7.0 → versión compatible con Vite 8
jsdom / testing-library → revisar compatibilidad
```

Se difiere porque:

- **No hay exposición de producción**: el bundle no contiene Vite/Vitest y `npm audit --omit=dev` reporta 0.
- El riesgo residual se concentra en el dev server, ya limitado a loopback.
- Un salto de tres majors simultáneos puede romper la suite y el build, y la Fase 1 no debe mezclar cambios de toolchain no verificados con la línea base.
- La actualización debe hacerse en una tarea dedicada, con ejecución completa de Vitest, build y verificación visual.

**Plan de remediación propuesto (Fase 9/12):** crear una rama/tarea específica, actualizar Vite y Vitest juntos, resolver `@vitejs/plugin-react`, ejecutar `npm ci`, `npm run lint`, `npm run test:run`, `npm run build` y `npm audit`; si algo falla, conservar la versión actual y documentar la excepción con fecha de revisión.

---

## 5. Dependencias Python

- `uv lock` resolvió **88 paquetes** y `uv sync` los instaló sobre Python 3.12.13.
- `pip check`: **No broken requirements found.**
- No se añadieron dependencias de producción nuevas; `ruff` es la única dependencia de desarrollo añadida.
- No se ejecutó un escaneo de CVEs de Python en esta fase (pendiente, ver sección 1).

---

## 6. Riesgo residual

| Riesgo | Nivel | Mitigación actual | Pendiente |
|---|---|---|---|
| Dev server expuesto | Bajo tras mitigación | Loopback por defecto | No exponer `VITE_DEV_HOST` en redes no confiables |
| RCE en tooling de test | Medio-bajo (solo dev/CI) | No se ejecutan tests con contenido no confiable | Upgrade mayor planificado |
| Dependencias Python con CVE | Desconocido | Lockfile + `pip check` | Añadir escáner en CI |
| ESLint 9 en soporte limitado | Bajo | Funciona con plugins actuales | Revisar ESLint 10 cuando `eslint-plugin-react` lo soporte |
