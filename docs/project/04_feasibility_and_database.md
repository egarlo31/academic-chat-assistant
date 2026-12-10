# System Context, Feasibility Study, and Vector Database Design

## 1. System Context, Actors, and Ingestion Workflow

### 1.1 Human Actors

- **Student (End User):** C programming student seeking conceptual explanations, compiler/runtime debugging guidance, and standard-grounded answers based on the curated C documentation corpus. Interacts via the React web frontend or REST client (`POST /api/v1/chat`).
- **Developer / Operator:** Technical team member responsible for maintaining `.env` parameters, executing offline document ingestion (`backend/scripts/ingesta.py`), verifying service liveness (`GET /health`), and auditing redacted runtime logs on Windows/Linux hosts.

### 1.2 External and Support Systems

| System | Role | Communication Interface & Runtime Location |
| :--- | :--- | :--- |
| **React + Vite Frontend (`academic-chat-assistant-frontend`)** | Interactive Chat UI | Browser client communicating via JSON/HTTP (`axios`) with backend `/api/v1/chat`. |
| **FastAPI Backend (`academic-chat-assistant`)** | Core API & RAG Orchestrator | Local Uvicorn ASGI server (`Python 3.13.15` on Windows 11 x64), Pydantic v2 validation, `lifespan` lifecycle management. |
| **PostgreSQL 18 + `pgvector`** | Vector & Metadata Persistence | Local TCP (`127.0.0.1:5432`, `rag_db`), async (`psycopg_async` with `SelectorEventLoop` on `win32`) and sync (`psycopg`) engines (`connect_timeout=5`). |
| **Ollama (`nomic-embed-text`)** | Local Embedding Engine | Local HTTP API (`127.0.0.1:11434`) generating 768-dimensional dense embeddings on CPU/GPU. |
| **Groq Cloud API (`openai/gpt-oss-120b`)** | External LLM Inference | HTTPS REST API via `AsyncGroq` behind `LLMProvider` abstraction (`timeout=30.0s`, `max_retries=3`). |

### 1.3 End-to-End Context and Data Flow Diagram

```mermaid
flowchart LR
    subgraph Online["Online Query Flow (Windows 11 x64 Host)"]
        S["Student"] -->|"Submits C question / code"| FE["React + Vite Frontend"]
        OP["Operator"] -->|"GET /health"| API["FastAPI Backend"]
        FE -->|"POST /api/v1/chat"| API
        API -->|"answer + sources (200) or 503"| FE
        API -->|"1. Embed query"| OL["Ollama: nomic-embed-text (127.0.0.1:11434)"]
        OL -->|"768d vector"| API
        API -->|"2. Cosine search (<=>)"| DB[("PostgreSQL 18 + pgvector: tutor_c")]
        DB -->|"Top-k validated chunks"| API
        API -->|"3. Prompt + grounded context"| GQ["Groq Cloud API (GPT-OSS-120B)"]
        GQ -->|"Generated explanation"| API
    end

    subgraph Offline["Offline Document Ingestion Pipeline"]
        DOCS["Curated PDF & HTML in data/"] --> ING["backend/scripts/ingesta.py"]
        ING -->|"Split (1000/200) + Relative Metadata"| BATCH["Batch Loop (batch_size=64)"]
        BATCH -->|"Embed batches"| OL
        BATCH -->|"Insert vectors + JSONB"| DB
    end
```

---

## 2. Technical Feasibility & Performance Benchmarks

### 2.1 Execution Environment & Hardware Baseline

The system architecture was validated on a standard developer workstation without requiring enterprise server hardware:

- **Host OS & Architecture:** Microsoft Windows 11 (`win32`, x86_64) running PowerShell.
- **Runtime & Event Loop:** Python 3.13.15 (`venv`) configured with `asyncio.SelectorEventLoop` on Windows to support asynchronous PostgreSQL drivers (`psycopg_async`).
- **Indexed Knowledge Base:** Curated C language textbooks, standard library references, and lecture notes stored in `data/`, producing **>9,000 indexed chunks** (`chunk_size=1000`, `chunk_overlap=200`) inside collection `tutor_c`.

### 2.2 Stage-by-Stage Latency Distribution

The chart below illustrates the typical response time breakdown observed during end-to-end validation on Windows 11 x64:

```mermaid
xychart-beta
    title "Average Request Latency Breakdown on Windows 11 x64 (ms)"
    x-axis ["1. Pydantic Validation", "2. Ollama Embedding", "3. pgvector Search", "4. Groq LLM Inference"]
    y-axis "Time (milliseconds)" 0 --> 1300
    bar [4, 65, 115, 1120]
```

### 2.3 Key Technical Risks & Validated Mitigations

| Technical Risk | Empirical Evidence | Implemented Mitigation |
| :--- | :--- | :--- |
| **Windows `ProactorEventLoop` incompatibility with `psycopg_async`** | Default `asyncio.run()` on `win32` fails when opening async PostgreSQL sockets. | Explicit `loop_factory=asyncio.SelectorEventLoop` configured in Windows scripts and `pytest-asyncio` fixtures. |
| **Ollama subprocess crash during bulk ingestion** | Sending >9,000 chunks in a single HTTP request caused Ollama's internal tokenizer worker to drop connections (`HTTP 400`). | Implemented chunked ingestion (`batch_size=64`) in `backend/scripts/ingesta.py`, achieving 100% deterministic indexing. |
| **Hanging connections when PostgreSQL is offline** | Verified via `scripts/spike_phase0.py` against closed port `59999` on Windows 11. | Configured `connect_args={"connect_timeout": 5}` on `create_async_engine` and mapped `RetrievalError` to HTTP `503`. |
| **Credential leakage in exception tracebacks** | SQLAlchemy connection errors embed the database password inside exception messages and stack traces. | Implemented `SecretStr` in `Settings` and `RedactingFormatter` across root and Uvicorn loggers (`***` masking). |

**Technical Verdict:** **Feasible.** Total local retrieval overhead (embedding + vector search) remains under **200 ms** on Windows 11 x64, leaving ~85% of total request time to cloud LLM token generation.

---

## 3. Economic Feasibility & Cost Comparison

### 3.1 Architecture Cost Comparison (Monthly Operational Estimate for 5,000 Student Queries)

```mermaid
xychart-beta
    title "Estimated Monthly Operating Cost by Architecture (MXN)"
    x-axis ["Hybrid Local + Groq (Chosen)", "Full Commercial API (OpenAI)", "Self-Hosted Cloud GPU VPS"]
    y-axis "Monthly Cost (MXN)" 0 --> 4500
    bar [120, 1450, 4200]
```

### 3.2 Resource Breakdown

| Resource / Component | Provider / Technology | MVP Development Cost | Pilot Monthly Cost (5k queries) | Financial Justification |
| :--- | :--- | :--- | :--- | :--- |
| **Backend & Vector DB** | Python 3.13, FastAPI, PostgreSQL 18, `pgvector` | \$0.00 MXN | \$0.00 MXN | Open-source stack (MIT / PostgreSQL License); runs locally or on existing university nodes. |
| **Embedding Generation** | Local Ollama (`nomic-embed-text`, 274 MB) | \$0.00 MXN | \$0.00 MXN | Zero per-token indexing or query embedding fees regardless of corpus size. |
| **LLM Inference** | Groq Cloud API (`openai/gpt-oss-120b`) | \$0.00 MXN *(Free Tier)* | ~\$40.00 – \$120.00 MXN *(~\$2–\$6 USD)* | Free tier covers development and testing; pay-as-you-go token pricing minimizes pilot costs. |
| **Compute & QA Tooling** | Developer workstations + GitHub + `pytest` + `vitest` | \$0.00 MXN | \$0.00 MXN | Eliminates dedicated GPU server rental (~\$4,200 MXN/month saved). |
| **Total Estimated Cost** | | **\$0.00 MXN** | **\$0.00 – \$120.00 MXN / month** | Optimal cost-performance ratio for an academic MVP. |

**Economic Verdict:** **Highly feasible** (\$0.00 MXN upfront capital expenditure).

---

## 4. Vector Database Architecture (`PostgreSQL 18 + pgvector`)

### 4.1 Entity-Relationship Diagram

Vector persistence managed via `langchain-postgres` (`PGVector` with `use_jsonb=True`) is structured into two relational tables inside `rag_db`:

```mermaid
erDiagram
    LANGCHAIN_PG_COLLECTION ||--o{ LANGCHAIN_PG_EMBEDDING : "groups (collection_id)"

    LANGCHAIN_PG_COLLECTION {
        uuid uuid PK "Unique collection identifier"
        varchar name UK "Logical collection name (default: tutor_c)"
        jsonb cmetadata "Collection-level metadata"
    }

    LANGCHAIN_PG_EMBEDDING {
        varchar id PK "Unique chunk record identifier"
        uuid collection_id FK "Foreign key referencing langchain_pg_collection.uuid"
        vector embedding "768-dimensional dense vector (nomic-embed-text)"
        text document "Chunk text content (chunk_size=1000, overlap=200)"
        jsonb cmetadata "Validated chunk metadata stored as JSONB"
    }
```

### 4.2 Vector Similarity & JSONB Metadata Dictionary

- **Distance Metric:** Cosine distance (`<=>` operator in `pgvector`), normalized by `PostgresRetriever` into a bounded similarity score:
  $$\text{score} = \text{round}(1.0 - \text{distance}, 4)$$
- **Table `langchain_pg_collection`:**
  - `uuid` (`UUID`, `PRIMARY KEY`): Unique identifier for the logical collection.
  - `name` (`VARCHAR`, `UNIQUE`, `NOT NULL`): Collection identifier (`tutor_c`).
  - `cmetadata` (`JSONB`, `NULLABLE`): Optional collection attributes.
- **Table `langchain_pg_embedding`:**
  - `id` (`VARCHAR`, `PRIMARY KEY`): Primary key assigned by `PGVector`.
  - `collection_id` (`UUID`, `FOREIGN KEY` $\rightarrow$ `langchain_pg_collection.uuid`, `ON DELETE CASCADE`): Associates each chunk with its parent collection.
  - `embedding` (`VECTOR(768)`, `NOT NULL`): Dense vector representation generated by `nomic-embed-text`.
  - `document` (`TEXT`, `NOT NULL`): Extracted text segment from curated `.pdf` and `.html` sources in `data/`.
  - `cmetadata` (`JSONB`, `NOT NULL`): Enforced metadata contract validated on retrieval by `RetrievedChunk`:
    - `source` (`string`, **required**): Relative POSIX path from `data/` (e.g., `ApunteDeCatedraInformatica2.pdf`), preventing local filesystem path disclosure (`NFR-10`).
    - `title` (`string`, **required**): Document title or filename stem.
    - `page` (`integer`, optional): Zero-based page index for PDF documents.
    - `chunk_id` (`string`, optional): Deterministic per-document, per-page identifier (`<source>:p<page>:c<index>`) preventing duplicate drift on incremental re-ingestion.