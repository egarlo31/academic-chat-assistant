# Academic Chat Assistant

LLM-based academic assistant for programming support, focused on code
explanation, error analysis, and educational guidance in C, C++, and Python.

## Phase 1 — ChatService and retriever boundary

`ChatService` is now decoupled from the concrete PostgreSQL retriever:

- It depends on the existing `DocumentRetriever` abstraction. No new
  interfaces were introduced.
- The retriever is mandatory in the constructor; the implicit
  `retriever or PostgresRetriever()` fallback was removed.
- The existing `LLMProvider` injection is preserved.
- Retrieval uses the configured `RAG_TOP_K` limit instead of a hardcoded `3`.
- The retriever ordering and the prompt were not changed.

Tests were added in `backend/tests/test_chat_service.py` to verify that:

- `ChatService` calls the injected retriever.
- The configured retrieval limit is used.
- Retrieved chunks are propagated into the prompt.
- A retriever is required to construct the service.
- A fake retriever allows the service to be tested without PostgreSQL.

Run the backend tests with:

```sh
./scripts/test_backend.sh
```
