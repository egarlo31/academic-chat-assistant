# Phase 01 Report — Reproducibilidad y limpieza

- **Fase:** 1 (autorizada)
- **Rama:** `feature/project-completion` (creada desde `4a83d67`, sin commits ni pushes)
- **Fecha:** 2026-12-20
- **Estado:** Completada con riesgos residuales documentados
- **Entregables relacionados:** `docs/reviews/DEPENDENCY_SECURITY_REPORT.md`, `docs/evaluation/BASELINE_CONFIGURATION.md`

---

## 1. Resumen

Se fijó el entorno Python con `uv` (`pyproject.toml`, `uv.lock`, `.python-version` 3.12), se eliminaron artefactos innecesarios del control de versiones, se añadieron configuraciones de Ruff y ESLint, se corrigió el aislamiento de la suite backend y se clasificó el benchmark de estrés como prueba opt-in dependiente del entorno. No se modificaron retrieval, chunking, embeddings, generación ni el system prompt.

| Área | Antes | Después |
|---|---|---|
| Dependencias Python | `requirements.txt` sin versiones | `uv.lock` (88 paquetes) + export fijado |
| Runtime Python | No declarado | `.python-version` 3.12; `requires-python >=3.12,<3.13` |
| Artefactos versionados | `.pyc`, `.vscode`, lockfile duplicado | Eliminados del índice |
| Lint Python | Inexistente | Ruff configurado y pasando |
| Lint frontend | Inexistente | ESLint configurado y pasando |
| Suite backend | 49/51, dependiente del entorno | 50/50 por defecto, hermética; estrés opt-in |
| Suite frontend | 52/52 | 52/52 |
| Build frontend | OK | OK |
| npm audit | 6 (3 moderate, 3 critical) | 6, mitigadas y justificadas |

---

## 2. Archivos modificados

### 2.1 Nuevos

| Archivo | Propósito |
|---|---|
| `pyproject.toml` | Proyecto, dependencias, grupo dev, configuración de Ruff |
| `uv.lock` | Lockfile reproducible (88 paquetes) |
| `.python-version` | Python 3.12 |
| `frontend/eslint.config.js` | Configuración ESLint 9 flat |
| `frontend/.nvmrc` | Node 22 |
| `docs/evaluation/BASELINE_CONFIGURATION.md` | Línea base del RAG original |
| `docs/reviews/PHASE_01_REPORT.md` | Este documento |
| `docs/reviews/DEPENDENCY_SECURITY_REPORT.md` | Análisis de las 6 vulnerabilidades npm |
| `docs/project/IMPLEMENTATION_PLAN.md` | Plan de fases (Fase 0) |
| `docs/reviews/INITIAL_AUDIT.md` | Auditoría inicial (Fase 0) |

### 2.2 Modificados

| Archivo | Cambio |
|---|---|
| `requirements.txt` | Regenerado como export fijado de `uv.lock` (producción) |
| `pytest.ini` | Marker `stress`; exclusión por defecto `-m "not stress"` |
| `backend/tests/test_fase4_config.py` | Aislamiento de secretos y del singleton `settings` |
| `backend/tests/test_api_no_funcionales.py` | Marker `stress` + documentación del RCA (aserciones intactas) |
| `backend/tests/test_fase3_rag.py` | Eliminado import sin uso (`MagicMock`) por Ruff |
| `backend/tests/test_groq_provider.py`, `backend/tests/test_routes_chat.py` | Orden de imports (Ruff) |
| `backend/app/llm/providers/groq.py` | Orden alfabético dentro de un from-import (Ruff; sin cambio semántico) |
| `backend/app/schemas/chat.py` | Línea en blanco PEP 8 (Ruff) |
| `backend/scripts/test_connection.py` | Orden de imports (Ruff) |
| `scripts/spike_phase0.py` | Orden de imports locales (Ruff) |
| `frontend/package.json` | Script `lint`, `engines.node`, devDeps de ESLint; dev/preview sin `--host 0.0.0.0` |
| `frontend/package-lock.json` | Regenerado con ESLint |
| `frontend/vite.config.js` | Host por defecto `127.0.0.1`, override `VITE_DEV_HOST` |
| `frontend/src/utils/markdown.js` | Comentario de excepción justificada `no-control-regex` |
| `README.md` | Sección de entorno de desarrollo reproducible |
| `backend/README.md`, `frontend/README.md` | Guías de instalación multiplataforma |

### 2.3 Eliminados del control de versiones (D9)

| Archivo | Justificación |
|---|---|
| `__pycache__/retriever.cpython-311.pyc` | Bytecode generado y reproducible |
| `__pycache__/retriever.cpython-314.pyc` | Bytecode generado y reproducible |
| `.vscode/settings.json` | Configuración de máquina (ruta `./tutor_env/bin/python`) |
| `frontend/package-lock-LAPTOP-IA8I4AQA.json` | Lockfile duplicado de otro equipo |

Verificación: ninguno era necesario para ejecución, documentación o reproducibilidad; `__pycache__` se regenera, `.vscode` es local y `package-lock.json` es el lockfile válido.

---

## 3. Decisiones técnicas

| ID | Decisión | Justificación |
|---|---|---|
| T1 | Usar `uv` con `pyproject.toml` + `uv.lock` (D3 aprobado) | Instalación reproducible; `uv sync --frozen` verificado |
| T2 | `requires-python = ">=3.12,<3.13"` y `.python-version` 3.12 (D4) | Solo se verificó 3.12; evita declarar compatibilidad no probada |
| T3 | Conservar `requirements.txt` como export fijado | Compatibilidad con flujos/documentación anteriores (D3) |
| T4 | Ruff con reglas `E4/E7/E9/F/I`, `known-first-party = ["app"]` | Detección de errores reales sin un reformateo masivo |
| T5 | No aplicar `ruff format` globalmente | Evita tocar módulos protegidos y mantener el diff revisable; queda configurado |
| T6 | ESLint 9 en lugar de 10 | `eslint-plugin-react@7.37.5` declara soporte hasta ESLint 9; ESLint 10 rompe la resolución de pares |
| T7 | Clasificar `Estres01` como benchmark de concurrencia opt-in | RCA: la cola de aceptación del SO limita las conexiones; no mide corrección funcional |
| T8 | Mantener las aserciones originales del benchmark | No se redujeron umbrales ni se eliminó la prueba |
| T9 | Aislar tests mediante el objeto `settings` y valores explícitos | `settings` se instancia al importar; `os.environ` ya no se relee |
| T10 | Diferir el upgrade mayor Vite/Vitest | Sin exposición de producción; exige verificación dedicada; se mitiga el dev server |
| T11 | Dev server en loopback por defecto | Reduce la exposición del aviso crítico de RCE del dev server |

---

## 4. Root Cause Analysis

### 4.1 `test_estres01_500_peticiones_concurrentes`

- **Síntoma original:** `assert 403 >= 475` (80.6 % de éxito).
- **Evidencia recogida:**
  - Instrumentación con captura de excepciones: `ConnectError: All connection attempts failed` (94 de 500 en una corrida; 53 en otra).
  - Con 100 y 200 conexiones concurrentes: 100 % de éxito.
  - Con 300: 267 OK / 33 ConnectError. Con 500: 447 OK / 53 ConnectError.
  - Límite de descriptores: `ulimit -n` = 1,048,576 (no es la causa).
  - `sysctl kern.ipc.somaxconn` = **128** en macOS: el backlog de aceptación del socket se desborda con ráfagas de conexiones y el kernel rechaza algunas.
- **Causa raíz:** saturación de la cola de aceptación TCP del sistema operativo bajo 500 conexiones simultáneas en loopback; los fallos son no deterministas y dependen de la plataforma y la carga. No hay defecto en la API ni en el ChatService.
- **Clasificación:** **benchmark de rendimiento/concurrencia dependiente del entorno**, no prueba funcional.
- **Corrección metodológica:** marker `stress`, exclusión por defecto, documentación del RCA y conservación de aserciones. Se ejecuta con `pytest -m stress`.
- **Resultado posterior:** en este host sigue fallando (402/500) al ejecutarse explícitamente; queda registrado, no oculto. En un host con backlog suficiente (Linux típico) podría cumplir el umbral.
- **Estado:** Diagnóstico verificado; corrección metodológica aplicada; comportamiento original conservado.

### 4.2 `test_arranque_con_dependencia_caida_devuelve_503`

- **Síntoma original:** `ValueError: Falta configurar POSTGRES_PASSWORD` durante el lifespan, pese a `monkeypatch.setenv("POSTGRES_PASSWORD", ...)`.
- **Causa raíz:** `app.config.settings.settings` se crea al importar el módulo (singleton), antes de que el test parchee `os.environ`. `Sequence` de importación: `test` importa `main` → `main` importa `retriever` → `settings` ya está construido; `monkeypatch.setenv` no lo reconstruye.
- **Evidencia adicional:** al exportar `POSTGRES_PASSWORD` en el shell, el test anterior pasa, pero falla `test_configuracion_valida_e_invalida` (`DID NOT RAISE ValueError`) porque `Settings(_env_file=None)` también lee el entorno del proceso. Dos resultados distintos para el mismo código demuestran el acoplamiento ambiental.
- **Corrección:** en el test de arranque se parchea el atributo del singleton (`settings.postgres_password = SecretStr(...)`); en el test de validación se pasan `groq_api_key=None` y `postgres_password=None` explícitos.
- **Resultado posterior:** 50/50 por defecto, con y sin `POSTGRES_PASSWORD` exportada.
- **Estado:** Corregido y verificado.

### 4.3 Vulnerabilidades npm

Ver `docs/reviews/DEPENDENCY_SECURITY_REPORT.md`. Resumen: 6 vulnerabilidades de tooling de desarrollo (Vite/Vitest y transitivas), 0 en producción; mitigación del dev server y upgrade mayor diferido con justificación.

---

## 5. Pruebas ejecutadas

Comandos y resultados reales en esta rama:

```text
$ uv lock --check
LOCK OK

$ uv sync --frozen
Checked 84 packages in 14ms

$ uv run python --version
Python 3.12.13

$ uv run pytest -q
50 passed, 1 deselected, 1 warning in 0.87s

$ POSTGRES_PASSWORD=otra_clave uv run pytest -q
50 passed, 1 deselected

$ uv run pytest -q -m stress
1 failed, 50 deselected
Estres01 exito=402/500 (80.4%) promedio=860.4 ms max=2627.3 ms

$ uv run ruff check .
All checks passed!

$ cd frontend && npm ci
added 360 packages

$ npm run lint
(ESLint sin errores)

$ npm run test:run
Test Files  6 passed (6)
Tests       52 passed (52)

$ npm run build
✓ built in 213ms

$ npm audit --omit=dev
found 0 vulnerabilities

$ npm audit
6 vulnerabilities (3 moderate, 3 critical)
```

### 5.1 Distinción de tipo de prueba

| Prueba | Tipo | Infraestructura real |
|---|---|---|
| Pytest backend (50) | Unitarias/API con dobles | No |
| `Estres01` (opt-in) | Benchmark de concurrencia | Servidor uvicorn local real, sin Groq/PostgreSQL |
| Vitest frontend (52) | Componentes/unitarias | jsdom, `fetch` simulado |
| Build Vite | Compilación | No |
| PostgreSQL/pgvector, Ollama, Groq | No ejecutadas en esta fase | No disponible |

---

## 6. Resultados anteriores y posteriores

| Medición | Antes (4a83d67) | Después |
|---|---|---|
| Backend por defecto | 51 recogidas, 49 passed, 2 failed | 50 passed, 1 deselected |
| Backend con `POSTGRES_PASSWORD` exportada | 49 passed, 2 failed (distinto par) | 50 passed, 1 deselected (idéntico) |
| Benchmark de estrés | Falla dentro de la suite (403/500) | Falla solo al invocarlo explícitamente (402/500); documentado |
| Frontend | 52 passed | 52 passed |
| Build frontend | OK | OK |
| Lint | No existe | Ruff OK; ESLint OK |
| `pip check` | OK | OK (`uv sync --frozen`) |
| npm audit | 6 (3 moderate, 3 critical) | 6 (sin cambios; mitigadas/justificadas) |
| Dev server | `0.0.0.0` | `127.0.0.1` por defecto |

No hay regresiones funcionales observadas: mismas suites y build en verde, con un único benchmark reclasificado de forma justificada.

---

## 7. Criterios de aceptación de la Fase 1

| Criterio solicitado | Estado | Evidencia |
|---|---|---|
| Dependencias Python fijadas | ✅ | `uv.lock` (88 paquetes), `uv lock --check` |
| Instalación reproducible | ✅ | `uv sync --frozen` |
| Lockfile frontend válido | ✅ | `npm ci` |
| Repositorio libre de artefactos innecesarios | ✅ (autorizados) | `git rm` de `.pyc`, `.vscode`, lockfile duplicado |
| Pruebas backend herméticas | ✅ (por defecto) | 50/50 con y sin variables; estrés opt-in |
| Fallos iniciales con diagnóstico verificable | ✅ | RCA sección 4 |
| Vulnerabilidades corregidas o justificadas | ✅ justificadas | Reporte de seguridad; mitigación loopback |
| Configuración original RAG documentada | ✅ | `docs/evaluation/BASELINE_CONFIGURATION.md` |
| Frontend compila | ✅ | `npm run build` |
| Sin regresiones funcionales | ✅ | 50 backend + 52 frontend + build |
| Documentación de instalación actualizada | ✅ | `backend/README.md`, `frontend/README.md`, `README.md` |

---

## 8. Riesgos residuales

| ID | Riesgo | Nivel | Estado |
|---|---|---|---|
| R1 | 6 vulnerabilidades npm en tooling de desarrollo; upgrade mayor pendiente | Medio-bajo | Mitigado (loopback) y justificado; plan en el reporte de seguridad |
| R2 | El benchmark de estrés falla en macOS por `somaxconn=128` | Bajo | Documentado; opt-in; no afecta a la suite por defecto |
| R3 | Sin escaneo de CVEs de Python | Desconocido | Pendiente para Fase 9/12 |
| R4 | `ruff format` no aplicado globalmente | Bajo | Configurado; decisión documentada |
| R5 | ESLint 9 en soporte limitado (ESLint 10 actual) | Bajo | ESLint 10 incompatible con el plugin React actual |
| R6 | Sin pruebas de integración reales (PostgreSQL/Ollama/Groq) | Alto | Fuera del alcance de Fase 1; planificado en Fase 9 |
| R7 | Corpus documental todavía no reproducible | Alto | Planificado en Fases 2/4 |
| R8 | Documentación de alcance aún menciona C++/Python | Medio | Decisión D1: C-only; corrección editorial en Fase 13 |

---

## 9. Bloqueos

- **Ninguno para la Fase 1.**
- Para fases posteriores: no hay PostgreSQL, Ollama, credenciales de Groq ni corpus en este entorno. Se necesitarán servicios locales o autorización para pruebas opt-in.

---

## 10. Decisiones pendientes

| ID | Decisión | Recomendación |
|---|---|---|
| P1 | ¿Autorizar el upgrade mayor Vite 8 / Vitest 5 / plugin-react? | Sí, en tarea dedicada con suite completa; no es bloqueante de v1.0 |
| P2 | ¿Añadir Prettier o aplicar `ruff format` global? | Aplicar en un commit mecánico separado |
| P3 | ¿Eliminar `prueba_servicio.py` duplicado y `prueba_scraping.py`? | Sí, pero no se hizo por no estar en la autorización D9 |
| P4 | Licencia del proyecto | Sigue pendiente |
| P5 | Versión de Node objetivo | 22 recomendado (`.nvmrc`), mínimo 18 declarado |
| P6 | Herramienta de escaneo de CVEs Python | `pip-audit` en CI |

---

## 11. Conformidad con restricciones

- No se iniciaron fases posteriores.
- No se modificaron retrieval, chunking, embeddings ni generación (solo orden de imports y formato no semántico).
- No se añadieron funcionalidades fuera de alcance.
- No se hicieron commits ni pushes.
- No se hicieron llamadas facturables a Groq.
- `main` permanece intacta en `4a83d67`.
