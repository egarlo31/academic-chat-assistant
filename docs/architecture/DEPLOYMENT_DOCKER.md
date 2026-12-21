# Despliegue Docker-only

La aplicación se despliega **solo con Docker**: el host únicamente necesita
Docker Engine + Compose v2. No hacen falta Python, Node.js, uv, Ollama ni
PostgreSQL en el host, y el modelo de embeddings se descarga dentro del
volumen de caché en el primer arranque.

```bash
cp .env.example .env   # opcional: GROQ_API_KEY para generación real
docker compose up -d --build
# Aplicación: http://127.0.0.1:8080
```

## 1. Arquitectura de contenedores

```mermaid
flowchart TB
    U["Usuario (navegador)"] -->|"127.0.0.1:8080"| FE["frontend<br/>Nginx + React (build)"]
    FE -->|"POST /api/v1/chat (proxy)"| BE["backend<br/>FastAPI / uvicorn :8000"]
    BE -->|"host=db:5432 (red interna, puerto solo loopback)"| DB[("db<br/>PostgreSQL 17 + pgvector")]
    BE -->|"embeddings"| HF["Volumen hf-cache<br/>nomic-embed-text-v1.5 ONNX"]
    BE -->|"HTTPS"| GROQ["Groq API (LLM)"]
    ING["ingest (one-shot)"] -->|"espera healthy"| DB
    ING -->|"corpus verificado SHA-256"| DATA[("Volumen app-data<br/>/app/data")]
    ING -->|"embeddings"| HF
    ING -.->|"service_completed_successfully"| BE
```

## 2. Secuencia de arranque (Compose)

```mermaid
sequenceDiagram
    participant C as docker compose
    participant DB as db
    participant I as ingest
    participant B as backend
    participant F as frontend
    C->>DB: up (healthcheck pg_isready)
    DB-->>C: healthy
    C->>I: start (depends_on db healthy)
    I->>I: fetch corpus (SHA-256) + embeddings HF + ingesta idempotente
    I-->>C: exit 0
    C->>B: start (depends_on ingest completed_successfully)
    B-->>C: healthy (/health)
    C->>F: start (depends_on backend healthy)
    F-->>C: healthy
    Note over B: sin GROQ_API_KEY arranca degradado (/ready 503)
```

El backend **no se inicia** hasta que `ingest` termina con éxito: el índice
requerido está siempre preparado antes de servir. Si la ingesta falla
(red, descarga), Compose detiene la cadena y el error queda en
`docker compose logs ingest`; reejecutar `docker compose up -d --build`
reanuda de forma idempotente.

## 3. Servicios y volúmenes

| Servicio | Imagen/build | Puertos | Depende de | Recursos (límite) |
|---|---|---|---|---|
| `db` | `pgvector/pgvector:pg17` | `127.0.0.1:5432` (solo loopback) | — | 1 CPU / 1 GiB |
| `ingest` | `backend/Dockerfile` | — (one-shot) | `db` healthy | 2 CPU / 2 GiB |
| `backend` | `backend/Dockerfile` | `127.0.0.1:8000` | `db` healthy, `ingest` completed | 2 CPU / 2 GiB |
| `frontend` | `frontend/Dockerfile` (Nginx) | `127.0.0.1:8080` | `backend` healthy | 0.5 CPU / 256 MiB |

| Volumen | Contenido | Persiste |
|---|---|---|
| `pgdata` | Datos PostgreSQL (colecciones `tutor_c` histórica y `tutor_c_hf_v15`) | Sí |
| `app-data` | Corpus verificado + manifiestos e índices en `/app/data` | Sí |
| `hf-cache` | Caché Hugging Face (`HF_HOME=/cache/huggingface`), modelo fijado por revisión | Sí |

Ningún puerto de `db` se publica fuera de loopback. `docker compose down`
conserva los volúmenes; `docker compose down -v` los borra (solo a propósito).

## 4. Embeddings: proveedor, modelo y compatibilidad

- Proveedor por defecto: **Hugging Face ONNX** (`app/rag/embeddings.py`).
  Modelo `nomic-ai/nomic-embed-text-v1.5`, revisión fijada
  `e9b6763023c676ca8431644204f50c2b100d9aab` (`HF_EMBEDDING_REVISION`),
  768 dimensiones, pooling medio, normalización L2 y prefijos de tarea
  `search_query:` / `search_document:` obligatorios en este modelo.
- Los pesos (`onnx/model.onnx`, ~550 MB) se descargan una sola vez a
  `hf-cache` vía `huggingface_hub`; ejecuciones posteriores los reutilizan.
- La abstracción `EmbeddingProvider` cumple la interfaz LangChain
  `Embeddings`; el proveedor histórico **Ollama** sigue disponible con
  `EMBEDDING_PROVIDER=ollama` (solo para desarrollo/reproducir experimentos;
  no es necesario para desplegar).
- **Compatibilidad de índice:** la ingesta valida dimensión contra la
  configuración y registra `embedding_model` (con revisión) en los
  metadatos de la colección. Cambiar el modelo/espacio vectorial cambia la
  `index_version`, y la colección activa por defecto pasa a una nueva
  (`tutor_c_hf_v15`); la histórica `tutor_c` (Ollama) no se sobrescribe
  (los IDs físicos llevan la versión de índice como prefijo).
- Requisitos de ejecución: CPU (sin GPU), ~550 MB de caché de modelo,
  inferencia ONNX por lotes de 32; red solo en la primera descarga.

## 5. Pipeline de ingesta (servicio `ingest`)

```mermaid
flowchart LR
    M["Manifiesto<br/>corpus.demo.json"] --> F["fetch_demo_corpus<br/>SHA-256 por documento"]
    F --> C["Corpus en app-data<br/>(omite si hash coincide)"]
    C --> CH["Chunking 1000/200"]
    CH --> E["Embeddings HF<br/>search_document:"]
    E --> IDX[("pgvector<br/>tutor_c_hf_v15")]
    IDX --> V["Validación colección<br/>metadatos + nº chunks"]
```

Idempotente: mismos IDs deterministas, upserts; repetir el arranque no
duplica documentos ni borra datos. El backend queda bloqueado hasta que
este pipeline termina con éxito.

## 6. Pipeline RAG en ejecución

```mermaid
flowchart LR
    Q["Consulta"] --> EQ["search_query: + embedding HF"]
    EQ --> D["Dense pgvector (pool 50)"]
    Q --> BM["BM25 en memoria (pool 50)"]
    D --> RRF["RRF k=10"]
    BM --> RRF
    RRF --> TOP["Top-k 3 con citas [1..n]"]
    TOP --> G["Groq (si hay clave)"]
    G --> VAL["Validador de citas"]
    VAL --> A["Respuesta + fuentes"]
```

Configuración RRF(10) congelada e intacta. Sin evidencia se abstiene sin
llamar al LLM; sin `GROQ_API_KEY` el chat responde 503 (modo degradado).

## 7. Variables de entorno

Ver `.env.example`. Resumen: `GROQ_API_KEY` (vacía = degradado,
infraestructura operativa), `POSTGRES_*`, `EMBEDDING_PROVIDER`,
`HF_EMBEDDING_MODEL`/`HF_EMBEDDING_REVISION`/`HF_EMBEDDING_DIMENSION`/
`HF_CACHE_DIR`, `PG_VECTOR_COLLECTION` (por defecto `tutor_c_hf_v15`),
`OLLAMA_*` (solo proveedor opcional). Compose usa `env_file` opcional:
sin `.env` el despliegue funciona con los valores por defecto de desarrollo
documentados; `docker compose up` nunca pide credenciales interactivamente
ni imprime secretos.

## 8. Desarrollo local vs. despliegue

| | Despliegue (recomendado) | Desarrollo en host (opcional) |
|---|---|---|
| Comando | `docker compose up -d --build` | `make run` (Docker debajo) o uvicorn/vite en caliente |
| Dependencias host | Solo Docker | Python 3.12 + uv, Node 22 |
| Embeddings | HF ONNX en contenedor (`hf-cache`) | HF con `HF_HOME=$HOME/.cache/huggingface`, u Ollama opcional |
| Datos | Volúmenes `pgdata`, `app-data`, `hf-cache` | Mismos servicios Docker o PG local |

## 9. Problemas frecuentes

- **`ingest` no termina:** primera descarga (corpus + modelo) o inferencia
  CPU en curso; sigue `docker compose logs -f ingest`.
- **Backend no arranca:** depende de que `ingest` acabe con éxito; revisa sus logs.
- **`/ready` en 503 con la app arriba:** falta `GROQ_API_KEY` (degradado).
- **Puertos ocupados (5432/8000/8080):** libera el puerto o haz `make stop` antes.
- **Error de autenticación PG tras editar `.env`:** la contraseña debe
  coincidir con la del volumen `pgdata` ya creado.
