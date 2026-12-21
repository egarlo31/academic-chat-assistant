# Academic Chat Assistant

A RAG-based academic assistant for learning C programming: it explains code,
diagnoses compiler/runtime errors, and answers questions grounded in a small,
licensed corpus of official C documentation, with verifiable citations.

> **Status:** functional MVP, fully tested offline. Retrieval quality targets
> (Recall@5 ≥ 0.70, Hit@5 ≥ 0.75, MRR ≥ 0.55) are **not yet met** — see
> [Experimental results](#experimental-results) and
> [Limitations](#limitations). Generation experiments (with/without RAG) have
> not been run: they require a Groq budget that has not been authorized.

## Features

- **Hybrid retrieval (frozen final configuration):** dense search
  (`nomic-embed-text`, 768d) over PostgreSQL/pgvector fused with BM25 via
  Reciprocal Rank Fusion (k=10, candidate pool 50, final top-k 3).
- **Verifiable citations:** context chunks are numbered `[1..n]`; invented
  citations are stripped post-generation and only validated ones are returned.
- **Conversational context:** optional `history` with message/character budgets
  and heuristic query reformulation for follow-up turns.
- **Abstention:** with no retrieved evidence the assistant declines to answer
  instead of hallucinating (and does not call the LLM).
- **Idempotent, manifest-driven ingestion:** SHA-256, deterministic chunk IDs,
  upserts, pruning, index-version validation, license-checked demo corpus.
- **Operability:** `/health` (liveness), `/ready` (readiness), request IDs,
  secret-redacted logs, optional CORS and rate limiting.
- **Deployment:** `docker-compose` (PostgreSQL/pgvector + backend + frontend),
  GitHub Actions CI, `Makefile` (`setup`, `start`, `ingest`, `test`, `lint`).

```mermaid
flowchart LR
    U[Student] --> FE[React frontend]
    FE -->|POST /api/v1/chat| API[FastAPI]
    API --> CS[ChatService]
    CS --> HR[HybridRetriever<br/>dense + BM25, RRF k=10]
    HR --> PG[(PostgreSQL + pgvector<br/>eval_baseline_demo_v1)]
    HR --> OL[Ollama embeddings<br/>nomic-embed-text]
    CS --> CB[ContextBuilder<br/>numbered, delimited]
    CB --> LLM[Groq provider]
    LLM --> VAL[Citation validator]
    VAL --> API
```

## Technology stack

Python 3.12 · FastAPI · PostgreSQL 18 + pgvector · Ollama (`nomic-embed-text`) ·
Groq (LLM, injectable provider) · React 18 + Vite · Vitest · Pytest · Ruff · ESLint
· Docker Compose. Python dependencies are pinned with `uv` (`pyproject.toml` +
`uv.lock`); frontend with `frontend/package-lock.json`.

## Quick start

Requirements: Python 3.12, Node 22, Docker, and a local Ollama with the
embedding model. A Groq API key is needed for live answers.

```sh
cp .env.example .env   # set GROQ_API_KEY and POSTGRES_PASSWORD
make setup             # uv sync --frozen + npm ci
make fetch-corpus      # verified demo corpus download (SHA-256)
docker compose up -d db
POSTGRES_PASSWORD=<the same password> make ingest   # idempotent ingestion
make start             # or: uv run uvicorn main:app --app-dir backend --reload
```

Frontend (dev): `cd frontend && npm run dev` → http://127.0.0.1:5173

## API usage

```http
POST /api/v1/chat
{ "message": "How do I free memory allocated with malloc?",
  "history": [{ "role": "user", "content": "What does malloc do?" }] }
```

```json
{
  "answer": "Release it with free [1]…",
  "sources": [{ "title": "…", "url": "…", "score": 0.83 }],
  "citations": [{ "n": 1, "chunk_id": "…", "title": "…", "url": "…", "score": 0.83 }]
}
```

Errors: `422` invalid message/history · `429` rate limit · `502` LLM provider ·
`503` retrieval/configuration · `504` LLM timeout. `GET /health` and
`GET /ready` report liveness/readiness.

## Testing

```sh
uv run pytest -q                 # 157 unit/API tests (hermetic, default)
cd frontend && npm run test:run  # 53 frontend tests
make lint                        # Ruff + ESLint
```

Integration/e2e against real PostgreSQL + Ollama are opt-in via markers; see
`docs/reviews/PHASE_03_2_PREPARATION.md` and the acceptance review.

## Experimental results

Retrieval was optimized on a 64-case dev set (21 configurations) and the winner
was frozen **before** touching the held-out set. A cross-encoder reranker
(MiniLM-L6-v2 ONNX int8) was evaluated under a pre-registered protocol and
**rejected**: ΔHit@3 −0.031 [95% CI −0.109, +0.047] and ~588 ms mean reranking
latency (budget: 150 ms p95 total).

| Split (n) | Hit@3 | Recall@5 | MRR | p95 latency |
|---|---:|---:|---:|---:|
| Dev baseline dense (E0, 64) | 0.391 | 0.508 | 0.373 | 38.8 ms |
| Dev final Hybrid RRF(10) (64) | 0.484 | 0.578 | 0.394 | 39.4 ms |
| **Held-out final RRF(10) (20)** | **0.60** | **0.65** | **0.535** | **44.1 ms** |

Held-out was evaluated exactly once, after freezing the selection; differences
of one case (n=20) are not interpretable as superiority. Full evidence:
`docs/evaluation/` (registry, hypotheses, reranker protocol/results, held-out)
and `reports/experiments/`. The only statistically significant dev improvement
was Recall@5 for RRF(10) (+0.070, 95% CI [+0.016, +0.141], uncorrected).

## Limitations

- Retrieval quality targets are not met; the remaining errors are mostly
  corpus/chunk-boundary limits (pool ceiling Hit@3 0.781 on dev), not ranking.
- Generation quality (with vs without RAG) and LLM-as-judge have **not** been
  measured: they need a paid-API budget (REM-072).
- Ground truth has no human validation yet (REM-073); single-span annotation
  may penalize valid alternative evidence (REM-070).
- Demo corpus: 10 official documents. The historical corpus and the legacy
  `tutor_c` collection were not migrated (require authorization; REM-065/066).
- BM25 index is built in-process from the demo-sized corpus.
- Licence: **to be decided** (D8).

## Project documentation

`docs/project/IMPLEMENTATION_PLAN.md` (phases & decisions) ·
`docs/project/REMEDIATION_TRACKER.md` (77 tickets) ·
`docs/architecture/` (system & document pipeline, threat model) ·
`docs/evaluation/` (methodology, experiments, results) ·
`docs/reviews/` (phase reports, acceptance review).
