# Corpus Coverage

- **Corpus:** `demo-2026-12-20.3` (10 documentos activos + 1 referencia restringida)
- **Chunks baseline (1000/200):** 360
- **Fecha:** 2026-12-21
- **Fuentes y licencias:** `docs/evaluation/CORPUS_SPECIFICATION.md`

---

## 1. Documentos activos

| document_id | Tema principal | Licencia |
|---|---|---|
| `gnu-c-reference-manual` | Lenguaje C: sintaxis, tipos, operadores, control, funciones, punteros, arrays, structs, unions, preprocesador | GFDL-1.3+ |
| `clang-ubsan` | Comportamiento indefinido y sanitizers | Apache-2.0 WITH LLVM-exception |
| `gcc-standards` | Estándares soportados por GCC y desviaciones | GFDL-1.3+ |
| `gcc-c-dialect-options` | `-std=`, dialectos GNU, extensiones | GFDL-1.3+ |
| `gcc-link-options` | Enlazado, bibliotecas, directorios | GFDL-1.3+ |
| `glibc-basic-allocation` | `malloc`, terminador de cadenas | GFDL-1.3+ |
| `glibc-malloc-examples` | Uso y errores de `malloc` | GFDL-1.3+ |
| `glibc-freeing-after-malloc` | `free`, `free_sized`, `errno` | GFDL-1.3+ |
| `glibc-string-length` | `strlen`, `sizeof` vs longitud | GFDL-1.3+ |
| `glibc-formatted-output-basics` | `printf` y conversiones | GFDL-1.3+ |

## 2. Matriz de cobertura

Leyenda: **●** cubierto con contenido sustantivo · **◐** parcial/mencionado · **○** no cubierto.

| Dominio | GNU C | GCC | Clang | glibc | Cobertura | Observación |
|---|:---:|:---:|:---:|:---:|---|---|
| Sintaxis | ● | ○ | ○ | ○ | Buena | Manual de referencia del lenguaje |
| Tipos de datos | ● | ◐ | ○ | ◐ | Buena | Falta `stdint.h`/límites |
| Operadores | ● | ○ | ○ | ○ | Buena | — |
| Estructuras de control | ● | ○ | ○ | ○ | Buena | — |
| Funciones | ● | ○ | ○ | ○ | Buena | — |
| Punteros | ● | ○ | ○ | ◐ | Buena | — |
| Arreglos | ● | ○ | ◐ | ◐ | Buena | glibc cubre utilidades de strings |
| Memoria dinámica | ◐ | ○ | ○ | ● | Buena | glibc: 3 páginas específicas |
| Biblioteca estándar | ◐ | ○ | ○ | ◐ | **Insuficiente** | Solo memoria, string length y printf |
| Estructuras | ● | ◐ | ○ | ○ | Buena | GCC menciona structs en opciones |
| Uniones | ● | ◐ | ○ | ○ | Buena | — |
| Preprocesador | ● | ◐ | ○ | ○ | Buena | GCC menciona macros de dialecto |
| Compilación | ◐ | ● | ○ | ○ | Aceptable | `-std`, estándares y dialectos |
| Linking | ○ | ● | ○ | ○ | Aceptable | Opciones de enlace de GCC |
| Comportamiento indefinido | ◐ | ● | ◐ | ○ | Aceptable | UBSan + desviación de `memcpy` |
| Estándares del lenguaje | ◐ | ◐ | ○ | ○ | **Parcial** | No hay texto normativo ISO; solo referencias |
| Extensiones de compilador | ○ | ● | ◐ | ○ | Aceptable | Dialectos GNU |

## 3. Huecos identificados

| Hueco | Impacto | Propuesta |
|---|---|---|
| Biblioteca estándar incompleta (`stdio`, `stdlib`, `string`, `math`, `time`, `limits`, `stdint`) | Alto: muchas preguntas académicas quedan sin evidencia | Añadir páginas oficiales de glibc por sección en una fase posterior |
| Sin texto normativo ISO C | Alto: imposibilita resolver detalles exactos del estándar | Referencia bibliográfica; no redistribuible. Aceptar limitación |
| Sin referencia de diagnósticos de compilador | Medio: errores de compilación no tienen evidencia directa | Añadir `DiagnosticsReference` de Clang o equivalentes |
| C23 apenas cubierto | Medio: el corpus menciona C2Y/C23 de pasada | Añadir documentación específica si se aprueba |
| Comportamiento definido por implementación | Medio | Documentar por separado del UB |
| POSIX solo como referencia | Bajo | Consulta en línea, no indexado |
| Sin documentos sobre `make`/enlazado práctico | Bajo | GCC link options cubre lo esencial |
| Corpus en inglés | Bajo | Las preguntas son en español; el modelo es multilingüe |

## 4. Evaluación

El corpus es suficiente para verificar la infraestructura y para una evaluación inicial de C en los temas centrales del lenguaje y memoria. **No** es suficiente para afirmar cobertura completa de la biblioteca estándar ni del estándar ISO. Las conclusiones de la evaluación se limitan a los dominios cubiertos.

## 5. Congelación

El corpus usado por los experimentos es `demo-2026-12-20.3`, verificado por hash en `data/manifests/corpus.demo.json`. Cualquier ampliación crea una nueva `corpus_version` y exige reconstruir el índice antes de comparar.
