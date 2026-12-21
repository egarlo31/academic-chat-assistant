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

## Quick start — un solo comando

Requirements: Python 3.12, Node 22, Docker (Engine running) and a **running**
local Ollama. The embedding model (`nomic-embed-text`) is pulled automatically
only if missing.

```sh
cd <repo-root>   # ¡desde la raíz! Si estás en frontend/: cd ..
make run
```

`make run` does everything, in order: checks host dependencies, Docker and
Ollama; creates `.env` from `.env.example` if missing and securely prompts
(hidden input, never printed or logged) for any missing credentials;
syncs Python deps; downloads/verifies the corpus by SHA-256 only if needed;
starts PostgreSQL/pgvector and waits until healthy; runs the idempotent
ingestion into `PG_VECTOR_COLLECTION` and verifies that the retriever uses
exactly that collection; builds/starts backend + frontend; waits for
`/health`, `/ready` and the frontend; verifies Docker→Ollama connectivity;
and prints the final status and URLs. Re-running it is safe: no documents
are duplicated and no data is destroyed.

- App: http://127.0.0.1:8080 · Backend: http://127.0.0.1:8000/health, /ready
- **Groq:** without a real `GROQ_API_KEY` the system starts in **degraded
  mode** (`/health` OK, `/ready` and chat return 503) and `make run` says so
  explicitly and exits with code 2 — it never claims to be fully operational.
  Configure the key (prompted securely on first run, or edit `.env`) and run
  `make restart`. No fake keys are ever generated.
- Caveat: changing `POSTGRES_PASSWORD` in `.env` does **not** change the
  password inside an already-created PostgreSQL volume; align them first.

| Command | Effect |
|---|---|
| `make run` | Full idempotent bootstrap + startup + verification |
| `make stop` | Stops services, keeps persistent data |
| `make restart` | Rebuilds/restarts the app; no corpus download or ingestion |
| `make status` | Compose status + `/health`, `/ready`, frontend, Ollama |
| `make logs [SERVICE=backend]` | Live service logs |
| `make test` | Backend (pytest) + frontend (vitest) suites |

Frontend (dev): `cd frontend && npm run dev` → http://127.0.0.1:5173

### Dependency audit (frontend)

`npm audit` initially reported 3 moderate + 3 critical vulnerabilities, all
in **devDependencies** (`vite` 5.4.x, `vitest` 2.x and transitives `esbuild`,
`tinypool`, `@vitest/mocker`/`vite-node`). Fixed without `--force` by upgrading
to `vite ^6.4.6`, `vitest ^4.1.12`, `@vitejs/plugin-react ^5.2.0` (peer-compatible
with Vite 6) and adding the explicit peer `@testing-library/dom`; the lockfile
was regenerated (`npm install --legacy-peer-deps` works around an npm 10.9.9
arborist bug with Vitest 4 optional peers; `npm ci` — as used by Docker —
works from the resulting lock). Result: **0 vulnerabilities**, 53 frontend
tests, build and lint passing. The affected packages are dev/test tooling
only: they are not shipped in the production frontend artifact (static
`dist/` served by nginx), and the Vite dev server binds to loopback by default.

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
