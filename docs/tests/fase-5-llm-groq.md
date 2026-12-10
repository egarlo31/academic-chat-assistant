# Módulo de Proveedor LLM (Groq)
 
**Sistema:** Academic Chat Assistant
 
**Módulo:** `GroqProvider`
 
**Versión:** Fase 5
 
**Responsable:** SYFM
 
**Fecha de ejecución:** 04/12/2026
 
## Introducción
 
El presente documento detalla el plan de pruebas del módulo de proveedor LLM del sistema Academic Chat Assistant.
 
El objetivo es validar que la generación de respuestas, los reintentos, la clasificación de errores y el cierre del cliente funcionen correctamente, asegurando la calidad, confiabilidad y desempeño del sistema.
 
## Alcance de Pruebas
 
El proyecto se acota exclusivamente al lenguaje C. Este plan cubre:
 
- Generación de respuestas válidas.
- Reintentos con espera creciente.
- Clasificación de errores y validación de respuestas.
- Configuración y cierre del cliente.
- Rendimiento y concurrencia del proveedor.
 
Las pruebas automatizadas no llaman a Groq. La conexión real se comprueba aparte (Sist01-LLM).
 
## Tipos de Pruebas
 
| Tipo de Prueba | Descripción | Aplicación en la Fase 5 |
| --- | --- | --- |
| **Pruebas Funcionales** | Qué debe hacer el sistema. | CP-LLM-001, 002, 010 |
| **Pruebas No Funcionales** | Cómo debe funcionar. | Rend01-LLM, Estres01-LLM |
| **Pruebas Negativas** | Forzar errores. | CP-LLM-003 a 009, 011, 012 |
| **Pruebas de Carga/Estrés** | Estabilidad ante alto uso. | Estres01-LLM |
| **Pruebas Automatizadas** | Scripts repetibles. | Todas con pytest (`backend/tests/test_groq_provider.py`); Auto01-LLM |
| **Pruebas de Sistema** | Entorno real. | Sist01-LLM |
| **Pruebas de Aceptación** | Satisfacción del usuario. | Pendiente |
| **Pruebas de Rendimiento** | Tiempos de respuesta. | Rend01-LLM |
| **Pruebas de Seguridad** | Protección de datos. | La clave se lee de `.env` y no se versiona |
| **Pruebas de Usabilidad** | Experiencia del usuario. | No aplica: no hay interfaz en este módulo |
| **Pruebas de Validación** | Entradas válidas e inválidas. | CP-LLM-007, 008, 009 |
 
## Requisitos para la Prueba
 
- **Ambiente de Pruebas:** entorno local.
    - **Componentes del entorno:**
        - *Servidor de aplicaciones:* no se requiere.
        - *Base de datos:* no se requiere.
        - *Sistema operativo:* Windows 11.
        - *Cliente de acceso:* cliente Groq falso; real solo en Sist01-LLM.
        - *Red:* solo para Sist01-LLM.
    - **Configuraciones requeridas:**
        - Entorno virtual con `requirements.txt`.
        - Rama `fase-5-llm-groq`.
        - `backend/.env` con `GROQ_API_KEY` (solo Sist01-LLM).
- **Herramientas:**
 
| Herramienta | Propósito |
| --- | --- |
| **pytest y pytest-asyncio** | Ejecución de pruebas asíncronas |
| **unittest.mock** | Cliente y esperas simuladas |
| **backend/scripts/test_connection.py** | Prueba de sistema con Groq |
| **GitHub** | Versiones y defectos |
 
- **Datos de Prueba:**
    - **Datos funcionales necesarios:** mensajes en C; respuestas válidas, vacías y nulas; errores 400, 429, 500, 503, de red y de tiempo.
- **Tipos de Pruebas y Preparativos:**
    - **Funcionales:** éxito, recuperación y cierre.
    - **No Funcionales:** sobrecarga del proveedor.
    - **Negativas:** errores y respuestas inválidas.
    - **Carga/Estrés:** 500 llamadas concurrentes.
    - **Automatizadas:** pytest.
- **Consideraciones Finales:**
    - No compartir ni versionar la clave de Groq.
    - Las pruebas automatizadas no consumen cuota.
    - Los scripts quedan en el repositorio.
 
## Matriz de Trazabilidad de Requerimientos
 
| ID Req | Descripción del Requerimiento | Casos de Prueba Asociados | Tipo de Prueba | Req. del proyecto |
| --- | --- | --- | --- | --- |
| **REQ001** | Generar respuestas con el LLM. | CP-LLM-001, Sist01-LLM | Funcional, Sistema | FR-05 |
| **REQ002** | Recuperarse de fallos temporales. | CP-LLM-002, Auto01-LLM | Funcional, Automatizada | NFR-08 |
| **REQ003** | Clasificar los errores del proveedor. | CP-LLM-003 a 006, 012 | Negativa | FR-11 |
| **REQ004** | Rechazar respuestas inválidas. | CP-LLM-007 a 009 | Negativa, Validación | FR-11 |
| **REQ005** | Validar la configuración y liberar recursos. | CP-LLM-010, 011 | Funcional, Negativa | NFR-10 |
| **REQ006** | Responder adecuadamente bajo carga. | Rend01-LLM, Estres01-LLM | No Funcional, Carga | NFR-07 |
 
## Casos de Prueba
 
### CP-LLM-001: Respuesta exitosa
 
- **ID:** CP-LLM-001
- **Objetivo:** Verificar que se devuelva el texto sin espacios sobrantes.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** Respuesta `"  respuesta  "`.
- **Resultado Esperado:** Devuelve `"respuesta"`; 1 llamada, sin esperas.
- **Estado:** Aprobado
- **Notas:** `test_exito_devuelve_texto_sin_espacios`
 
### CP-LLM-002: Recuperación tras límite de uso
 
- **ID:** CP-LLM-002
- **Objetivo:** Verificar el reintento después de un 429.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** 429 y después éxito.
- **Resultado Esperado:** Devuelve `"OK"`; 2 llamadas y 1 espera.
- **Estado:** Aprobado
- **Notas:** `test_429_y_luego_exito`
 
### CP-LLM-003: Límite de uso persistente
 
- **ID:** CP-LLM-003
- **Objetivo:** Verificar el error al agotar reintentos por 429.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** 429 siempre.
- **Resultado Esperado:** `LLMRateLimitError`; 3 llamadas y 2 esperas.
- **Estado:** Aprobado
- **Notas:** `test_error_persistente_agota_reintentos[CP-LLM-003]`
 
### CP-LLM-004: Error 500 persistente
 
- **ID:** CP-LLM-004
- **Objetivo:** Verificar el error al fallar el servidor.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** 500 siempre.
- **Resultado Esperado:** `LLMProviderError`; 3 llamadas y 2 esperas.
- **Estado:** Aprobado
- **Notas:** `test_error_persistente_agota_reintentos[CP-LLM-004]`
 
### CP-LLM-005: Error de cliente 400
 
- **ID:** CP-LLM-005
- **Objetivo:** Verificar que un error de cliente no se reintente.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** 400.
- **Resultado Esperado:** `LLMProviderError`; 1 llamada, sin esperas.
- **Estado:** Aprobado
- **Notas:** `test_error_400_no_se_reintenta`
 
### CP-LLM-006: Tiempo de espera persistente
 
- **ID:** CP-LLM-006
- **Objetivo:** Verificar el error por tiempo de espera.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** `APITimeoutError` siempre.
- **Resultado Esperado:** `LLMTimeoutError`; 3 llamadas y 2 esperas.
- **Estado:** Aprobado
- **Notas:** `test_error_persistente_agota_reintentos[CP-LLM-006]`
 
### CP-LLM-007: Respuesta sin opciones
 
- **ID:** CP-LLM-007
- **Objetivo:** Verificar el rechazo de una respuesta sin `choices`.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** `choices` = [].
- **Resultado Esperado:** `LLMProviderError`; sin reintento.
- **Estado:** Aprobado
- **Notas:** `test_respuesta_invalida[CP-LLM-007]`
 
### CP-LLM-008: Contenido vacío
 
- **ID:** CP-LLM-008
- **Objetivo:** Verificar el rechazo de contenido vacío.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** `content` = "".
- **Resultado Esperado:** `LLMProviderError`; sin reintento.
- **Estado:** Aprobado
- **Notas:** `test_respuesta_invalida[CP-LLM-008]`
 
### CP-LLM-009: Contenido nulo
 
- **ID:** CP-LLM-009
- **Objetivo:** Verificar el rechazo de contenido nulo.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** `content` = None.
- **Resultado Esperado:** `LLMProviderError`; sin reintento.
- **Estado:** Aprobado
- **Notas:** `test_respuesta_invalida[CP-LLM-009]`
 
### CP-LLM-010: Cierre del cliente
 
- **ID:** CP-LLM-010
- **Objetivo:** Verificar que `close()` cierre el cliente.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** Llamada a `close()`.
- **Resultado Esperado:** `client.close()` se ejecuta una vez.
- **Estado:** Aprobado
- **Notas:** `test_close_cierra_el_cliente_una_vez`
 
### CP-LLM-011: Configuración sin API key
 
- **ID:** CP-LLM-011
- **Objetivo:** Verificar el error si falta la clave.
- **Precondiciones:** Variable `GROQ_API_KEY` eliminada.
- **Entradas:** Sin `GROQ_API_KEY`.
- **Resultado Esperado:** `LLMConfigurationError` al construir el proveedor.
- **Estado:** Aprobado
- **Notas:** `test_sin_api_key_falla_la_configuracion`
 
### CP-LLM-012: Fallo de conexión persistente
 
- **ID:** CP-LLM-012
- **Objetivo:** Verificar el error por fallo de red.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** `APIConnectionError` siempre.
- **Resultado Esperado:** `LLMProviderError`; 3 llamadas y 2 esperas.
- **Estado:** Aprobado
- **Notas:** `test_error_persistente_agota_reintentos[CP-LLM-012]`
 
### Rend01-LLM: Tiempo propio del proveedor
 
- **ID:** Rend01-LLM
- **Objetivo:** Medir la sobrecarga de `GroqProvider`.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** 100 llamadas consecutivas.
- **Resultado Esperado:** Promedio < 3 segundos.
- **Estado:** Aprobado
- **Notas:** `test_rend01_llm_sobrecarga_del_proveedor`
 
### Estres01-LLM: Llamadas concurrentes
 
- **ID:** Estres01-LLM
- **Objetivo:** Evaluar el proveedor ante muchas llamadas.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** 500 llamadas concurrentes.
- **Resultado Esperado:** Éxito >= 95 %; total < 4 segundos.
- **Estado:** Aprobado
- **Notas:** `test_estres01_llm_500_llamadas_concurrentes`
 
### Auto01-LLM: Recuperación y cierre automatizados
 
- **ID:** Auto01-LLM
- **Objetivo:** Automatizar fallos temporales, recuperación y cierre.
- **Precondiciones:** `GroqProvider` con cliente falso; `max_retries` = 2; `asyncio.sleep` simulado.
- **Entradas:** Timeout, 503 y éxito.
- **Resultado Esperado:** Devuelve `"recuperado"`; 2 esperas; cliente cerrado.
- **Estado:** Aprobado
- **Notas:** `test_auto01_llm_recuperacion_y_cierre`
 
### Sist01-LLM: Conexión real con Groq
 
- **ID:** Sist01-LLM
- **Objetivo:** Verificar una llamada real y el parámetro `max_completion_tokens`.
- **Precondiciones:** `backend/.env` con una clave válida y conexión a internet.
- **Entradas:** `python backend/scripts/test_connection.py`.
- **Resultado Esperado:** Se recibe una respuesta sin error 400.
- **Estado:** Aprobado
- **Notas:** No publicar la clave.
 
## Criterios de Aceptación por Pruebas
 
### CP-LLM-001 – Respuesta exitosa
 
- Devuelve `"respuesta"`; 1 llamada, sin esperas.
- No se realizan peticiones de red.
 
### CP-LLM-002 – Recuperación tras límite de uso
 
- Devuelve `"OK"`; 2 llamadas y 1 espera.
- No se realizan peticiones de red.
 
### CP-LLM-003 – Límite de uso persistente
 
- `LLMRateLimitError`; 3 llamadas y 2 esperas.
- No se realizan peticiones de red.
 
### CP-LLM-004 – Error 500 persistente
 
- `LLMProviderError`; 3 llamadas y 2 esperas.
- No se realizan peticiones de red.
 
### CP-LLM-005 – Error de cliente 400
 
- `LLMProviderError`; 1 llamada, sin esperas.
- No se realizan peticiones de red.
 
### CP-LLM-006 – Tiempo de espera persistente
 
- `LLMTimeoutError`; 3 llamadas y 2 esperas.
- No se realizan peticiones de red.
 
### CP-LLM-007 – Respuesta sin opciones
 
- `LLMProviderError`; sin reintento.
- No se realizan peticiones de red.
 
### CP-LLM-008 – Contenido vacío
 
- `LLMProviderError`; sin reintento.
- No se realizan peticiones de red.
 
### CP-LLM-009 – Contenido nulo
 
- `LLMProviderError`; sin reintento.
- No se realizan peticiones de red.
 
### CP-LLM-010 – Cierre del cliente
 
- `client.close()` se ejecuta una vez.
- No se realizan peticiones de red.
 
### CP-LLM-011 – Configuración sin API key
 
- `LLMConfigurationError` al construir el proveedor.
- No se realizan peticiones de red.
 
### CP-LLM-012 – Fallo de conexión persistente
 
- `LLMProviderError`; 3 llamadas y 2 esperas.
- No se realizan peticiones de red.
 
### Rend01-LLM – Tiempo propio del proveedor
 
- Promedio < 3 segundos.
- No se realizan peticiones de red.
 
### Estres01-LLM – Llamadas concurrentes
 
- Éxito >= 95 %; total < 4 segundos.
- No se realizan peticiones de red.
 
### Auto01-LLM – Recuperación y cierre automatizados
 
- Devuelve `"recuperado"`; 2 esperas; cliente cerrado.
- No se realizan peticiones de red.
 
### Sist01-LLM – Conexión real con Groq
 
- La respuesta es texto no vacío.
- El modelo configurado acepta la petición.
 
## Criterios Generales de Aprobación
 
| ID | Criterio | Detalle | Situación |
| --- | --- | --- | --- |
| **A01** | Cobertura | Se ejecuta al menos el 95 % de los casos funcionales. | Cumple: 3 de 3 |
| **A02** | Tasa de éxito | Al menos el 90 % de los casos pasan. | Cumple: 16 de 16 |
| **A03** | Sin defectos críticos | Ningún defecto crítico o alto abierto. | Cumple en este módulo: sin defectos |
| **A04** | Validación del usuario | Aprobación del usuario final. | Pendiente |
| **A05** | Rendimiento | Funciones clave en menos de 3 segundos. | Cumple en la sobrecarga del proveedor (Rend01-LLM); no mide la latencia de Groq |
| **A06** | Seguridad | La clave no aparece en el repositorio ni en la salida. | Cumple: `.env` está en `.gitignore` y la salida no muestra la clave |
 
## Criterios de Rechazo
 
| ID | Criterio | Detalle | ¿Se presenta? |
| --- | --- | --- | --- |
| **R01** | Casos fallidos | Más del 10 % de los casos funcionales fallan. | No |
| **R02** | Defectos críticos | Errores que impidan generar respuestas. | No |
| **R03** | Baja usabilidad | Mensajes de error incomprensibles. | No evaluado |
| **R04** | Inconsistencia de datos | La respuesta se altera o se pierde. | No |
| **R05** | Incumplimiento de seguridad | Se expone la clave de Groq. | No |
 
## Guion de Pruebas
 
### CP-LLM-001 – Respuesta exitosa
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | Respuesta `"  respuesta  "` | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | Devuelve `"respuesta"`; 1 llamada, sin esperas. | [✓] | Aprobado | — |
 
### CP-LLM-002 – Recuperación tras límite de uso
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | 429 y después éxito | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | Devuelve `"OK"`; 2 llamadas y 1 espera. | [✓] | Aprobado | — |
 
### CP-LLM-003 – Límite de uso persistente
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | 429 siempre | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMRateLimitError`; 3 llamadas y 2 esperas. | [✓] | Aprobado | — |
 
### CP-LLM-004 – Error 500 persistente
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | 500 siempre | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMProviderError`; 3 llamadas y 2 esperas. | [✓] | Aprobado | — |
 
### CP-LLM-005 – Error de cliente 400
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | 400 | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMProviderError`; 1 llamada, sin esperas. | [✓] | Aprobado | — |
 
### CP-LLM-006 – Tiempo de espera persistente
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | `APITimeoutError` siempre | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMTimeoutError`; 3 llamadas y 2 esperas. | [✓] | Aprobado | — |
 
### CP-LLM-007 – Respuesta sin opciones
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | `choices` = [] | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMProviderError`; sin reintento. | [✓] | Aprobado | — |
 
### CP-LLM-008 – Contenido vacío
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | `content` = "" | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMProviderError`; sin reintento. | [✓] | Aprobado | — |
 
### CP-LLM-009 – Contenido nulo
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | `content` = None | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMProviderError`; sin reintento. | [✓] | Aprobado | — |
 
### CP-LLM-010 – Cierre del cliente
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | Llamada a `close()` | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `client.close()` se ejecuta una vez. | [✓] | Aprobado | — |
 
### CP-LLM-011 – Configuración sin API key
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | Sin `GROQ_API_KEY` | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMConfigurationError` al construir el proveedor. | [✓] | Aprobado | — |
 
### CP-LLM-012 – Fallo de conexión persistente
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | `APIConnectionError` siempre | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | `LLMProviderError`; 3 llamadas y 2 esperas. | [✓] | Aprobado | — |
 
### Rend01-LLM – Tiempo propio del proveedor
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | 100 llamadas consecutivas | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | Promedio < 3 segundos. | [✓] | Aprobado | — |
 
### Estres01-LLM – Llamadas concurrentes
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | 500 llamadas concurrentes | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | Éxito >= 95 %; total < 4 segundos. | [✓] | Aprobado | — |
 
### Auto01-LLM – Recuperación y cierre automatizados
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | Timeout, 503 y éxito | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | Devuelve `"recuperado"`; 2 esperas; cliente cerrado. | [✓] | Aprobado | — |
 
### Sist01-LLM – Conexión real con Groq
 
| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar el escenario | Configuración de prueba | Entorno listo | [✓] | Aprobado | — |
| 2 | Ejecutar la operación | Script de conexión | Operación ejecutada | [✓] | Aprobado | — |
| 3 | Verificar el resultado | Salida y llamadas | Respuesta recibida | [✓] | Aprobado | — |
 
### Script de automatización Auto01-LLM
 
```python
# Auto01-LLM
async def test_auto01_llm_recuperacion_y_cierre(proveedor, cliente, espera) -> None:
    cliente.chat.completions.create.side_effect = [
        APITimeoutError(request=PETICION),
        error_http(APIStatusError, 503),
        groq_response("recuperado"),
    ]
 
    assert await proveedor.generate(MENSAJES) == "recuperado"
    await proveedor.close()
 
    assert espera.await_count == 2
    cliente.close.assert_awaited_once()
```
 
## Defectos por Tipo de Prueba
 
No se detectaron defectos en la ejecución del 04/12/2026.
 
| Tipo | Defectos |
| --- | --- |
| Funcional | 0 |
| Negativa y validación | 0 |
| No funcional y carga | 0 |
| Automatizada | 0 |
| Sistema | 0 |
 
## Registro de Resultados
 
| ID Caso de Prueba | Descripción | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- |
| **CP-LLM-001** | Respuesta exitosa | Devuelve `"respuesta"`; 1 llamada, sin esperas. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-002** | Recuperación tras límite de uso | Devuelve `"OK"`; 2 llamadas y 1 espera. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-003** | Límite de uso persistente | `LLMRateLimitError`; 3 llamadas y 2 esperas. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-004** | Error 500 persistente | `LLMProviderError`; 3 llamadas y 2 esperas. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-005** | Error de cliente 400 | `LLMProviderError`; 1 llamada, sin esperas. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-006** | Tiempo de espera persistente | `LLMTimeoutError`; 3 llamadas y 2 esperas. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-007** | Respuesta sin opciones | `LLMProviderError`; sin reintento. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-008** | Contenido vacío | `LLMProviderError`; sin reintento. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-009** | Contenido nulo | `LLMProviderError`; sin reintento. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-010** | Cierre del cliente | `client.close()` se ejecuta una vez. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-011** | Configuración sin API key | `LLMConfigurationError` al construir el proveedor. | Coincide con lo esperado | Aprobado | - |
| **CP-LLM-012** | Fallo de conexión persistente | `LLMProviderError`; 3 llamadas y 2 esperas. | Coincide con lo esperado | Aprobado | - |
| **Rend01-LLM** | Tiempo propio del proveedor | Promedio < 3 segundos. | Prueba aprobada | Aprobado | Cliente falso |
| **Estres01-LLM** | Llamadas concurrentes | Éxito >= 95 %; total < 4 segundos. | Prueba aprobada | Aprobado | Cliente falso |
| **Auto01-LLM** | Recuperación y cierre automatizados | Devuelve `"recuperado"`; 2 esperas; cliente cerrado. | Prueba aprobada | Aprobado | - |
| **Sist01-LLM** | Conexión real | Respuesta sin error | Coincide con lo esperado | Aprobado | - |
 
## Plan de Gestión de Defectos
 
### Objetivo
 
Gestionar los defectos del proveedor LLM desde su detección hasta su cierre.
 
### Alcance
 
CP-LLM-001 a 012, Rend01-LLM, Estres01-LLM, Auto01-LLM, Sist01-LLM y la regresión.
 
### Etapas
 
| Etapa | Acción |
| --- | --- |
| **1. Detección** | Registrar ID, severidad, prioridad, pasos y entorno. |
| **2. Clasificación** | Crítica, Alta, Media o Baja. |
| **3. Asignación** | Asignar un responsable. |
| **4. Corrección** | Aplicar el cambio y registrarlo en Git. |
| **5. Re-prueba** | Ejecutar el caso relacionado. |
| **6. Cierre** | Cerrar o devolver a corrección. |
| **7. Registro histórico** | Conservar el defecto documentado. |
 
### Ciclo de Vida del Defecto
 
| Estado del Defecto | Descripción |
| --- | --- |
| Nuevo | Reportado. |
| Asignado | Con responsable. |
| En Progreso | En corrección. |
| Resuelto | Corregido, sin verificar. |
| Verificado | Corrección validada. |
| Reabierto | Persiste. |
| Cerrado | Solucionado. |
| Rechazado | No válido. |
 
### Clasificación de Severidad y Prioridad
 
| Severidad | Descripción |
| --- | --- |
| **Crítica** | Afecta el funcionamiento principal. |
| **Alta** | Afecta una funcionalidad importante. |
| **Media** | Afecta parcialmente, con alternativa. |
| **Baja** | Menor o estética. |
 
### Herramienta para la Gestión
 
GitHub Issues.
 
### Plantilla de Registro de Defecto
 
| Campo | Descripción |
| --- | --- |
| **ID del Defecto** | DEF-F5-NNN |
| **Caso de Prueba Relacionado** | CP-LLM-NNN |
| **Descripción** | Comportamiento erróneo |
| **Severidad** | Crítica, Alta, Media, Baja |
| **Prioridad** | Alta, Media, Baja |
| **Estado** | Según el ciclo de vida |
| **Responsable** | Persona asignada |
| **Fecha de Detección** | Fecha del hallazgo |
| **Fecha de Resolución** | Fecha de cierre |
| **Observaciones** | Comentarios |
 
### Registro de Defectos
 
Sin defectos registrados al 04/12/2026.
 
### Gestión por Casos de Prueba
 
| Caso | Posible Defecto Detectado | Acción de Gestión |
| --- | --- | --- |
| **CP-LLM-001** | Texto alterado o vacío | Severidad Alta |
| **CP-LLM-002** | No reintenta | Severidad Alta |
| **CP-LLM-003** | Error mal clasificado | Severidad Media |
| **CP-LLM-004** | Reintentos infinitos | Severidad Alta |
| **CP-LLM-005** | Reintenta un error no recuperable | Severidad Media |
| **CP-LLM-006** | Error mal clasificado | Severidad Media |
| **CP-LLM-007** | Excepción no controlada | Severidad Alta |
| **CP-LLM-008** | Respuesta vacía entregada | Severidad Media |
| **CP-LLM-009** | Excepción no controlada | Severidad Alta |
| **CP-LLM-010** | Conexiones abiertas | Severidad Media |
| **CP-LLM-011** | Arranque sin configuración válida | Severidad Crítica |
| **CP-LLM-012** | Error de red sin control | Severidad Alta |
| **Rend01-LLM** | Sobrecarga excesiva | Análisis de rendimiento |
| **Estres01-LLM** | Fallos bajo concurrencia | Análisis de capacidad |
| **Auto01-LLM** | No se recupera | Prioridad Alta |
| **Sist01-LLM** | El modelo rechaza un parámetro | Severidad Crítica |
 
### Procedimiento de Seguimiento
 
- Revisar defectos antes de cada Pull Request.
- Medir abiertos contra cerrados y tiempo de resolución.
 
### Plan de Mitigación y Resolución
 
- Priorizar defectos críticos y altos.
- Ejecutar la regresión en cada cambio.
 
### Criterio de Cierre de Defectos
 
- Corregido, verificado en pruebas y documentado en el historial de versiones.
 
## Resultados Finales
 
Los 16 casos pasaron el 04/12/2026. La suite del backend en la rama `fase-5-llm-groq` dio 26 de 26. La conexión real con Groq respondió correctamente, así que el modelo acepta `max_completion_tokens`.
 
| Tipo | Planificadas | Ejecutadas | Aprobadas | Fallidas |
| --- | --- | --- | --- | --- |
| Funcionales | 3 | 3 | 3 | 0 |
| Negativas y validación | 9 | 9 | 9 | 0 |
| Rendimiento | 1 | 1 | 1 | 0 |
| Carga/Estrés | 1 | 1 | 1 | 0 |
| Automatizadas | 1 | 1 | 1 | 0 |
| Sistema | 1 | 1 | 1 | 0 |
| **Total** | **16** | **16** | **16** | **0** |
 
```mermaid
%%{init: {'themeVariables': {'xyChart': {'plotColorPalette': '#4472C4'}}}}%%
xychart-beta
    title "Casos aprobados por tipo"
    x-axis ["Funcionales", "Negativas", "Rendimiento", "Estres", "Automatizadas", "Sistema"]
    y-axis "Casos" 0 --> 9
    bar [3, 9, 1, 1, 1, 1]
```
 
### Cobertura de Requisitos
 
REQ001 a REQ006 están cubiertos.
 
```mermaid
pie showData
    title Cobertura de requisitos
    "Cubiertos" : 6
```
 
### Tiempos de Respuesta
 
| Prueba | Límite | Resultado | Valor medido |
| --- | --- | --- | --- |
| Rend01-LLM | Promedio < 3 s | Aprobada | Promedio: 0.019 ms |
| Estres01-LLM | Total < 4 s | Aprobada | Total: 12.7 ms |
 
```mermaid
%%{init: {'themeVariables': {'xyChart': {'plotColorPalette': '#4472C4'}}}}%%
xychart-beta
    title "Tiempos medidos en milisegundos"
    x-axis ["Rend01 promedio por llamada", "Estres01 total 500 llamadas"]
    y-axis "ms" 0 --> 15
    bar [0.019, 12.7]
```
 
Los tiempos usan un cliente falso: miden solo el código de `GroqProvider`, no la latencia de Groq.
 
 
## Anexos
 
- **Documento de Requerimientos:** `docs/project/03_system_requirements.md`.
- **Manual de Usuario:** `backend/README.md`.
- **Configuración del entorno:** `pytest.ini`, `requirements.txt`, `backend/.env.example`.
- **Evidencia de ejecución (extracto, 04/12/2026, Windows 11, Python 3.14.0):**
 
```text
collected 26 items
============ 26 passed, 13 warnings in 0.20s ============
> python backend/scripts/test_connection.py
Respuesta recibida:
Conexión exitosa.
```

 