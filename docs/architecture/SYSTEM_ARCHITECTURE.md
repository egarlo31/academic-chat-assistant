# Arquitectura del sistema (estado actual)

## Componentes

```mermaid
flowchart TB
    U["Estudiante"] --> FE["Frontend React (Nginx :8080)"]
    FE -->|"POST /api/v1/chat"| BE["Backend FastAPI"]
    BE --> CS["ChatService"]
    CS --> HR["HybridRetriever<br/>dense + BM25, RRF(10) congelado"]
    HR --> PG[("PostgreSQL + pgvector<br/>tutor_c_hf_v15")]
    HR --> EMB["EmbeddingProvider<br/>HF ONNX (defecto) | Ollama (opcional)"]
    CS --> DIAG["Diagnóstico C opcional<br/>servicio diagnostics (gcc)"]
    CS --> GEN["LLMProvider<br/>groq | local | fake"]
    GEN --> VAL["Validador de citas<br/>(preserva código C)"]
    VAL --> BE
    ING["Servicio ingest (one-shot)"] --> PG
    ING --> EMB
```

## Flujo de una solicitud

```mermaid
sequenceDiagram
    participant U as Usuario
    participant F as Frontend
    participant B as Backend
    participant R as HybridRetriever
    participant L as LLMProvider
    U->>F: pregunta (+ código C opcional)
    F->>B: POST /api/v1/chat
    B->>R: retrieve (dense pool 50 + BM25 pool 50)
    R-->>B: top-k 3 (RRF k=10) o vacío
    alt sin evidencia
        B-->>F: abstención (sin llamar al LLM)
    else con evidencia
        opt diagnóstico configurado y hay bloque ```c
            B->>B: diagnóstico verificado etiquetado
        end
        B->>L: generate (contexto numerado)
        L-->>B: respuesta cruda
        B->>B: validate_citations (no toca código)
        B-->>F: respuesta + fuentes + citas
    end
```

## Proveedores LLM

```mermaid
flowchart LR
    CFG["LLM_PROVIDER"] --> F["build_llm_provider"]
    F --> G["GroqProvider<br/>(externo, exige clave)"]
    F --> LO["LocalLLMProvider<br/>llama.cpp GGUF en Docker"]
    F --> FA["FakeLLMProvider<br/>(tests/E2E, determinista)"]
    G --> CS["ChatService (sin cambios)"]
    LO --> CS
    FA --> CS
    F -.->|"sin fallback automático"| X["error tipado / degradado"]
```

Interfaz común `LLMProvider.generate/health/close` (`backend/app/llm/base.py`).
La selección es explícita por `LLM_PROVIDER`; un error de configuración
deja el chat en degradado (503) sin caer a otro proveedor.

## Diagnóstico de código C

```mermaid
flowchart LR
    MSG["Mensaje con bloque ```c"] --> SVC{"¿C_DIAGNOSTICS_URL?"}
    SVC -->|no| CHAT["Generación normal"]
    SVC -->|sí| DIAG["Servicio diagnostics<br/>gcc -fsyntax-only aislado"]
    DIAG -->|"ok / errores del compilador"| NOTE["Nota DIAGNÓSTICO VERIFICADO en el prompt"]
    DIAG -->|"caído/timeout"| CHAT
    NOTE --> CHAT
```

El servicio no ejecuta código del usuario, no tiene secretos ni acceso a
la BD, corre con FS de solo lectura y límites de CPU/memoria/tiempo/tamaño.
Sus diagnósticos se etiquetan como verificados; el resto de conclusiones
del modelo son inferidas (así se indica en el prompt).

## Health, readiness y estados de degradación

| Endpoint | Significado |
|---|---|
| `GET /health` | Liveness: el proceso responde. |
| `GET /ready` | Readiness: retriever responde **y** `LLMProvider.health()` es verdadero (sin llamadas facturables: clave presente en Groq, `health` HTTP local, siempre en fake). |
| Sin proveedor configurado | Proceso vivo en degradado: `/health` 200, `/ready` y chat 503 con mensaje comprensible en el frontend. |

## Despliegue

Ver `DEPLOYMENT_DOCKER.md` (contenedores, secuencia de arranque, volúmenes,
`ingest` bloqueante). Esta arquitectura lógica no cambia: los contenedores
son la forma de despliegue de los mismos componentes.
