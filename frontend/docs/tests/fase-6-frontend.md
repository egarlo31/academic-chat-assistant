# Plan de Pruebas — Fase 6: Frontend

- **Sistema:** Academic Chat Assistant
- **Módulo:** Interfaz web (React + Vite)
- **Versión:** 1.0
- **Responsable:** SYFM
- **Fecha de ejecución:** 5 de diciembre de 2026 (automatizadas); manuales pendientes

## 1. Introducción

Esta fase separa la lógica del componente único `App.jsx` en cliente de API, hook, componentes y utilidades, y protege la interfaz frente a enlaces peligrosos, entradas demasiado largas y peticiones sin respuesta, sin reescribir su diseño.

## 2. Alcance de Pruebas

**El proyecto está acotado exclusivamente al lenguaje C.**

Incluye: renderizado de Markdown, sanitización de enlaces, cliente de API, tiempo límite, hook de conversación, persistencia local, límites de entrada, fuentes consultadas y componente principal.

No incluye: backend, recuperación documental (RAG), calidad de las respuestas del modelo ni otros lenguajes de programación.

## 3. Tipos de Pruebas

| Tipo | ¿Aplica? | Casos |
|---|---|---|
| Funcionales | Sí | CP-MD, CP-CLI, CP-HOOK, CP-APP, CP-LIM |
| No Funcionales | Sí | Rend01-FE, Estres01-FE, CP-SEC |
| Negativas | Sí | CP-MD-008/009, CP-CLI-002/003/006, CP-HOOK-003/006/007, CP-LIM-003 |
| Carga / Estrés | Sí, sobre el render | Estres01-FE. La carga concurrente del servidor no corresponde al frontend |
| Automatizadas | Sí | Vitest; Auto01-FE |
| Sistema | Sí | Sist01-FE |
| Aceptación | Sí | Acep01-FE |
| Rendimiento | Sí | Rend01-FE |
| Seguridad | Sí | CP-MD-005/006, CP-SEC, CP-CLI-007, CP-APP-004 |
| Usabilidad | Sí | Usab01-FE, CP-LIM-002 |
| Validación | Sí | Val01-FE |

## 4. Requisitos para la Prueba

### 4.1 Ambiente

- **Componentes:** Node.js 18 o superior, React 18, Vite 5; para Sist01-FE, el backend en el puerto 8000.
- **Configuraciones:** entorno `jsdom`; `VITE_API_BASE_URL` vacío; `fetch` simulado en las pruebas automatizadas.

### 4.2 Herramientas

| Herramienta | Uso |
|---|---|
| Vitest 2 | Ejecución de pruebas |
| Testing Library | Render e interacción |
| jest-dom | Aserciones sobre el DOM |
| Navegador | Pruebas manuales |
| GitHub | Ramas, PR e Issues |

### 4.3 Datos de Prueba

Preguntas sobre C, fragmentos Markdown, URL seguras y peligrosas, textos de 3200 y 3201 caracteres y respuestas HTTP simuladas (200, 500, 503 y sin respuesta).

### 4.4 Tipos de Pruebas y Preparativos

1. Ejecutar `npm ci` en `frontend/`.
2. Ejecutar `npm run test:run` y `npm run build`.
3. Para las pruebas manuales, levantar el backend y ejecutar `npm run dev`.

### 4.5 Consideraciones Finales

- Las pruebas automatizadas no consumen la API de Groq.
- Las pruebas manuales (Sist01-FE, Acep01-FE, Usab01-FE y Val01-FE) quedan pendientes.
- `npm ci` reporta 6 vulnerabilidades en dependencias (3 moderadas, 1 alta, 2 críticas), aún sin analizar. La fase no modificó `package.json`.
- La especificación indica `askAssistant -> {answer, sources}` y CP-CLI-001 "200 -> string". Se siguió el contrato: se devuelve el objeto y se verifica que `answer` sea texto.
- `utils/formatPrompt.js` no existía como archivo: se eliminó la función `formatPrompt` de `App.jsx`.
- Riesgo: el cliente espera 30 s y el backend aplica 30 s por intento a Groq, con reintentos. El cliente puede cortar antes de que el backend termine.

## 5. Matriz de Trazabilidad

| ID Req | Descripción | Casos de prueba | Tipo | Req. del proyecto |
|---|---|---|---|---|
| REQ001 | Visualizar la respuesta en formato legible | CP-MD-001, CP-MD-002, CP-MD-003, CP-MD-004, CP-MD-007, CP-MD-008, CP-MD-009, CP-CLI-004, CP-CLI-005, CP-APP-001, CP-APP-002, Auto01-FE, Sist01-FE | Automatizada, Funcional, Negativa, Sistema | FR-10 |
| REQ002 | Entregar la respuesta al usuario | CP-CLI-001, CP-HOOK-001, CP-APP-002, Auto01-FE, Sist01-FE | Automatizada, Funcional, Sistema | FR-07 |
| REQ003 | Validar la entrada | CP-LIM-001, CP-LIM-003 | Funcional, Negativa | FR-04 |
| REQ004 | Manejar errores de forma comprensible | CP-CLI-002, CP-CLI-003, CP-CLI-006, CP-HOOK-003, Val01-FE | Negativa, Validación | FR-11 |
| REQ005 | Mostrar referencias de las fuentes | CP-MD-004, CP-APP-004 | Funcional | FR-20 |
| REQ006 | Usabilidad | CP-HOOK-002, CP-HOOK-004, CP-APP-003, CP-LIM-002, Acep01-FE, Usab01-FE | Aceptación, Funcional, Usabilidad | NFR-06 |
| REQ007 | Tiempo de respuesta | CP-CLI-003, Rend01-FE | Negativa, Rendimiento | NFR-07 |
| REQ008 | Confiabilidad | CP-HOOK-005, CP-HOOK-006, CP-HOOK-007, Estres01-FE | Carga / Estrés, Funcional, Negativa | NFR-08 |
| REQ009 | Seguridad | CP-MD-005, CP-MD-006, CP-SEC-001, CP-SEC-002, CP-SEC-003, CP-CLI-007, CP-APP-004 | Funcional, Seguridad | NFR-10 |
| REQ010 | Alcance limitado a C | CP-CLI-007 | Seguridad | NFR-11 |

## 6. Casos de Prueba

### CP-MD-001: Bloque de código C

- **Objetivo:** Mostrar bloques de código.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** ```` ```c … ``` ````.
- **Resultado esperado:** Se genera `<pre><code>` con el código intacto.
- **Estado:** Aprobado
- **Notas:** `markdown`; Funcional.

### CP-MD-002: Código en línea

- **Objetivo:** Mostrar código en línea.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `` `int` ``.
- **Resultado esperado:** Se genera `<code>` sin `<pre>`.
- **Estado:** Aprobado
- **Notas:** `markdown`; Funcional.

### CP-MD-003: Tabla

- **Objetivo:** Mostrar tablas.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Tabla de 2 columnas y 2 filas con separador.
- **Resultado esperado:** `<table>` con 2 encabezados y 2 filas.
- **Estado:** Aprobado
- **Notas:** `markdown`; Funcional.

### CP-MD-004: Enlace https

- **Objetivo:** Permitir enlaces seguros.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `[x](https://a.com)`.
- **Resultado esperado:** `<a href="https://a.com">` con `rel="noopener noreferrer"`.
- **Estado:** Aprobado
- **Notas:** `markdown`; Funcional.

### CP-MD-005: Enlace javascript:

- **Objetivo:** Bloquear ejecución de código.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `[x](javascript:alert(1))`.
- **Resultado esperado:** No hay `<a>`; solo el texto `x`.
- **Estado:** Aprobado
- **Notas:** `markdown`; Seguridad.

### CP-MD-006: Enlace data:

- **Objetivo:** Bloquear contenido incrustado.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `[x](data:text/html,…)`.
- **Resultado esperado:** No hay `<a>` ni `<script>`.
- **Estado:** Aprobado
- **Notas:** `markdown`; Seguridad.

### CP-MD-007: Negritas y cursivas

- **Objetivo:** Aplicar énfasis.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `**bold** y *em*`.
- **Resultado esperado:** `<strong>` y `<em>`.
- **Estado:** Aprobado
- **Notas:** `markdown`; Funcional.

### CP-MD-008: Identificadores de C

- **Objetivo:** No deformar guiones bajos.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `size_t, uint8_t, my_var_name`.
- **Resultado esperado:** Texto idéntico, sin cursiva.
- **Estado:** Aprobado
- **Notas:** `markdown`; Negativa.

### CP-MD-009: Punteros

- **Objetivo:** No deformar asteriscos.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `int *p, *q; a * b * c`.
- **Resultado esperado:** Texto idéntico, sin cursiva.
- **Estado:** Aprobado
- **Notas:** `markdown`; Negativa.

### CP-SEC-001: Lista de URL peligrosas

- **Objetivo:** Bloquear esquemas no permitidos.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** 9 variantes: javascript, data, vbscript, file, `//host`.
- **Resultado esperado:** Todas devuelven `null`.
- **Estado:** Aprobado
- **Notas:** `markdown`; Seguridad.

### CP-SEC-002: Lista de URL permitidas

- **Objetivo:** No bloquear enlaces válidos.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** 7 variantes: http, https, mailto, ancla, relativas.
- **Resultado esperado:** Todas se conservan.
- **Estado:** Aprobado
- **Notas:** `markdown`; Seguridad.

### CP-SEC-003: HTML en la respuesta

- **Objetivo:** No ejecutar HTML recibido.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `<img src=x onerror=alert(1)>`.
- **Resultado esperado:** Se muestra como texto.
- **Estado:** Aprobado
- **Notas:** `markdown`; Seguridad.

### CP-CLI-001: Respuesta 200

- **Objetivo:** Entregar respuesta y fuentes.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** 200 con `answer` y `sources`.
- **Resultado esperado:** `{answer, sources}` con `answer` como texto.
- **Estado:** Aprobado
- **Notas:** `chatClient`; Funcional.

### CP-CLI-002: Error 500

- **Objetivo:** Propagar el mensaje del backend.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** 500 con `detail`.
- **Resultado esperado:** `Error` con ese mensaje.
- **Estado:** Aprobado
- **Notas:** `chatClient`; Negativa.

### CP-CLI-003: Tiempo límite

- **Objetivo:** Cortar peticiones lentas.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Petición sin respuesta (20 ms y valor por defecto).
- **Resultado esperado:** `Error` "tardó demasiado"; por defecto 30 s.
- **Estado:** Aprobado
- **Notas:** `chatClient`; Negativa.

### CP-CLI-004: URL base vacía

- **Objetivo:** Usar el proxy de Vite.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `VITE_API_BASE_URL=""`.
- **Resultado esperado:** Ruta `/api/v1/chat`.
- **Estado:** Aprobado
- **Notas:** `chatClient`; Funcional.

### CP-CLI-005: URL base configurada

- **Objetivo:** Apuntar a otra API.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `http://localhost:8000/`.
- **Resultado esperado:** `http://localhost:8000/api/v1/chat`.
- **Estado:** Aprobado
- **Notas:** `chatClient`; Funcional.

### CP-CLI-006: Respuesta vacía

- **Objetivo:** Validar el contenido.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** 200 con `answer` en blanco.
- **Resultado esperado:** `Error` de formato.
- **Estado:** Aprobado
- **Notas:** `chatClient`; Negativa.

### CP-CLI-007: Mensaje sin añadidos

- **Objetivo:** Confirmar que se eliminó `formatPrompt`.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `¿Qué es malloc?`.
- **Resultado esperado:** El cuerpo contiene solo ese mensaje.
- **Estado:** Aprobado
- **Notas:** `chatClient`; Seguridad.

### CP-HOOK-001: Envío

- **Objetivo:** Registrar la conversación.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Una pregunta.
- **Resultado esperado:** Se añaden mensajes `user` y `assistant`.
- **Estado:** Aprobado
- **Notas:** `useChat`; Funcional.

### CP-HOOK-002: Estado de carga

- **Objetivo:** Indicar petición en curso.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Petición pendiente.
- **Resultado esperado:** `loading` es `true` y luego `false`.
- **Estado:** Aprobado
- **Notas:** `useChat`; Funcional.

### CP-HOOK-003: Error

- **Objetivo:** Exponer el error.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `askAssistant` lanza (503).
- **Resultado esperado:** `error` contiene el mensaje.
- **Estado:** Aprobado
- **Notas:** `useChat`; Negativa.

### CP-HOOK-004: Reinicio

- **Objetivo:** Volver al inicio.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `reset()`.
- **Resultado esperado:** Solo el mensaje inicial.
- **Estado:** Aprobado
- **Notas:** `useChat`; Funcional.

### CP-HOOK-005: Historial al recargar

- **Objetivo:** Conservar el historial.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Historial guardado, modo `StrictMode`.
- **Resultado esperado:** El historial se mantiene.
- **Estado:** Aprobado
- **Notas:** `useChat`; Funcional.

### CP-HOOK-006: Almacenamiento corrupto

- **Objetivo:** Tolerar datos inválidos.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** JSON mal formado.
- **Resultado esperado:** Chat inicial sin fallos.
- **Estado:** Aprobado
- **Notas:** `useChat`; Negativa.

### CP-HOOK-007: Reinicio durante petición

- **Objetivo:** Descartar respuestas tardías.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** `reset()` con petición pendiente.
- **Resultado esperado:** La respuesta no aparece.
- **Estado:** Aprobado
- **Notas:** `useChat`; Negativa.

### CP-APP-001: Render inicial

- **Objetivo:** Mostrar la interfaz.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Abrir la aplicación.
- **Resultado esperado:** Encabezado, mensaje inicial y campo de texto.
- **Estado:** Aprobado
- **Notas:** `App`; Funcional.

### CP-APP-002: Envío desde la interfaz

- **Objetivo:** Mostrar pregunta y respuesta.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Texto y botón Enviar.
- **Resultado esperado:** Burbuja de usuario y respuesta; campo vacío.
- **Estado:** Aprobado
- **Notas:** `App`; Funcional.

### CP-APP-003: Preguntas sugeridas

- **Objetivo:** Facilitar la consulta.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Clic en una sugerencia.
- **Resultado esperado:** El campo se rellena.
- **Estado:** Aprobado
- **Notas:** `App`; Funcional.

### CP-APP-004: Fuentes

- **Objetivo:** Mostrar la trazabilidad.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Una fuente segura y una insegura.
- **Resultado esperado:** Solo la segura es enlace.
- **Estado:** Aprobado
- **Notas:** `App`; Funcional.

### CP-LIM-001: Longitud máxima

- **Objetivo:** Limitar la entrada.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Inspeccionar el campo.
- **Resultado esperado:** `maxlength="4000"`.
- **Estado:** Aprobado
- **Notas:** `App`; Funcional.

### CP-LIM-002: Contador

- **Objetivo:** Avisar cerca del límite.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** 3200 y 3201 caracteres.
- **Resultado esperado:** Contador solo con 3201.
- **Estado:** Aprobado
- **Notas:** `App`; Funcional.

### CP-LIM-003: Envío deshabilitado

- **Objetivo:** Evitar envíos inválidos.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Vacío, espacios y petición en curso.
- **Resultado esperado:** Botón deshabilitado.
- **Estado:** Aprobado
- **Notas:** `App`; Negativa.

### Rend01-FE: Render de respuesta típica

- **Objetivo:** Medir el tiempo de render.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** 10 secciones de Markdown.
- **Resultado esperado:** Menos de 3 s.
- **Estado:** Aprobado
- **Notas:** `noFuncionales`; Rendimiento.

### Estres01-FE: Render masivo

- **Objetivo:** Soportar respuestas muy grandes.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** 500 secciones.
- **Resultado esperado:** 500 bloques de código en menos de 10 s.
- **Estado:** Aprobado
- **Notas:** `noFuncionales`; Carga / Estrés.

### Auto01-FE: Flujo completo

- **Objetivo:** Validar el recorrido principal.
- **Precondiciones:** dependencias instaladas.
- **Entradas:** Sugerencia, envío, respuesta, reinicio.
- **Resultado esperado:** Todo el flujo se completa.
- **Estado:** Aprobado
- **Notas:** `noFuncionales`; Automatizada.

### Sist01-FE: Integración con backend real

- **Objetivo:** comprobar integración con backend real.
- **Precondiciones:** `npm run dev` en ejecución.
- **Entradas:** Backend y frontend levantados; preguntar "¿Qué es un puntero en C?".
- **Resultado esperado:** Respuesta visible y legible, sin errores en consola.
- **Estado:** Pendiente
- **Notas:** prueba manual; Sistema.

### Acep01-FE: Validación por un usuario

- **Objetivo:** comprobar validación por un usuario.
- **Precondiciones:** `npm run dev` en ejecución.
- **Entradas:** Un estudiante hace una consulta sin ayuda.
- **Resultado esperado:** Completa la consulta y entiende la respuesta.
- **Estado:** Pendiente
- **Notas:** prueba manual; Aceptación.

### Usab01-FE: Pantalla angosta

- **Objetivo:** comprobar pantalla angosta.
- **Precondiciones:** `npm run dev` en ejecución.
- **Entradas:** Ventana de 375 px y una respuesta con tabla.
- **Resultado esperado:** Sin desbordes; la tabla se desplaza horizontalmente.
- **Estado:** Pendiente
- **Notas:** prueba manual; Usabilidad.

### Val01-FE: Backend apagado

- **Objetivo:** comprobar backend apagado.
- **Precondiciones:** `npm run dev` en ejecución.
- **Entradas:** Enviar una pregunta sin backend.
- **Resultado esperado:** Mensaje de error comprensible.
- **Estado:** Pendiente
- **Notas:** prueba manual; Validación.

## 7. Criterios de Aceptación por Pruebas

| Tipo | Criterio |
|---|---|
| Funcionales | El 100 % de los casos obligatorios aprobado |
| Seguridad | Ningún enlace peligroso generado |
| Rendimiento | Render típico menor a 3 s |
| Estrés | Render masivo sin fallos |
| Automatizadas | `npm run test:run` sin fallos y `npm run build` correcto |
| Sistema y manuales | Resultado observado igual al esperado |

### Criterios Generales

| ID | Criterio | Descripción | Estado |
|---|---|---|---|
| A01 | Cobertura funcional | ≥ 95 % de requisitos con casos ejecutados | Cumple: los 10 requisitos tienen casos automatizados ejecutados |
| A02 | Aprobación | ≥ 90 % de casos aprobados | Cumple: 36 de 40 casos aprobados (90 %); 4 manuales pendientes |
| A03 | Sin defectos críticos | Ningún defecto crítico o alto abierto | Cumple: ningún defecto crítico o alto abierto |
| A04 | Validación de usuario | Aceptación por un usuario | Pendiente (Acep01-FE) |
| A05 | Rendimiento | Respuesta de la interfaz < 3 s | Cumple en render: 24.4 ms (Rend01-FE) |
| A06 | Seguridad | Sin brechas conocidas | Parcial: casos de seguridad aprobados; `npm audit` por revisar |

## 8. Criterios de Rechazo

| ID | Criterio |
|---|---|
| R01 | Más del 10 % de casos funcionales fallidos |
| R02 | Defectos críticos abiertos |
| R03 | Usabilidad deficiente |
| R04 | Inconsistencia o pérdida de datos |
| R05 | Brecha de seguridad |

## 9. Guion de Pruebas

### CP-MD-001

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | ```` ```c … ``` ```` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Se genera `<pre><code>` con el código intacto | Coincide con lo esperado | Aprobado | `markdown` |

### CP-MD-002

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `` `int` `` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Se genera `<code>` sin `<pre>` | Coincide con lo esperado | Aprobado | `markdown` |

### CP-MD-003

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Tabla de 2 columnas y 2 filas con separador | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `<table>` con 2 encabezados y 2 filas | Coincide con lo esperado | Aprobado | `markdown` |

### CP-MD-004

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `[x](https://a.com)` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `<a href="https://a.com">` con `rel="noopener noreferrer"` | Coincide con lo esperado | Aprobado | `markdown` |

### CP-MD-005

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `[x](javascript:alert(1))` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | No hay `<a>`; solo el texto `x` | Coincide con lo esperado | Aprobado | `markdown` |

### CP-MD-006

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `[x](data:text/html,…)` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | No hay `<a>` ni `<script>` | Coincide con lo esperado | Aprobado | `markdown` |

### CP-MD-007

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `**bold** y *em*` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `<strong>` y `<em>` | Coincide con lo esperado | Aprobado | `markdown` |

### CP-MD-008

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `size_t, uint8_t, my_var_name` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Texto idéntico, sin cursiva | Coincide con lo esperado | Aprobado | `markdown` |

### CP-MD-009

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `int *p, *q; a * b * c` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Texto idéntico, sin cursiva | Coincide con lo esperado | Aprobado | `markdown` |

### CP-SEC-001

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | 9 variantes: javascript, data, vbscript, file, `//host` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Todas devuelven `null` | Coincide con lo esperado | Aprobado | `markdown` |

### CP-SEC-002

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | 7 variantes: http, https, mailto, ancla, relativas | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Todas se conservan | Coincide con lo esperado | Aprobado | `markdown` |

### CP-SEC-003

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `<img src=x onerror=alert(1)>` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Se muestra como texto | Coincide con lo esperado | Aprobado | `markdown` |

### CP-CLI-001

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | 200 con `answer` y `sources` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `{answer, sources}` con `answer` como texto | Coincide con lo esperado | Aprobado | `chatClient` |

### CP-CLI-002

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | 500 con `detail` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `Error` con ese mensaje | Coincide con lo esperado | Aprobado | `chatClient` |

### CP-CLI-003

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Petición sin respuesta (20 ms y valor por defecto) | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `Error` "tardó demasiado"; por defecto 30 s | Coincide con lo esperado | Aprobado | `chatClient` |

### CP-CLI-004

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `VITE_API_BASE_URL=""` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Ruta `/api/v1/chat` | Coincide con lo esperado | Aprobado | `chatClient` |

### CP-CLI-005

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `http://localhost:8000/` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `http://localhost:8000/api/v1/chat` | Coincide con lo esperado | Aprobado | `chatClient` |

### CP-CLI-006

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | 200 con `answer` en blanco | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `Error` de formato | Coincide con lo esperado | Aprobado | `chatClient` |

### CP-CLI-007

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `¿Qué es malloc?` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | El cuerpo contiene solo ese mensaje | Coincide con lo esperado | Aprobado | `chatClient` |

### CP-HOOK-001

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Una pregunta | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Se añaden mensajes `user` y `assistant` | Coincide con lo esperado | Aprobado | `useChat` |

### CP-HOOK-002

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Petición pendiente | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `loading` es `true` y luego `false` | Coincide con lo esperado | Aprobado | `useChat` |

### CP-HOOK-003

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `askAssistant` lanza (503) | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `error` contiene el mensaje | Coincide con lo esperado | Aprobado | `useChat` |

### CP-HOOK-004

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `reset()` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Solo el mensaje inicial | Coincide con lo esperado | Aprobado | `useChat` |

### CP-HOOK-005

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Historial guardado, modo `StrictMode` | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | El historial se mantiene | Coincide con lo esperado | Aprobado | `useChat` |

### CP-HOOK-006

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | JSON mal formado | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Chat inicial sin fallos | Coincide con lo esperado | Aprobado | `useChat` |

### CP-HOOK-007

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | `reset()` con petición pendiente | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | La respuesta no aparece | Coincide con lo esperado | Aprobado | `useChat` |

### CP-APP-001

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Abrir la aplicación | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Encabezado, mensaje inicial y campo de texto | Coincide con lo esperado | Aprobado | `App` |

### CP-APP-002

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Texto y botón Enviar | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Burbuja de usuario y respuesta; campo vacío | Coincide con lo esperado | Aprobado | `App` |

### CP-APP-003

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Clic en una sugerencia | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | El campo se rellena | Coincide con lo esperado | Aprobado | `App` |

### CP-APP-004

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Una fuente segura y una insegura | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Solo la segura es enlace | Coincide con lo esperado | Aprobado | `App` |

### CP-LIM-001

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Inspeccionar el campo | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | `maxlength="4000"` | Coincide con lo esperado | Aprobado | `App` |

### CP-LIM-002

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | 3200 y 3201 caracteres | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Contador solo con 3201 | Coincide con lo esperado | Aprobado | `App` |

### CP-LIM-003

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Vacío, espacios y petición en curso | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Botón deshabilitado | Coincide con lo esperado | Aprobado | `App` |

### Rend01-FE

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | 10 secciones de Markdown | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Menos de 3 s | Coincide con lo esperado (24.4 ms) | Aprobado | `noFuncionales` |

### Estres01-FE

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | 500 secciones | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | 500 bloques de código en menos de 10 s | Coincide con lo esperado (139.9 ms) | Aprobado | `noFuncionales` |

### Auto01-FE

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Preparar datos y simulaciones | Sugerencia, envío, respuesta, reinicio | Entorno listo | Entorno preparado | Aprobado | — |
| 2 | Ejecutar la prueba | `npm run test:run` | Todo el flujo se completa | Coincide con lo esperado | Aprobado | `noFuncionales` |

### Sist01-FE

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Levantar la aplicación | `npm run dev` | Página disponible | Por registrar | Pendiente | — |
| 2 | Ejecutar el recorrido | Backend y frontend levantados; preguntar "¿Qué es un puntero en C?" | Respuesta visible y legible, sin errores en consola | Por registrar | Pendiente | Tomar captura |

### Acep01-FE

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Levantar la aplicación | `npm run dev` | Página disponible | Por registrar | Pendiente | — |
| 2 | Ejecutar el recorrido | Un estudiante hace una consulta sin ayuda | Completa la consulta y entiende la respuesta | Por registrar | Pendiente | Tomar captura |

### Usab01-FE

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Levantar la aplicación | `npm run dev` | Página disponible | Por registrar | Pendiente | — |
| 2 | Ejecutar el recorrido | Ventana de 375 px y una respuesta con tabla | Sin desbordes; la tabla se desplaza horizontalmente | Por registrar | Pendiente | Tomar captura |

### Val01-FE

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|---|
| 1 | Levantar la aplicación | `npm run dev` | Página disponible | Por registrar | Pendiente | — |
| 2 | Ejecutar el recorrido | Enviar una pregunta sin backend | Mensaje de error comprensible | Por registrar | Pendiente | Tomar captura |

### Script de automatización (Auto01-FE)

```jsx
  // Auto01-FE
  it('completa el flujo sugerencia, envío, respuesta y reinicio', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ answer: 'Usa `malloc` y luego `free`.', sources: [] }),
    })));
    render(<App />);

    fireEvent.click(screen.getByRole('button', { name: /Cómo se usa malloc/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Enviar' }));
    expect(await screen.findByText('free')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Reiniciar chat' }));
    expect(screen.queryByText('free')).toBeNull();
  });
```

## 10. Defectos por Tipo de Prueba

Defectos detectados al revisar el código anterior.

```mermaid
pie showData title Defectos por tipo de prueba
    "Funcional" : 2
    "Seguridad" : 2
    "Usabilidad" : 1
    "Alcance" : 1
```

## 11. Registro de Resultados

| ID | Descripción | Resultado Esperado | Resultado Real | Estado | Observaciones |
|---|---|---|---|---|---|
| CP-MD-001 | Bloque de código C | Se genera `<pre><code>` con el código intacto | Coincide | Aprobado | — |
| CP-MD-002 | Código en línea | Se genera `<code>` sin `<pre>` | Coincide | Aprobado | — |
| CP-MD-003 | Tabla | `<table>` con 2 encabezados y 2 filas | Coincide | Aprobado | — |
| CP-MD-004 | Enlace https | `<a href="https://a.com">` con `rel="noopener noreferrer"` | Coincide | Aprobado | — |
| CP-MD-005 | Enlace javascript: | No hay `<a>`; solo el texto `x` | Coincide | Aprobado | — |
| CP-MD-006 | Enlace data: | No hay `<a>` ni `<script>` | Coincide | Aprobado | — |
| CP-MD-007 | Negritas y cursivas | `<strong>` y `<em>` | Coincide | Aprobado | — |
| CP-MD-008 | Identificadores de C | Texto idéntico, sin cursiva | Coincide | Aprobado | — |
| CP-MD-009 | Punteros | Texto idéntico, sin cursiva | Coincide | Aprobado | — |
| CP-SEC-001 | Lista de URL peligrosas | Todas devuelven `null` | Coincide | Aprobado | — |
| CP-SEC-002 | Lista de URL permitidas | Todas se conservan | Coincide | Aprobado | — |
| CP-SEC-003 | HTML en la respuesta | Se muestra como texto | Coincide | Aprobado | — |
| CP-CLI-001 | Respuesta 200 | `{answer, sources}` con `answer` como texto | Coincide | Aprobado | — |
| CP-CLI-002 | Error 500 | `Error` con ese mensaje | Coincide | Aprobado | — |
| CP-CLI-003 | Tiempo límite | `Error` "tardó demasiado"; por defecto 30 s | Coincide | Aprobado | — |
| CP-CLI-004 | URL base vacía | Ruta `/api/v1/chat` | Coincide | Aprobado | — |
| CP-CLI-005 | URL base configurada | `http://localhost:8000/api/v1/chat` | Coincide | Aprobado | — |
| CP-CLI-006 | Respuesta vacía | `Error` de formato | Coincide | Aprobado | — |
| CP-CLI-007 | Mensaje sin añadidos | El cuerpo contiene solo ese mensaje | Coincide | Aprobado | — |
| CP-HOOK-001 | Envío | Se añaden mensajes `user` y `assistant` | Coincide | Aprobado | — |
| CP-HOOK-002 | Estado de carga | `loading` es `true` y luego `false` | Coincide | Aprobado | — |
| CP-HOOK-003 | Error | `error` contiene el mensaje | Coincide | Aprobado | — |
| CP-HOOK-004 | Reinicio | Solo el mensaje inicial | Coincide | Aprobado | — |
| CP-HOOK-005 | Historial al recargar | El historial se mantiene | Coincide | Aprobado | — |
| CP-HOOK-006 | Almacenamiento corrupto | Chat inicial sin fallos | Coincide | Aprobado | — |
| CP-HOOK-007 | Reinicio durante petición | La respuesta no aparece | Coincide | Aprobado | — |
| CP-APP-001 | Render inicial | Encabezado, mensaje inicial y campo de texto | Coincide | Aprobado | — |
| CP-APP-002 | Envío desde la interfaz | Burbuja de usuario y respuesta; campo vacío | Coincide | Aprobado | — |
| CP-APP-003 | Preguntas sugeridas | El campo se rellena | Coincide | Aprobado | — |
| CP-APP-004 | Fuentes | Solo la segura es enlace | Coincide | Aprobado | — |
| CP-LIM-001 | Longitud máxima | `maxlength="4000"` | Coincide | Aprobado | — |
| CP-LIM-002 | Contador | Contador solo con 3201 | Coincide | Aprobado | — |
| CP-LIM-003 | Envío deshabilitado | Botón deshabilitado | Coincide | Aprobado | — |
| Rend01-FE | Render de respuesta típica | Menos de 3 s | Coincide (24.4 ms) | Aprobado | — |
| Estres01-FE | Render masivo | 500 bloques de código en menos de 10 s | Coincide (139.9 ms) | Aprobado | — |
| Auto01-FE | Flujo completo | Todo el flujo se completa | Coincide | Aprobado | — |
| Sist01-FE | Integración con backend real | Respuesta visible y legible, sin errores en consola | Por registrar | **Pendiente** | Manual |
| Acep01-FE | Validación por un usuario | Completa la consulta y entiende la respuesta | Por registrar | **Pendiente** | Manual |
| Usab01-FE | Pantalla angosta | Sin desbordes; la tabla se desplaza horizontalmente | Por registrar | **Pendiente** | Manual |
| Val01-FE | Backend apagado | Mensaje de error comprensible | Por registrar | **Pendiente** | Manual |

## 12. Plan de Gestión de Defectos

### 12.1 Objetivo
Registrar, priorizar y cerrar los defectos de la fase.

### 12.2 Alcance
Defectos del frontend y observaciones sobre otros módulos que lo afecten.

### 12.3 Etapas
1. Detección
2. Registro
3. Clasificación
4. Asignación
5. Corrección
6. Verificación
7. Cierre

### 12.4 Ciclo de Vida
Nuevo → Asignado → En progreso → Corregido → En verificación → Verificado → Cerrado; Reabierto si la falla persiste.

### 12.5 Severidad

| Severidad | Descripción |
|---|---|
| Crítica | Impide usar el sistema |
| Alta | Afecta una función principal, los datos o la seguridad |
| Media | Afecta parcialmente una función |
| Baja | Detalle visual o menor |

### 12.6 Herramienta
GitHub Issues.

### 12.7 Plantilla

| Campo | Contenido |
|---|---|
| ID del Defecto | DEF-F6-NNN |
| Título | Resumen |
| Caso relacionado | ID del caso |
| Pasos | Cómo reproducirlo |
| Esperado / Real | Comparación |
| Severidad / Prioridad | Nivel |
| Estado | Según ciclo de vida |

### 12.8 Ejemplo

| Campo | Contenido |
|---|---|
| ID del Defecto | DEF-F6-001 |
| Título | Pérdida del historial al recargar en desarrollo |
| Caso relacionado | CP-HOOK-005 |
| Pasos | Conversar, ejecutar `npm run dev` y recargar la página |
| Esperado / Real | Se conserva el historial / aparece el chat inicial |
| Severidad / Prioridad | Alta / Alta |
| Estado | Verificado |

### 12.9 Registro de Defectos

| ID | Caso | Descripción | Severidad | Prioridad | Estado |
|---|---|---|---|---|---|
| DEF-F6-001 | CP-HOOK-005 | En `StrictMode` (desarrollo) el historial guardado se sobrescribía con el chat inicial al recargar | Alta | Alta | Verificado |
| DEF-F6-002 | CP-MD-005, CP-MD-006 | Los enlaces de las respuestas no se sanitizaban | Alta | Alta | Verificado |
| DEF-F6-003 | CP-MD-008, CP-MD-009 | Identificadores y punteros de C se mostraban como cursiva (`size_t`, `*p`) | Media | Alta | Verificado |
| DEF-F6-004 | CP-CLI-007 | `formatPrompt` añadía instrucciones ocultas al mensaje del usuario | Media | Media | Verificado |
| DEF-F6-005 | Usab01-FE | Una tabla ancha se recortaba en pantallas angostas | Baja | Media | Corregido (por verificar) |
| DEF-F6-006 | Revisión | El prompt del backend menciona "C/C++" y el proyecto se acotó a C | Baja | Media | Nuevo |

### 12.10 Gestión por Casos

| ID | Acción correctiva |
|---|---|
| DEF-F6-001 | Lectura perezosa del historial antes del primer guardado |
| DEF-F6-002 | `sanitizeUrl` con lista de esquemas permitidos |
| DEF-F6-003 | Reglas de énfasis más estrictas |
| DEF-F6-004 | Función eliminada |
| DEF-F6-005 | `min-width: 0` en las burbujas |
| DEF-F6-006 | Pendiente (backend) |

### 12.11 Seguimiento
Se revisa el estado de cada defecto antes de abrir el Pull Request.

### 12.12 Mitigación
Cada defecto corregido en el frontend tiene un caso de prueba o una verificación manual asociada.

### 12.13 Cierre
Un defecto se cierra cuando su caso se ejecuta y aprueba. DEF-F6-001 a 004 están verificados; DEF-F6-005 espera Usab01-FE y DEF-F6-006 sigue abierto.

## 13. Resultados Finales

| Grupo | Planeados | Aprobados | Fallidos | Pendientes |
|---|---|---|---|---|
| Automatizados (IDs) | 36 | 36 | 0 | 0 |
| Manuales | 4 | — | — | 4 |

### Resultados por Tipo

52 pruebas aprobadas en 6 archivos (algunos IDs agrupan varias variantes).

```mermaid
%%{init: {'themeVariables': {'xyChart': {'plotColorPalette': '#4472C4'}}}}%%
xychart-beta
    title "Casos automatizados aprobados por tipo"
    x-axis ["Funcional", "Seguridad", "Negativa", "Rendimiento", "Carga / Estrés", "Automatizada"]
    y-axis "Casos" 0 --> 20
    bar [18, 6, 9, 1, 1, 1]
```

### Defectos por Severidad

```mermaid
pie showData title Defectos por severidad
    "Alta" : 2
    "Media" : 2
    "Baja" : 2
```

### Defectos por Estado

```mermaid
pie showData title Defectos por estado
    "Verificado" : 4
    "Corregido por verificar" : 1
    "Nuevo" : 1
```

### Cobertura de Requisitos

```mermaid
%%{init: {'themeVariables': {'xyChart': {'plotColorPalette': '#4472C4'}}}}%%
xychart-beta
    title "Casos planeados por requisito"
    x-axis ["FR-10", "FR-07", "FR-04", "FR-11", "FR-20", "NFR-06", "NFR-07", "NFR-08", "NFR-10", "NFR-11"]
    y-axis "Casos" 0 --> 15
    bar [13, 5, 2, 5, 2, 6, 2, 4, 7, 1]
```

### Tiempos de Respuesta

| Caso | Criterio | Estado | Tiempo |
|---|---|---|---|
| Rend01-FE | < 3 s | Aprobada | 24.4 ms |
| Estres01-FE | < 10 s | Aprobada | 139.9 ms |

## 14. Anexos

### Anexo A: Requisitos
`docs/project/03_system_requirements.md`.

### Anexo B: Manual
`frontend/README.md`.

### Anexo C: Configuración del Ambiente
`frontend/package.json`, `frontend/vitest.config.js`, `frontend/vite.config.js`, `frontend/.env.example`.

### Anexo D: Evidencia de Consola

Ejecución en Windows 11 con Vitest 2.1.9 y Vite 5.4.21.

```text
Rend01-FE: 24.4 ms
Estres01-FE: 139.9 ms
 ✓ src/App.test.jsx (7)
 ✓ src/noFuncionales.test.jsx (3)
 ✓ src/api/chatClient.test.js (8)
 ✓ src/hooks/useChat.test.jsx (7)
 ✓ src/test/harness.test.jsx (1)
 ✓ src/utils/markdown.test.jsx (26)
 Test Files  6 passed (6)
      Tests  52 passed (52)

vite build: 39 modules transformed, built in 452ms
```

Arranque del backend (previo a las pruebas manuales; no equivale a Sist01-FE):

```text
INFO:main:ChatService, GroqProvider y PostgresRetriever inicializados correctamente.
INFO:     Application startup complete.
```

### Anexo E: Capturas de Pantalla
Por adjuntar.