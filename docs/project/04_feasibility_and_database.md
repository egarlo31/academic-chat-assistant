# System Context, Feasibility Study, and Vector Database Design

## 1. System Context and Actors

### 1.1 Human Actors

- **Student (End User):** C programming student seeking conceptual explanations, debugging guidance, and standard-grounded answers based strictly on the indexed C technical corpus. Interacts via the web interface or HTTP client (`POST /api/v1/chat`).
- **Developer / Operator:** Technical team member responsible for configuring `.env` parameters, running document ingestion (`backend/scripts/ingesta.py`), monitoring health (`GET /health`), and inspecting redacted runtime logs.

### 1.2 External and Support Systems

| System | Role | Communication Interface |
| :--- | :--- | :--- |
| **FastAPI Backend (`academic-chat-assistant`)** | Core API & RAG Orchestrator | REST/JSON over HTTP (`POST /api/v1/chat`, `GET /health`), Pydantic v2 validation, `lifespan` lifecycle management. |
| **PostgreSQL 18 + `pgvector`** | Vector & Metadata Persistence | Async (`postgresql+psycopg_async`) and sync (`postgresql+psycopg`) SQLAlchemy engines with `connect_timeout=5`. |
| **Ollama (`nomic-embed-text`)** | Local Embedding Service | Local HTTP API (`http://127.0.0.1:11434`) generating 768-dimensional dense vectors for chunks and queries. |
| **Groq Cloud API (`openai/gpt-oss-120b`)** | External LLM Inference | Async SDK (`AsyncGroq`) behind `LLMProvider` abstraction with exponential backoff retries. |

### 1.3 Context Diagram

```mermaid
flowchart LR
    S["Student"] -->|uses| FE["Web Frontend / HTTP Client"]
    OP["Operator"] -->|GET /health| API
    FE -->|POST /api/v1/chat| API["FastAPI Backend"]
    API -->|answer + sources or HTTP error| FE
    API -->|query text| OL["Ollama: nomic-embed-text"]
    OL -->|768d vector| API
    API -->|cosine similarity search| DB[("PostgreSQL 18 + pgvector: tutor_c")]
    DB -->|validated chunks| API
    API -->|system + user prompt| GQ["Groq API"]
    GQ -->|generated response| API
    OP -->|runs| ING["Script: backend/scripts/ingesta.py"]
    DOCS["PDF & HTML in data/"] --> ING
    ING -->|batch embeddings| OL
    ING -->|persists chunks & vectors| DB
```

---

## 2. Technical and Economic Feasibility Study

### 2.1 Technical Feasibility

1. **Compute Resource Optimization:** Delegating LLM inference (`openai/gpt-oss-120b`) to Groq Cloud while running only the lightweight `nomic-embed-text` model (~274 MB) locally on Ollama eliminates the need for dedicated high-VRAM GPUs, enabling full execution on standard student workstations (multi-core CPU, 8–16 GB RAM).
2. **Production-Proven Stack:** FastAPI, PostgreSQL 18 with `pgvector`, SQLAlchemy 2.x, and Pydantic v2 provide native async I/O, strict schema enforcement, and unified relational + vector storage.
3. **Validated Risk Mitigations:**
   - *Windows `asyncio` compatibility:* Explicit `SelectorEventLoop` configuration in scripts and test runners ensures full compatibility with `psycopg_async`.
   - *Dependency fault tolerance:* `connect_timeout=5` and unified `RetrievalError` handling guarantee deterministic HTTP `503 Service Unavailable` responses when PostgreSQL or Ollama is unreachable.
   - *Credential protection:* `SecretStr` and `RedactingFormatter` prevent secret exposure in `repr()`, exception arguments, and stack traces.

**Technical Verdict:** **Feasible.** Verified with >9,000 indexed C documentation chunks and sub-300 ms local vector retrieval latency.

### 2.2 Economic Feasibility

| Resource / Component | Provider / Technology | MVP Development Cost | Pilot Monthly Cost | Financial Justification |
| :--- | :--- | :--- | :--- | :--- |
| **Backend & Vector DB Software** | Python 3.13, FastAPI, PostgreSQL 18, `pgvector`, LangChain | \$0.00 MXN | \$0.00 MXN | Open-source licenses (MIT / PostgreSQL License). |
| **Embedding Generation** | Local Ollama (`nomic-embed-text`) | \$0.00 MXN | \$0.00 MXN | 100% local execution; zero per-token indexing cost. |
| **LLM Inference** | Groq Cloud API (`openai/gpt-oss-120b`) | \$0.00 MXN *(Free Tier)* | ~\$40.00 – \$120.00 MXN *(~\$2–\$6 USD)* | Covered by free tier during development; minimal usage cost for ~5,000 pilot queries/month. |
| **Compute Infrastructure** | Developer workstations | \$0.00 MXN | \$0.00 MXN *(local)* / ~\$180.00 MXN *(optional VPS)* | No dedicated server hardware procurement required. |
| **Version Control & QA** | GitHub + `pytest` + `vitest` | \$0.00 MXN | \$0.00 MXN | Zero-cost automated CI/testing tooling. |
| **Estimated Total** | | **\$0.00 MXN** | **\$0.00 – \$300.00 MXN / month** | High economic viability for an academic MVP. |

**Economic Verdict:** **Highly feasible** (\$0.00 MXN initial CAPEX).

---

## 3. Vector Database Architecture (`PostgreSQL 18 + pgvector`)

### 3.1 Entity-Relationship Diagram

Vector persistence managed via `langchain-postgres` (`PGVector` with `use_jsonb=True`) is organized into two relational tables inside `rag_db`:

```mermaid
erDiagram
    LANGCHAIN_PG_COLLECTION ||--o{ LANGCHAIN_PG_EMBEDDING : "groups (collection_id)"

    LANGCHAIN_PG_COLLECTION {
        uuid uuid PK "Unique collection identifier"
        varchar name UK "Logical collection name (default: tutor_c)"
        jsonb cmetadata "Collection-level metadata"
    }

    LANGCHAIN_PG_EMBEDDING {
        varchar id PK "Unique chunk identifier"
        uuid collection_id FK "Foreign key referencing langchain_pg_collection.uuid"
        vector embedding "768-dimensional dense vector (nomic-embed-text)"
        text document "Chunk text content (chunk_size=1000, overlap=200)"
        jsonb cmetadata "Chunk metadata stored as JSONB"
    }
```

### 3.2 Table and JSONB Metadata Dictionary

1. **`langchain_pg_collection`**
   - `uuid` (`UUID`, `PRIMARY KEY`): Internal unique identifier for the collection.
   - `name` (`VARCHAR`, `UNIQUE`, `NOT NULL`): Collection name configured via `PG_VECTOR_COLLECTION` (default `tutor_c`).
   - `cmetadata` (`JSONB`, `NULLABLE`): Optional descriptive metadata for the collection.

2. **`langchain_pg_embedding`**
   - `id` (`VARCHAR`, `PRIMARY KEY`): Unique record identifier.
   - `collection_id` (`UUID`, `FOREIGN KEY` $\rightarrow$ `langchain_pg_collection.uuid`, `ON DELETE CASCADE`): Links each embedding to its parent collection.
   - `embedding` (`VECTOR(768)`, `NOT NULL`): Vector produced by `nomic-embed-text`. Queries use cosine distance (`<=>`), converted by `PostgresRetriever` to similarity $\text{score} = \text{round}(1.0 - \text{distance}, 4)$.
   - `document` (`TEXT`, `NOT NULL`): Extracted text chunk from curated `.pdf` and `.html` files in `data/`.
   - `cmetadata` (`JSONB`, `NOT NULL`): Enforced schema validated on retrieval by `RetrievedChunk`:
     - `source` (`string`, **required**): Relative path from `data/` in POSIX format (e.g., `ApunteDeCatedraInformatica2.pdf`).
     - `title` (`string`, **required**): Document title or filename stem.
     - `page` (`integer`, optional): Source page number for PDF documents.
     - `chunk_id` (`string`, optional): Deterministic per-page chunk identifier (`<source>:p<page>:c<index>`).