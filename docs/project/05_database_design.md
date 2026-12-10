# Vector Database Design, Justification, and Implementation Specifications

## 1. Database Overview & Verified Execution Environment

The Academic Chat Assistant uses **PostgreSQL 18** with the **`pgvector`** extension (`rag_db`) as its sole persistent storage engine. In compliance with **FR-09** and **DATA-02**, active conversational context is held transiently in memory per session and is not stored in the database; PostgreSQL is dedicated exclusively to storing curated C programming documentation, 768-dimensional dense embeddings, and source-traceability metadata (**DATA-07**, **DATA-08**).

| Parameter | Specification |
| :--- | :--- |
| **Database Engine & Extension** | PostgreSQL 18 + `pgvector` (`CREATE EXTENSION IF NOT EXISTS vector;`) |
| **Database & Logical Collection** | Database `rag_db` (`127.0.0.1:5432`), collection `tutor_c` (`PG_VECTOR_COLLECTION`) |
| **Vector Dimensionality & Model** | `VECTOR(768)` generated locally via Ollama (`nomic-embed-text`, 274 MB) |
| **Indexed Corpus Volume** | Over 9,000 text chunks (`chunk_size=1000`, `chunk_overlap=200`) from curated C `.pdf` and `.html` sources in `data/` |
| **ORM & Vector Store Adapter** | SQLAlchemy 2.x + `langchain-postgres` (`PGVector` configured with `use_jsonb=True`) |
| **Host OS & Runtime Baseline** | Microsoft Windows 11 (`win32`, x86_64), Python 3.13.15 (`tutor_env_win`) |
| **Async Event Loop Policy** | Explicit `asyncio.SelectorEventLoop` on `win32` (`loop_factory=asyncio.SelectorEventLoop`) for `psycopg_async` compatibility |

---

## 2. Database Diagrams

### 2.1 Entity-Relationship Diagram (ER) & JSONB Metadata Contract

Using `PGVector` with `use_jsonb=True`, persistence is structured into two relational tables inside `rag_db`, paired with a strict JSONB metadata contract enforced at ingestion time (`backend/scripts/ingesta.py`) and validated on every query by Pydantic (`RetrievedChunk` in `backend/app/rag/retriever.py`):

```mermaid
erDiagram
    LANGCHAIN_PG_COLLECTION ||--o{ LANGCHAIN_PG_EMBEDDING : "groups (collection_id)"
    LANGCHAIN_PG_EMBEDDING ||--|| CMETADATA_SCHEMA : "stores validated JSONB"

    LANGCHAIN_PG_COLLECTION {
        uuid uuid PK "Primary key (auto-generated UUID)"
        varchar name UK "Unique collection name (default: tutor_c)"
        jsonb cmetadata "Optional collection-level metadata"
    }

    LANGCHAIN_PG_EMBEDDING {
        varchar id PK "Unique chunk record identifier"
        uuid collection_id FK "FK -> langchain_pg_collection.uuid (ON DELETE CASCADE)"
        vector embedding "VECTOR(768) dense embedding (nomic-embed-text)"
        text document "Plain-text document segment (1000 chars, 200 overlap)"
        jsonb cmetadata "Chunk traceability metadata stored as JSONB"
    }

    CMETADATA_SCHEMA {
        string source "REQUIRED: Relative POSIX path from data/ (e.g., manual/pointers.pdf)"
        string title "REQUIRED: Document title or filename stem"
        integer page "OPTIONAL: Zero-based page index (PDF sources)"
        string chunk_id "OPTIONAL: Deterministic ID (<source>:p<page>:c<idx>)"
    }
```

### 2.2 Read/Write Persistence Architecture

The database decouples **offline batch ingestion** (synchronous writes) from **online semantic retrieval** (asynchronous top-$k$ cosine search):

```mermaid
flowchart TB
    subgraph WritePath["Offline Ingestion Pipeline (backend/scripts/ingesta.py)"]
        FILES["Curated C PDF & HTML Files (data/)"] --> SPLIT["RecursiveCharacterTextSplitter\n(chunk_size=1000, chunk_overlap=200)"]
        SPLIT --> META["normalize_chunks_metadata()\nRelative source + title + deterministic chunk_id"]
        META --> BATCH["Batch Processor (batch_size=64)"]
        BATCH --> OLLAMA_W["Ollama API (127.0.0.1:11434)\nnomic-embed-text -> 768d vectors"]
        OLLAMA_W -->|"Driver: postgresql+psycopg (sync)"| PG_EMB[("langchain_pg_embedding\nVECTOR(768) + JSONB")]
    end

    subgraph ReadPath["Online Retrieval Pipeline (PostgresRetriever.retrieve)"]
        QUERY["Student Query (POST /api/v1/chat)"] --> OLLAMA_R["Ollama API (127.0.0.1:11434)\nEmbed query -> 768d vector"]
        OLLAMA_R -->|"Driver: postgresql+psycopg_async\n(SelectorEventLoop, connect_timeout=5)"| SEARCH["pgvector Cosine Distance (<=>)\nORDER BY embedding <=> query_vec LIMIT k"]
        PG_COL[("langchain_pg_collection\nname = 'tutor_c'")] --- PG_EMB
        PG_EMB --> SEARCH
        SEARCH --> PYD["RetrievedChunk Pydantic Validation\nscore = round(1.0 - distance, 4)"]
        PYD -->|"Valid non-empty source & title"| SORT["Sort score DESC -> ChatService"]
        PYD -->|"Missing source or title"| ERR_M["InvalidChunkMetadataError -> HTTP 503"]
        SEARCH -->|"Connection refused / Timeout"| ERR_C["RetrievalError -> HTTP 503"]
    end
```

---

## 3. Why PostgreSQL 18 + `pgvector` Was Chosen

### 3.1 Architectural & Engineering Rationale

1. **Unified Relational + Vector Engine (Zero Infrastructure Sprawl):**
   Instead of deploying a standalone vector database alongside a relational store, `pgvector` runs directly inside PostgreSQL 18. Vector embeddings (`VECTOR(768)`), raw text chunks (`TEXT`), and structured metadata (`JSONB`) live in a single ACID-compliant database with standard backups, transactions, and SQL inspection.
2. **Native JSONB Metadata Filtering (`use_jsonb=True`):**
   Enabling `use_jsonb=True` in `PGVector` replaces legacy Entity-Attribute-Value (EAV) metadata tables with native PostgreSQL `JSONB`. This supports fast containment filtering (`@>`), clean schema evolution for language standards or compiler versions (**FR-18**), and direct deserialization into Pydantic models.
3. **Zero Licensing & Operational Cost (`$0.00 MXN`):**
   Both PostgreSQL 18 and `pgvector` are open-source and run locally on developer workstations, eliminating recurring SaaS vector-hosting fees (e.g., Pinecone) and external network latency during similarity searches (~115 ms average search time on Windows 11 x64).
4. **Scope-Aligned Minimalism (`FR-09`, `DATA-02`):**
   Because the MVP explicitly excludes persistent cross-session chat history and user accounts, the schema avoids unnecessary `users`, `sessions`, or `messages` tables—minimizing attack surface, PII storage, and migration complexity.
5. **Production-Grade Connection & Security Controls (`FR-11`, `NFR-08`, `NFR-10`):**
   SQLAlchemy's `URL.create(...)` safely handles special characters in `POSTGRES_PASSWORD`, `connect_args={"connect_timeout": 5}` bounds TCP wait times when the database is offline, and `SecretStr` + `RedactingFormatter` prevent database credentials from leaking in connection error tracebacks.

### 3.2 Comparative Evaluation Against Alternatives

| Criterion | PostgreSQL 18 + `pgvector` (Selected) | Embedded File Store (Chroma / FAISS) | Managed Cloud Vector DB (Pinecone) |
| :--- | :--- | :--- | :--- |
| **ACID Transactions & Concurrency** | Full multi-process ACID compliance | Limited concurrent write safety (file locks) | Managed cloud consistency |
| **Metadata Filtering** | Native SQL + `JSONB` operators (`@>`) | Basic key-value filtering | Proprietary filter DSL |
| **Local Cost & Privacy** | `$0.00 MXN`, 100% local data | `$0.00 MXN`, local files | Recurring monthly cost + cloud upload |
| **Windows 11 + Python 3.13 Support** | Mature via `psycopg` 3 (`SelectorEventLoop`) | Occasional C++ build/wheel friction on Python 3.13 | HTTP SDK only |
| **Production Scalability** | Scales to millions of vectors (HNSW / IVFFlat) | Prototype-oriented | High cloud scale |

---

## 4. How the Database Is Used: Implementation Specifications

### 4.1 Dual-Driver Strategy (Sync Ingestion vs. Async Retrieval)

- **Synchronous Write Engine (`get_database_url_sync` $\rightarrow$ `postgresql+psycopg`):**
  Used by `backend/scripts/ingesta.py` during offline corpus indexing. Chunks are inserted in batches of **64 documents** (`batch_size = 64`) via `vector_store.add_documents(lote)`. Batching prevents Ollama's local embedding worker subprocess on Windows from exhausting sockets or returning `HTTP 400` when indexing over 9,000 chunks.
- **Asynchronous Read Engine (`get_database_url_async` $\rightarrow$ `postgresql+psycopg_async`):**
  Used by `PostgresRetriever` (`backend/app/rag/retriever.py`) inside FastAPI's async request lifecycle. On Windows (`sys.platform == "win32"`), CLI verification scripts and `pytest-asyncio` configure `asyncio.SelectorEventLoop` because `psycopg_async` requires selector-based socket polling rather than Windows' default `ProactorEventLoop`.

### 4.2 Similarity Scoring & Filtering Pipeline

1. **Query Embedding:** `PostgresRetriever.retrieve()` sends the user query to Ollama (`nomic-embed-text`) to obtain a 768-dimensional float vector.
2. **Cosine Distance Lookup:** `asimilarity_search_with_score(query, k=limit, filter=filters)` executes a `pgvector` cosine distance (`<=>`) search scoped to collection `tutor_c`.
3. **Score Normalization:** Raw cosine distance ($d \in [0, 2]$) is converted into a bounded similarity score:
   $$\text{score} = \text{round}(1.0 - d, 4)$$
4. **Thresholding & Ordering:** Fragments with `score` below `min_score` (when specified) are discarded, and surviving chunks are sorted in descending order by `score`.

### 4.3 Metadata Contract & Traceability Enforcement (`NFR-10`, `FR-20`)

Every row stored in `langchain_pg_embedding.cmetadata` must satisfy a strict contract:
- **Path Normalization on Write:** `normalize_chunks_metadata()` converts absolute OS paths (such as `C:\Dev\Escom\...\data\manual.pdf`) into relative POSIX paths (`manual.pdf`), preventing local filesystem structure disclosure (`NFR-10`).
- **Deterministic Chunk IDs:** Each fragment receives `<source>:p<page>:c<index>` (e.g., `ApunteDeCatedraInformatica2.pdf:p12:c1`), ensuring reproducible citations and auditability (`NFR-09`).
- **Strict Validation on Read:** `RetrievedChunk` validates that `source` and `title` are non-empty strings. Any corrupted or legacy row missing these keys raises `InvalidChunkMetadataError` (a subclass of `RetrievalError`), aborting the request safely instead of returning unattributed context.

### 4.4 Fault Tolerance & Credential Protection (`F4-02`, `F4-05`)

- **Bounded Connection Timeout:** `create_async_engine` is initialized with `connect_args={"connect_timeout": 5}`. Verified via `scripts/spike_phase0.py` on Windows 11 with `POSTGRES_PORT=59999` (closed TCP port): `/health` remains `200 OK` while `POST /api/v1/chat` catches the database failure as `RetrievalError` and returns `503 Service Unavailable`.
- **Log & Traceback Redaction:** Because SQLAlchemy connection exceptions can embed `postgresql+psycopg_async://user:password@host:5432/rag_db` inside exception messages and stack traces, `RedactingFormatter` intercepts all root and Uvicorn log records and replaces active secrets (`POSTGRES_PASSWORD`, `GROQ_API_KEY`) with `***`.

---

## 5. Physical Data Dictionary & Reference SQL

### 5.1 Table `langchain_pg_collection`

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `uuid` | `UUID` | `PRIMARY KEY` | Unique internal identifier for the collection. |
| `name` | `VARCHAR` | `UNIQUE, NOT NULL` | Logical corpus name (`tutor_c`). |
| `cmetadata` | `JSONB` | `NULLABLE` | Optional collection-level metadata. |

### 5.2 Table `langchain_pg_embedding`

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `VARCHAR` | `PRIMARY KEY` | Unique row identifier assigned during ingestion. |
| `collection_id` | `UUID` | `FOREIGN KEY` $\rightarrow$ `langchain_pg_collection(uuid)` `ON DELETE CASCADE` | Associates each embedded chunk with its collection. |
| `embedding` | `VECTOR(768)` | `NOT NULL` | 768-dimensional dense embedding generated by `nomic-embed-text`. |
| `document` | `TEXT` | `NOT NULL` | Plain-text chunk content (`chunk_size=1000`, `chunk_overlap=200`). |
| `cmetadata` | `JSONB` | `NOT NULL` | Validated JSONB object storing source traceability fields. |

### 5.3 `cmetadata` JSONB Keys

| Key | JSON Type | Required | Validation & Usage |
| :--- | :--- | :--- | :--- |
| `source` | `string` | **Yes** | Relative POSIX path from `data/`. Returned in API `sources` for citation traceability. |
| `title` | `string` | **Yes** | Document title or filename stem. Validated non-empty by `RetrievedChunk`. |
| `page` | `integer` | No | Zero-based source page number for PDF documents. |
| `chunk_id` | `string` | No | Deterministic per-page identifier (`<source>:p<page>:c<idx>`). |

### 5.4 Reference DDL & Retrieval Query

```sql
-- 1. Enable pgvector extension in rag_db
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Cosine similarity query executed by PostgresRetriever
SELECT
    e.id,
    e.document,
    e.cmetadata,
    (e.embedding <=> :query_embedding::vector) AS cosine_distance,
    ROUND((1.0 - (e.embedding <=> :query_embedding::vector))::numeric, 4) AS similarity_score
FROM langchain_pg_embedding e
JOIN langchain_pg_collection c ON e.collection_id = c.uuid
WHERE c.name = 'tutor_c'
ORDER BY e.embedding <=> :query_embedding::vector ASC
LIMIT :top_k;
```