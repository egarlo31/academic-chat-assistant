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

- **Hybrid retrieval (frozen final configuration):** dense search over
  PostgreSQL/pgvector fused with BM25 via Reciprocal Rank Fusion
  (k=10, candidate pool 50, final top-k 3). Default embedding provider:
  Hugging Face `nomic-ai/nomic-embed-text-v1.5` (ONNX, CPU, 768d, pinned
  revision) running **inside Docker** — no host services needed.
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
- **Deployment:** Docker-only with `docker compose up -d --build`
  (PostgreSQL/pgvector + one-shot ingest service + backend + frontend);
  GitHub Actions CI; `Makefile` kept as an optional development helper.

```mermaid
flowchart LR
    U[Student] --> FE[React frontend]
    FE -->|POST /api/v1/chat| API[FastAPI]
    API --> CS[ChatService]
    CS --> HR[HybridRetriever<br/>dense + BM25, RRF k=10]
    HR --> PG[(PostgreSQL + pgvector<br/>tutor_c_hf_v15)]
    HR --> EM[HF embeddings ONNX<br/>nomic-embed-text-v1.5]
    CS --> CB[ContextBuilder<br/>numbered, delimited]
    CB --> LLM[Groq provider]
    LLM --> VAL[Citation validator]
    VAL --> API
```

## Technology stack

Docker (Compose v2) · PostgreSQL 17 + pgvector · FastAPI (Python 3.12 in-container) ·
Hugging Face embeddings (`nomic-ai/nomic-embed-text-v1.5`, ONNX Runtime CPU,
pinned revision `e9b6763…`) · Groq (LLM) · React 18 + Vite served by Nginx.
Python dependencies are pinned with `uv` (`pyproject.toml` + `uv.lock`, exported
to `requirements.txt` for the image); frontend with `frontend/package-lock.json`.
**The host only needs Docker.**

Optional/historical: Ollama (`EMBEDDING_PROVIDER=ollama`) remains available
for development and for reproducing the historical experiments, but it is
**not** required to deploy or run the application.

## Quick start — un solo comando

The **only host requirement is Docker** (Engine + Compose v2). No Python,
Node.js, uv, Ollama or PostgreSQL on the host; the embedding model downloads
automatically on first run into the persistent `hf-cache` volume.

```sh
git clone <this-repo> && cd academic-chat-assistant
cp .env.example .env      # opcional: pon GROQ_API_KEY si quieres generación real
docker compose up -d --build
```

That's it. Startup order (enforced by Compose `depends_on` + healthchecks):
`db` (healthy) → `ingest` (one-shot: verified corpus download → HF embeddings
→ idempotent index into `tutor_c_hf_v15`; completes successfully) →
`backend` (only then starts) → `frontend`. First run downloads the corpus and
the ~550 MB embedding model, so it takes longer; later runs reuse the
`hf-cache` and `app-data` volumes and skip already-verified downloads.
Re-running is safe: ingestion is idempotent (upserts by deterministic chunk
IDs) and never destroys existing data or the historical `tutor_c` collection.

- App: http://127.0.0.1:8080 · Backend: http://127.0.0.1:8000/health, /ready
- **Groq:** set `GROQ_API_KEY` in `.env` for real generation. Without it the
  infrastructure still starts in **degraded mode** (`/health` OK, `/ready`
  and chat return 503) and the UI/API make that explicit — the system is not
  claimed to be fully operational. No fake keys are ever generated, and
  nothing prompts interactively during `docker compose up`.
- Caveat: changing `POSTGRES_PASSWORD` in `.env` does **not** change the
  password inside an already-created PostgreSQL volume; align them first.
  PostgreSQL is published only on loopback (`127.0.0.1:5432`).

Optional development helper (still Docker underneath):

| Command | Effect |
|---|---|
| `make run` | Checks Docker, securely prompts for missing `.env` secrets if Python 3 is available, then `docker compose up -d --build` and waits for health |
| `make stop` | Stops services, keeps persistent data/volumes |
| `make restart` | `docker compose up -d --build` again |
| `make status` | Compose status + `/health`, `/ready`, frontend |
| `make logs [SERVICE=backend]` | Live service logs (use `SERVICE=ingest` to watch ingestion) |
| `make test` | Backend (pytest) + frontend (vitest) suites (needs host Python/Node) |

Local development (hot reload, not deployment): backend with
`uv run uvicorn main:app --app-dir backend --reload` and frontend with
`cd frontend && npm run dev` → http://127.0.0.1:5173. For host development set
`HF_HOME=$HOME/.cache/huggingface EMBEDDING_PROVIDER=huggingface` so the model
is cached on the host instead of `/cache/huggingface`.

### Troubleshooting

- **`ingest` keeps the backend waiting:** watch `make logs SERVICE=ingest`.
  First run downloads corpus + model (network required once; volumes keep them).
- **Port already in use (5432/8000/8080):** stop the other process or
  `make stop` first; check with `lsof -iTCP:8080 -sTCP:LISTEN`.
- **`/ready` returns 503 but the app loads:** degraded mode — `GROQ_API_KEY`
  missing. Set it in `.env` and run `docker compose up -d`.
- **Auth errors against PostgreSQL after editing `.env`:** the password must
  match the one the existing `pgdata` volume was created with.
- **Start from scratch (destroys local demo data):**
  `docker compose down -v` — only when you really mean it.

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

Integration/e2e against real PostgreSQL (and, for the historical Ollama
provider only, a running Ollama) are opt-in via markers; see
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
