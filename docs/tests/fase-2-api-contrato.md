# Módulo de API de Chat y Contrato

**Sistema:** Academic Chat Assistant

**Módulo:** API de chat y contrato (`POST /api/v1/chat`)

**Versión:** Fase 2

**Responsable:** SYFM

**Fecha de ejecución:** 04/12/2026

## Introducción

El presente documento detalla el plan de pruebas del módulo de API de chat del sistema Academic Chat Assistant, un tutor académico de C.

El objetivo es validar que la consulta, la respuesta con fuentes, la validación de entradas y el manejo de errores funcionen correctamente, asegurando la calidad, confiabilidad y desempeño del sistema.

## Alcance de Pruebas

**El proyecto se acota exclusivamente al lenguaje C.** 

Este plan cubre las funcionalidades siguientes:

- Consulta con datos válidos y respuesta con fuentes.
- Contrato JSON de la respuesta.
- Validación de datos de entrada.
- Manejo de errores del proveedor LLM, de la recuperación documental y del servicio.
- Comprobación del rendimiento bajo carga.

Quedan fuera: memoria conversacional, interfaz web (Fase 6) y servicios reales de Groq, PostgreSQL y Ollama.

## Tipos de Pruebas

| Tipo de Prueba | Descripción | Aplicación en la Fase 2 |
| --- | --- | --- |
| **Pruebas Funcionales** | Verifican qué debe hacer el sistema. | CP-API-001, 002, 003, 011 |
| **Pruebas No Funcionales** | Evalúan cómo debe funcionar el sistema. | Rend01, Estres01 |
| **Pruebas Negativas** | Fuerzan errores para verificar su manejo. | CP-API-004 a 010 y 012 |
| **Pruebas de Carga/Estrés** | Miden la estabilidad ante alto uso. | Estres01 |
| **Pruebas Automatizadas** | Scripts repetibles. | Todos los casos con pytest; Auto01 y Auto02 por HTTP |
| **Pruebas de Sistema** | Verifican el sistema completo en su entorno real. | No ejecutadas en esta fase |
| **Pruebas de Aceptación** | Validan que satisface al usuario final. | Pendientes |
| **Pruebas de Rendimiento** | Miden tiempos de respuesta y carga. | Rend01 |
| **Pruebas de Seguridad** | Verifican autenticación y protección de datos. | Parcial: errores sin detalles internos (CP-API-006 a 010). No existe autenticación |
| **Pruebas de Usabilidad** | Evalúan la experiencia del usuario. | No aplica: la interfaz es de la Fase 6 |
| **Pruebas de Validación** | Confirman entradas válidas e inválidas. | CP-API-004, 005, Auto02 |

## Requisitos para la Prueba

- **Ambiente de Pruebas:** entorno local aislado con dobles de prueba.
    - **Componentes del entorno:**
        - *Servidor de aplicaciones:* FastAPI (`TestClient`; uvicorn para Rend01, Estres01 y Auto).
        - *Base de datos:* no se usa; `FakeRetriever` la sustituye.
        - *Sistema operativo:* Windows 11 Home Single Language.
        - *Cliente de acceso:* `TestClient` y `httpx`.
        - *Red:* solo la interfaz local (127.0.0.1).
    - **Configuraciones requeridas:**
        - Entorno virtual con `requirements.txt` instalado.
        - Rama `fase-2-api-contrato`.
        - `pytest.ini` con `asyncio_mode = auto`.
- **Herramientas:**

| Herramienta | Propósito |
| --- | --- |
| **pytest 9.2.0** | Ejecución de pruebas |
| **pytest-asyncio 1.5.0** | Pruebas asíncronas |
| **FastAPI TestClient** | Validación del servicio REST |
| **uvicorn y httpx** | Servidor y cliente para carga y automatización |
| **GitHub** | Control de versiones y gestión de defectos |

- **Datos de Prueba:**
    - **Datos funcionales necesarios:**
        - Fragmentos con texto, score, título y URL.
        - Mensajes válidos, vacíos, con solo espacios y de 4001 caracteres.
        - Errores simulados del LLM y del retriever.
        - Volumen: 2 y 5 fragmentos para funcionales; 500 peticiones para carga.
- **Tipos de Pruebas y Preparativos:**
    - **Funcionales:** respuesta, fuentes y contrato.
    - **No Funcionales:** tiempo de respuesta.
    - **Negativas:** entradas inválidas y fallos de dependencias.
    - **Carga/Estrés:** 500 peticiones concurrentes.
    - **Automatizadas:** ejecución repetible con pytest.
- **Consideraciones Finales:**
    - El entorno debe tener las dependencias antes de iniciar.
    - Las pruebas de carga deben ejecutarse sin otras tareas pesadas.
    - Los scripts se almacenan en el repositorio versionado.
    - Cada prueba crea sus propios dobles, sin estado que restaurar.

## Matriz de Trazabilidad de Requerimientos

La última columna relaciona cada requisito con `docs/project/03_system_requirements.md`.

| ID Req | Descripción del Requerimiento | Casos de Prueba Asociados | Tipo de Prueba | Req. del proyecto |
| --- | --- | --- | --- | --- |
| **REQ001** | El sistema debe responder una consulta válida. | CP-API-001, 002 | Funcional | FR-07 |
| **REQ002** | El sistema debe entregar las fuentes consultadas. | CP-API-001, 003, 011 | Funcional | FR-20 |
| **REQ003** | El sistema debe validar la entrada. | CP-API-004, 005 | Negativa, Validación | FR-04 |
| **REQ004** | El sistema debe informar los errores del LLM. | CP-API-006, 007, 008, 010 | Negativa | FR-11, NFR-08 |
| **REQ005** | El sistema debe informar fallos de recuperación y de servicio. | CP-API-009, 012 | Negativa | FR-11, NFR-08 |
| **REQ006** | El sistema debe responder en un tiempo adecuado. | Rend01 | No Funcional | NFR-07 |
| **REQ007** | El sistema debe responder adecuadamente bajo carga. | Estres01 | No Funcional, Carga | NFR-08 |
| **REQ008** | El sistema debe permitir automatizar flujos frecuentes. | Auto01, Auto02 | Automatizadas | NFR-16 |

## Casos de Prueba

### CP-API-001: Respuesta con fuentes

- **ID:** CP-API-001
- **Objetivo:** Verificar que una consulta válida devuelva la respuesta y sus fuentes.
- **Precondiciones:** App de prueba con la ruta real; retriever con 2 fragmentos.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 200; `answer` = "respuesta simulada"; primera fuente "Punteros en C", score 0.91.
- **Estado:** Aprobado
- **Notas:** `test_respuesta_con_answer_y_sources`

### CP-API-002: Consulta sin resultados

- **ID:** CP-API-002
- **Objetivo:** Verificar la respuesta cuando no se recuperan fragmentos.
- **Precondiciones:** App de prueba con la ruta real; retriever vacío.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 200; `sources` es una lista vacía.
- **Estado:** Aprobado
- **Notas:** `test_respuesta_sin_resultados_devuelve_sources_vacio`

### CP-API-003: Propagación de fuentes

- **ID:** CP-API-003
- **Objetivo:** Verificar que cada fragmento genere una fuente, en el mismo orden.
- **Precondiciones:** App de prueba con la ruta real; retriever con 5 fragmentos; `RAG_TOP_K` = 5.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 200; 5 fuentes iguales a los fragmentos y en orden.
- **Estado:** Aprobado
- **Notas:** `test_sources_se_propagan_uno_a_uno_y_en_orden`

### CP-API-004: Mensaje vacío

- **ID:** CP-API-004
- **Objetivo:** Verificar que se rechace un mensaje vacío.
- **Precondiciones:** App de prueba con la ruta real.
- **Entradas:** `{"message": ""}`
- **Resultado Esperado:** HTTP 422; no se llama al retriever ni al LLM.
- **Estado:** Aprobado
- **Notas:** `test_mensaje_invalido_devuelve_422[CP-API-004-vacio]`

### CP-API-005: Mensaje demasiado largo

- **ID:** CP-API-005
- **Objetivo:** Verificar el límite máximo del mensaje.
- **Precondiciones:** App de prueba con la ruta real.
- **Entradas:** `message` de 4001 caracteres.
- **Resultado Esperado:** HTTP 422; no se llama al retriever ni al LLM.
- **Estado:** Aprobado
- **Notas:** `test_mensaje_invalido_devuelve_422[CP-API-005-4001-caracteres]`

### CP-API-006: Límite de uso del LLM

- **ID:** CP-API-006
- **Objetivo:** Verificar el manejo del límite de uso del proveedor.
- **Precondiciones:** App de prueba con la ruta real; LLM falso que lanza `LLMRateLimitError`.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 429; "El asistente está ocupado. Intenta de nuevo más tarde."
- **Estado:** Aprobado
- **Notas:** `test_errores_del_llm_se_mapean_a_http[CP-API-006]`

### CP-API-007: Fallo del proveedor LLM

- **ID:** CP-API-007
- **Objetivo:** Verificar el manejo de un fallo del proveedor.
- **Precondiciones:** App de prueba con la ruta real; LLM falso que lanza `LLMProviderError`.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 502; "No fue posible obtener una respuesta del asistente."
- **Estado:** Aprobado
- **Notas:** `test_errores_del_llm_se_mapean_a_http[CP-API-007]`

### CP-API-008: LLM mal configurado

- **ID:** CP-API-008
- **Objetivo:** Verificar el manejo de un error de configuración.
- **Precondiciones:** App de prueba con la ruta real; LLM falso que lanza `LLMConfigurationError`.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 503; "El asistente no está configurado correctamente."
- **Estado:** Aprobado
- **Notas:** `test_errores_del_llm_se_mapean_a_http[CP-API-008]`

### CP-API-009: Fallo de recuperación documental

- **ID:** CP-API-009
- **Objetivo:** Verificar el manejo de un fallo al recuperar documentos.
- **Precondiciones:** App de prueba con la ruta real; retriever falso que lanza `RetrievalError`.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 503; "No fue posible consultar la documentación. Intenta más tarde."; no se llama al LLM.
- **Estado:** Aprobado
- **Notas:** `test_error_de_retrieval_devuelve_503_sin_llamar_al_llm`. Ver DEF-F2-002.

### CP-API-010: Tiempo de espera del LLM

- **ID:** CP-API-010
- **Objetivo:** Verificar el manejo del tiempo de espera agotado.
- **Precondiciones:** App de prueba con la ruta real; LLM falso que lanza `LLMTimeoutError`.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 504; "El modelo tardó demasiado en responder."
- **Estado:** Aprobado
- **Notas:** `test_errores_del_llm_se_mapean_a_http[CP-API-010]`

### CP-API-011: Contrato de la respuesta

- **ID:** CP-API-011
- **Objetivo:** Verificar la estructura y los tipos del JSON.
- **Precondiciones:** App de prueba con la ruta real; retriever con 2 fragmentos.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** Solo `answer` (texto) y `sources`; cada fuente solo con `title`, `url` (texto) y `score` (decimal).
- **Estado:** Aprobado
- **Notas:** `test_contrato_de_la_respuesta`

### CP-API-012: Servicio no disponible

- **ID:** CP-API-012
- **Objetivo:** Verificar la respuesta cuando el servicio no está inicializado.
- **Precondiciones:** App de prueba sin `app.state.chat_service`.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 503; "El servicio de chat no está disponible."
- **Estado:** Aprobado
- **Notas:** `test_sin_chat_service_devuelve_503`

### Rend01: Tiempo de respuesta

- **ID:** Rend01
- **Objetivo:** Medir el tiempo de respuesta de la API.
- **Precondiciones:** Servidor temporal con dobles de prueba.
- **Entradas:** 100 peticiones válidas consecutivas.
- **Resultado Esperado:** Todas con HTTP 200; promedio < 3 segundos.
- **Estado:** Aprobado
- **Notas:** `test_rend01_tiempo_de_respuesta`. No incluye Groq, PostgreSQL ni Ollama.

### Estres01: Peticiones concurrentes

- **ID:** Estres01
- **Objetivo:** Evaluar la API ante muchas solicitudes simultáneas.
- **Precondiciones:** Servidor temporal con dobles de prueba.
- **Entradas:** 500 peticiones concurrentes.
- **Resultado Esperado:** Éxito >= 95 %; promedio < 4 segundos; el servidor sigue respondiendo.
- **Estado:** Aprobado
- **Notas:** `test_estres01_500_peticiones_concurrentes`

### Auto01: Automatización del flujo de consulta

- **ID:** Auto01
- **Objetivo:** Automatizar una consulta completa por HTTP.
- **Precondiciones:** uvicorn y httpx instalados.
- **Entradas:** `{"message": "¿Qué es un puntero en C?"}`
- **Resultado Esperado:** HTTP 200 con la respuesta y 2 fuentes.
- **Estado:** Aprobado
- **Notas:** `test_auto01_flujo_de_consulta`

### Auto02: Automatización de rechazo y corrección

- **ID:** Auto02
- **Objetivo:** Automatizar un rechazo seguido de una consulta corregida.
- **Precondiciones:** uvicorn y httpx instalados.
- **Entradas:** Mensaje con solo espacios y después un mensaje válido.
- **Resultado Esperado:** Primero HTTP 422; después HTTP 200.
- **Estado:** Aprobado
- **Notas:** `test_auto02_rechazo_y_correccion`

## Criterios de Aceptación por Pruebas

### CP-API-001 – Respuesta con fuentes

- Responde HTTP 200.
- Incluye la respuesta generada.
- La primera fuente muestra título, URL y score correctos.

### CP-API-002 – Consulta sin resultados

- Responde HTTP 200.
- `sources` está vacío.
- No se produce error.

### CP-API-003 – Propagación de fuentes

- No se pierde ni se duplica ninguna fuente.
- El orden del retriever se conserva.

### CP-API-004 – Mensaje vacío

- Responde HTTP 422.
- No consume retriever ni LLM.

### CP-API-005 – Mensaje demasiado largo

- Responde HTTP 422.
- No consume retriever ni LLM.

### CP-API-006 – Límite de uso del LLM

- Responde HTTP 429 con el mensaje definido.
- No expone detalles internos.

### CP-API-007 – Fallo del proveedor LLM

- Responde HTTP 502 con el mensaje definido.
- No expone detalles internos.

### CP-API-008 – LLM mal configurado

- Responde HTTP 503 con el mensaje definido.
- No expone detalles internos.

### CP-API-009 – Fallo de recuperación documental

- Responde HTTP 503 con el mensaje definido.
- No genera una respuesta sin contexto.

### CP-API-010 – Tiempo de espera del LLM

- Responde HTTP 504 con el mensaje definido.
- No expone detalles internos.

### CP-API-011 – Contrato de la respuesta

- No hay claves faltantes ni sobrantes.
- Los tipos de datos son correctos.

### CP-API-012 – Servicio no disponible

- Responde HTTP 503 controlado.
- No se produce `AttributeError` ni error 500.

### Rend01 – Tiempo de respuesta

- Las 100 peticiones responden 200.
- Promedio menor de 3 segundos.

### Estres01 – Peticiones concurrentes

- Soporta 500 peticiones concurrentes.
- Tasa de éxito mayor o igual a 95 %.
- Promedio menor de 4 segundos.
- No hay caída del servidor.

### Auto01 – Automatización del flujo de consulta

- El script envía la consulta y verifica respuesta y fuentes sin intervención.

### Auto02 – Automatización de rechazo y corrección

- La entrada inválida se rechaza.
- La corrección se procesa correctamente.

## Criterios Generales de Aprobación

| ID | Criterio | Detalle | Situación al 04/12/2026 |
| --- | --- | --- | --- |
| **A01** | Cobertura | Se ejecuta al menos el 95 % de los casos funcionales. | Cumple: 4 de 4 funcionales ejecutados |
| **A02** | Tasa de éxito | Al menos el 90 % de los casos pasan sin fallos. | Cumple: 16 de 16 casos |
| **A03** | Sin defectos críticos | Ningún defecto crítico o alto abierto al cierre. | **No cumple:** DEF-F2-002 (Alta) abierto, depende de la Fase 4 |
| **A04** | Validación del usuario | El módulo es aprobado por el usuario final. | Pendiente |
| **A05** | Rendimiento | Las funciones clave responden en menos de 3 segundos. | Cumple en la capa API: peor promedio 1.7 ms con dobles; falta medir con servicios reales |
| **A06** | Seguridad | Acciones críticas solo para usuarios autorizados. | No evaluable: la API no tiene autenticación (deuda técnica) |

## Criterios de Rechazo

| ID | Criterio | Detalle | ¿Se presenta? |
| --- | --- | --- | --- |
| **R01** | Casos fallidos | Más del 10 % de los casos funcionales fallan. | No (0 %) |
| **R02** | Defectos críticos | Errores que impidan la consulta o la respuesta. | No |
| **R03** | Baja usabilidad | Los usuarios reportan funciones poco intuitivas. | No evaluado |
| **R04** | Inconsistencia de datos | Las fuentes se pierden, corrompen o duplican. | No (CP-API-003) |
| **R05** | Incumplimiento de seguridad | Acceso no autorizado a funciones críticas. | No evaluable: no hay funciones restringidas |

## Guion de Pruebas

`[✓]` indica que la verificación automatizada del paso pasó en la ejecución del 04/12/2026.

### CP-API-001 – Respuesta con fuentes

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | 2 fragmentos | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 200 | [✓] | Aprobado | — |
| 3 | Revisar `answer` | Respuesta JSON | "respuesta simulada" | [✓] | Aprobado | — |
| 4 | Revisar la primera fuente | Respuesta JSON | Título, URL y score correctos | [✓] | Aprobado | — |

### CP-API-002 – Consulta sin resultados

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | Retriever vacío | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 200 | [✓] | Aprobado | — |
| 3 | Revisar el cuerpo | Respuesta JSON | `sources` vacío | [✓] | Aprobado | — |

### CP-API-003 – Propagación de fuentes

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | 5 fragmentos | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 200 | [✓] | Aprobado | — |
| 3 | Comparar fuentes | Respuesta JSON | 5 fuentes en orden | [✓] | Aprobado | — |

### CP-API-004 – Mensaje vacío

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | Dobles que registran llamadas | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje vacío | HTTP 422 | [✓] | Aprobado | — |
| 3 | Revisar llamadas | Dobles | Sin llamadas | [✓] | Aprobado | — |

### CP-API-005 – Mensaje demasiado largo

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | Dobles que registran llamadas | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | 4001 caracteres | HTTP 422 | [✓] | Aprobado | — |
| 3 | Revisar llamadas | Dobles | Sin llamadas | [✓] | Aprobado | — |

### CP-API-006 – Límite de uso del LLM

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | LLM con `LLMRateLimitError` | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 429 | [✓] | Aprobado | — |
| 3 | Revisar el mensaje | Respuesta JSON | Solo el mensaje definido | [✓] | Aprobado | — |

### CP-API-007 – Fallo del proveedor LLM

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | LLM con `LLMProviderError` | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 502 | [✓] | Aprobado | — |
| 3 | Revisar el mensaje | Respuesta JSON | Solo el mensaje definido | [✓] | Aprobado | — |

### CP-API-008 – LLM mal configurado

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | LLM con `LLMConfigurationError` | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 503 | [✓] | Aprobado | — |
| 3 | Revisar el mensaje | Respuesta JSON | Solo el mensaje definido | [✓] | Aprobado | — |

### CP-API-009 – Fallo de recuperación documental

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | Retriever con `RetrievalError` | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 503 | [✓] | Aprobado | — |
| 3 | Revisar el mensaje | Respuesta JSON | Mensaje definido | [✓] | Aprobado | — |
| 4 | Revisar llamadas al LLM | Doble LLM | Sin llamadas | [✓] | Aprobado | — |

### CP-API-010 – Tiempo de espera del LLM

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | LLM con `LLMTimeoutError` | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 504 | [✓] | Aprobado | — |
| 3 | Revisar el mensaje | Respuesta JSON | Solo el mensaje definido | [✓] | Aprobado | — |

### CP-API-011 – Contrato de la respuesta

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | 2 fragmentos | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | Respuesta JSON | [✓] | Aprobado | — |
| 3 | Revisar claves | Respuesta JSON | Solo las definidas | [✓] | Aprobado | — |
| 4 | Revisar tipos | Respuesta JSON | Texto y decimal correctos | [✓] | Aprobado | — |

### CP-API-012 – Servicio no disponible

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Preparar la app de prueba | Sin servicio | Ruta disponible | [✓] | Aprobado | — |
| 2 | Enviar `POST /api/v1/chat` | Mensaje válido | HTTP 503 | [✓] | Aprobado | — |
| 3 | Revisar el mensaje | Respuesta JSON | Servicio no disponible | [✓] | Aprobado | — |

### Rend01 – Tiempo de respuesta

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Levantar el servidor temporal | Dobles | Servidor activo | [✓] | Aprobado | — |
| 2 | Enviar 100 peticiones | Mensaje válido | 100 respuestas 200 | [✓] | Aprobado | — |
| 3 | Calcular tiempos | Mediciones | Promedio < 3 s | [✓] | Aprobado | — |

### Estres01 – Peticiones concurrentes

| Paso | Acción | Entrada | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Levantar el servidor temporal | Dobles | Servidor activo | [✓] | Aprobado | — |
| 2 | Enviar 500 peticiones concurrentes | Mensaje válido | Éxito >= 95 % | [✓] | Aprobado | — |
| 3 | Calcular el promedio | Mediciones | < 4 s | [✓] | Aprobado | — |
| 4 | Enviar una petición posterior | Mensaje válido | HTTP 200 | [✓] | Aprobado | — |

**Herramienta utilizada:** pytest con `httpx.AsyncClient` y uvicorn.

**Escenario simulado:** 500 consultas simultáneas a la API.

### Auto01 – Automatización del flujo de consulta

```python
# Auto01
def test_auto01_flujo_de_consulta(base_url: str) -> None:
    with cliente(base_url) as client:
        response = client.post(URL, json=PREGUNTA)

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "respuesta simulada"
    assert [s["title"] for s in body["sources"]] == [
        "Punteros en C",
        "Memoria dinámica en C",
    ]
```

**Resultado Real:** HTTP 200 con la respuesta y 2 fuentes. Aprobado en las ejecuciones del 04/12/2026.

### Auto02 – Automatización de rechazo y corrección

```python
# Auto02
def test_auto02_rechazo_y_correccion(base_url: str) -> None:
    with cliente(base_url) as client:
        rechazada = client.post(URL, json={"message": "   "})
        corregida = client.post(URL, json=PREGUNTA)

    assert rechazada.status_code == 422
    assert corregida.status_code == 200
```

**Resultado Real:** HTTP 422 y después HTTP 200. Aprobado en las ejecuciones del 04/12/2026.

## Defectos por Tipo de Prueba

Se han registrado 4 defectos o hallazgos.

```mermaid
%%{init: {'themeVariables': {'xyChart': {'plotColorPalette': '#4472C4'}}}}%%
xychart-beta
    title "Defectos por tipo de detección"
    x-axis ["Regresión", "Negativa", "Entorno", "Revisión"]
    y-axis "Cantidad" 0 --> 2
    bar [1, 1, 1, 1]
```

## Registro de Resultados

| ID Caso de Prueba | Descripción | Resultado Esperado | Resultado Real | Estado | Observaciones |
| --- | --- | --- | --- | --- | --- |
| **CP-API-001** | Respuesta con fuentes | HTTP 200; `answer` = "respuesta simulada"; primera fuente "Punteros en C", score 0.91. | Coincide con lo esperado | Aprobado | - |
| **CP-API-002** | Consulta sin resultados | HTTP 200; `sources` es una lista vacía. | Coincide con lo esperado | Aprobado | - |
| **CP-API-003** | Propagación de fuentes | HTTP 200; 5 fuentes iguales a los fragmentos y en orden. | Coincide con lo esperado | Aprobado | - |
| **CP-API-004** | Mensaje vacío | HTTP 422; no se llama al retriever ni al LLM. | Coincide con lo esperado | Aprobado | - |
| **CP-API-005** | Mensaje demasiado largo | HTTP 422; no se llama al retriever ni al LLM. | Coincide con lo esperado | Aprobado | - |
| **CP-API-006** | Límite de uso del LLM | HTTP 429; "El asistente está ocupado. Intenta de nuevo más tarde." | Coincide con lo esperado | Aprobado | - |
| **CP-API-007** | Fallo del proveedor LLM | HTTP 502; "No fue posible obtener una respuesta del asistente." | Coincide con lo esperado | Aprobado | - |
| **CP-API-008** | LLM mal configurado | HTTP 503; "El asistente no está configurado correctamente." | Coincide con lo esperado | Aprobado | - |
| **CP-API-009** | Fallo de recuperación documental | HTTP 503; "No fue posible consultar la documentación. Intenta más tarde."; no se llama al LLM. | Coincide con lo esperado | Aprobado | Ver DEF-F2-002 |
| **CP-API-010** | Tiempo de espera del LLM | HTTP 504; "El modelo tardó demasiado en responder." | Coincide con lo esperado | Aprobado | - |
| **CP-API-011** | Contrato de la respuesta | Solo `answer` (texto) y `sources`; cada fuente solo con `title`, `url` (texto) y `score` (decimal). | Coincide con lo esperado | Aprobado | - |
| **CP-API-012** | Servicio no disponible | HTTP 503; "El servicio de chat no está disponible." | Coincide con lo esperado | Aprobado | - |
| **Rend01** | Tiempo de respuesta | Todas con HTTP 200; promedio < 3 segundos. | 100 de 100 con 200; peor promedio 1.7 ms | Aprobado | Con dobles de prueba |
| **Estres01** | Peticiones concurrentes | Éxito >= 95 %; promedio < 4 segundos; el servidor sigue respondiendo. | 500 de 500; peor promedio 2781.8 ms | Aprobado | Máximo de 5965.2 ms |
| **Auto01** | Automatización del flujo de consulta | HTTP 200 con la respuesta y 2 fuentes. | Coincide con lo esperado | Aprobado | - |
| **Auto02** | Automatización de rechazo y corrección | Primero HTTP 422; después HTTP 200. | Coincide con lo esperado | Aprobado | - |

## Plan de Gestión de Defectos

### Objetivo

Establecer el proceso para gestionar los defectos encontrados en las pruebas del módulo de API de chat, desde la detección hasta el cierre.

### Alcance

- CP-API-001 a CP-API-012 (funcionales, negativas y validación).
- Rend01 y Estres01 (rendimiento y carga).
- Auto01 y Auto02 (automatizadas).
- Regresión de Fases 0 y 1.

### Etapas

| Etapa | Acción |
| --- | --- |
| **1. Detección** | Registrar ID, severidad, prioridad, descripción, pasos y entorno. |
| **2. Clasificación** | Crítico, Alto, Medio o Bajo. |
| **3. Asignación** | Asignar a un integrante del equipo. |
| **4. Corrección** | Aplicar el cambio y registrarlo en Git. |
| **5. Re-prueba** | Ejecutar de nuevo el caso relacionado. |
| **6. Cierre** | Cerrar si pasa; si falla, regresa a corrección. |
| **7. Registro histórico** | Conservar el defecto documentado. |

### Ciclo de Vida del Defecto

| Estado del Defecto | Descripción |
| --- | --- |
| Nuevo | Identificado y reportado. |
| Asignado | Asignado a un desarrollador. |
| En Progreso | En corrección. |
| Resuelto | Corregido, en espera de verificación. |
| Verificado | La corrección fue validada. |
| Reabierto | Persiste después de la corrección. |
| Cerrado | Solucionado y cerrado. |
| Rechazado | No es válido o no se solucionará. |

### Clasificación de Severidad y Prioridad

| Severidad | Descripción |
| --- | --- |
| **Crítica** | Afecta el funcionamiento principal. |
| **Alta** | Afecta una funcionalidad importante. |
| **Media** | Afecta parcialmente, con solución alterna. |
| **Baja** | Defecto menor o estético. |

### Herramienta para la Gestión

Se propone GitHub Issues para documentar, asignar, dar seguimiento y generar reportes.

### Plantilla de Registro de Defecto

| Campo | Descripción |
| --- | --- |
| **ID del Defecto** | Código único (DEF-F2-NNN) |
| **Caso de Prueba Relacionado** | CP-API-001, etc. |
| **Descripción** | Comportamiento erróneo |
| **Severidad** | Crítica, Alta, Media, Baja |
| **Prioridad** | Alta, Media, Baja |
| **Estado** | Según el ciclo de vida |
| **Responsable** | Persona asignada |
| **Fecha de Detección** | Fecha del hallazgo |
| **Fecha de Resolución** | Fecha de cierre |
| **Observaciones** | Comentarios |

### Ejemplo

| Campo | Descripción |
| --- | --- |
| ID del Defecto | DEF-F2-001 |
| Caso de Prueba Relacionado | Regresión: `test_chat_service.py` y `test_smoke.py` |
| Fecha de Detección | 2026-12-04 |
| Detectado por | Ejecución de pytest |
| Resumen del Defecto | Dos pruebas anteriores fallan tras el cambio de `ask()` |
| Descripción Detallada | `ask()` devuelve `AskResult`, pero la copia local de las pruebas lo comparaba con un texto. |
| Pasos para Reproducir | 1. Aplicar el cambio de `ask()` sin ajustar las pruebas. 2. Ejecutar `python -m pytest -v`. |
| Resultado Esperado | 23 pruebas aprobadas |
| Resultado Real | 21 aprobadas y 2 fallidas |
| Severidad | Media |
| Prioridad | Alta |
| Estado del Defecto | Verificado |
| Responsable Asignado | Por completar |
| Fecha de Asignación | 2026-12-04 |
| Fecha de Resolución | 2026-12-04 |
| Adjuntos | Salida de consola (Anexos) |
| Observaciones | Se corrigió leyendo `answer.answer`. |

### Registro de Defectos

| ID | Relacionado | Descripción | Severidad | Prioridad | Estado |
| --- | --- | --- | --- | --- | --- |
| DEF-F2-001 | Regresión | Pruebas anteriores incompatibles con `AskResult`. | Media | Alta | Verificado |
| DEF-F2-002 | CP-API-009 | `PostgresRetriever` devuelve `[]` al fallar; el 503 no ocurre con el sistema real. | Alta | Alta | Nuevo (Fase 4) |


### Gestión por Casos de Prueba

| Caso | Posible Defecto Detectado | Acción de Gestión |
| --- | --- | --- |
| **CP-API-001** | Respuesta sin fuentes | Severidad Alta |
| **CP-API-002** | Error cuando no hay resultados | Severidad Media |
| **CP-API-003** | Fuentes perdidas o desordenadas | Severidad Alta |
| **CP-API-004** | Acepta mensajes vacíos | Severidad Media, prioridad Alta |
| **CP-API-005** | Acepta mensajes sin límite | Severidad Media |
| **CP-API-006** | Límite de uso informado como error interno | Severidad Media |
| **CP-API-007** | Fallo del proveedor sin control | Severidad Alta |
| **CP-API-008** | Exposición de datos de configuración | Severidad Crítica |
| **CP-API-009** | Respuesta generada sin contexto | Severidad Alta |
| **CP-API-010** | Espera sin respuesta clara | Severidad Media |
| **CP-API-011** | Cambio de contrato que rompe el cliente | Severidad Alta |
| **CP-API-012** | Error 500 sin servicio | Severidad Alta |
| **Rend01** | Respuestas lentas | Análisis de rendimiento |
| **Estres01** | Fallos con 500 peticiones | Análisis de capacidad |
| **Auto01** | Script no detecta una respuesta incorrecta | Revisar cobertura |
| **Auto02** | No permite corregir tras un rechazo | Prioridad Alta |

### Procedimiento de Seguimiento

- Revisión de defectos antes de cada Pull Request.
- Indicadores: defectos abiertos contra cerrados y tiempo de resolución.
- Clasificación por módulo y severidad.
- Retroalimentación para desarrollo y pruebas.

### Plan de Mitigación y Resolución

- Priorizar defectos críticos y altos antes de integrar a `main`.
- Si un defecto bloquea una funcionalidad clave, se detiene la entrega.
- Ejecutar la regresión automatizada en cada cambio.

### Criterio de Cierre de Defectos

Un defecto se considera cerrado cuando:

- Ha sido corregido.
- Ha sido verificado y aprobado en pruebas.
- Ha sido documentado en el historial de versiones.

## Resultados Finales

Los 16 casos del plan pasaron el 04/12/2026, y la suite completa del backend dio 27 de 27. Las pruebas usan dobles: no miden Groq, PostgreSQL ni Ollama.

### Resultados Generales de la Ejecución

| Tipo | Planificadas | Ejecutadas | Aprobadas | Fallidas |
| --- | --- | --- | --- | --- |
| Funcionales | 4 | 4 | 4 | 0 |
| Negativas y validación | 8 | 8 | 8 | 0 |
| Rendimiento | 1 | 1 | 1 | 0 |
| Carga/Estrés | 1 | 1 | 1 | 0 |
| Automatizadas por HTTP | 2 | 2 | 2 | 0 |
| **Total** | **16** | **16** | **16** | **0** |

La regresión añade 11 pruebas de Fases 0 y 1: en la primera corrida fallaron 2 y tras la corrección pasaron las 11.

```mermaid
%%{init: {'themeVariables': {'xyChart': {'plotColorPalette': '#4472C4'}}}}%%
xychart-beta
    title "Casos aprobados por tipo"
    x-axis ["Funcionales", "Negativas y validacion", "Rendimiento", "Estres", "Automatizadas"]
    y-axis "Casos" 0 --> 8
    bar [4, 8, 1, 1, 2]
```

### Dashboard de Defectos

```mermaid
%%{init: {'themeVariables': {'xyChart': {'plotColorPalette': '#4472C4'}}}}%%
xychart-beta
    title "Defectos por severidad"
    x-axis ["Critica", "Alta", "Media", "Baja"]
    y-axis "Cantidad" 0 --> 3
    bar [0, 1, 1, 2]
```

```mermaid
pie showData
    title Defectos por estado
    "Nuevo" : 2
    "Resuelto" : 1
    "Verificado" : 1
```

### Cobertura de Requisitos

REQ001 a REQ004 y REQ006 a REQ008 están cubiertos en la capa API. REQ005 está cubierto parcialmente por DEF-F2-002.

```mermaid
pie showData
    title Cobertura de requisitos
    "Cubiertos" : 7
    "Parciales" : 1
```

### Tiempos de Respuesta

| Prueba | Ejecución | Éxito | Promedio | p95 | Máximo |
| --- | --- | --- | --- | --- | --- |
| Rend01 (100 consecutivas) | 1 | 100/100 | 1.7 ms | 2.7 ms | 5.9 ms |
| Rend01 (100 consecutivas) | 2 | 100/100 | 1.0 ms | 1.2 ms | 4.9 ms |
| Estres01 (500 concurrentes) | 1 | 500/500 | 2781.8 ms | No se mide | 5965.2 ms |
| Estres01 (500 concurrentes) | 2 | 500/500 | 2379.0 ms | No se mide | 5568.5 ms |

```mermaid
%%{init: {'themeVariables': {'xyChart': {'plotColorPalette': '#4472C4'}}}}%%
xychart-beta
    title "Estres01: tiempos en milisegundos"
    x-axis ["Promedio 1", "Promedio 2", "Maximo 1", "Maximo 2"]
    y-axis "ms" 0 --> 7000
    bar [2781.8, 2379.0, 5965.2, 5568.5]
```

El promedio cumple el límite de 4 segundos. Algunas peticiones individuales tardaron casi 6 segundos.

### Fallos por Funcionalidad

| Funcionalidad | Fallos en la primera corrida | Fallos abiertos en pruebas |
| --- | --- | --- |
| API de chat (CP-API) | 0 | 0 |
| ChatService (regresión) | 2 | 0 |

## Anexos

- **Documento de Requerimientos:** `docs/project/03_system_requirements.md`.
- **Manual de Usuario:** `backend/README.md` y `frontend/README.md`.
- **Configuración del entorno de pruebas:** `pytest.ini`, `requirements.txt` y `backend/tests/conftest.py`.
- **Evidencia de ejecución (extracto de consola, 04/12/2026):**

```text
platform win32 -- Python 3.14.0, pytest-9.2.0, pluggy-1.7.0
collected 4 items
Rend01 promedio=1.7 ms p95=2.7 ms max=5.9 ms
Estres01 exito=500/500 (100.0%) promedio=2781.8 ms max=5965.2 ms
============ 4 passed, 13 warnings in 9.45s ============
collected 27 items
============ 27 passed, 13 warnings in 7.98s ============
```