# Academic Chat Assistant

LLM-based academic assistant for programming support, focused on code
explanation, error analysis, and educational guidance in C.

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

## Fase 2 — API y contrato

`POST /api/v1/chat` recibe `{ "message": "..." }` (1 a 4000 caracteres) y
responde:

```json
{
  "answer": "...",
  "sources": [{ "title": "...", "url": "...", "score": 0.91 }]
}
```

- `ChatService.ask()` devuelve `AskResult(answer, sources)`.
- La ruta obtiene el servicio con `Depends(get_chat_service)`.
- `history` no se incluye en esta iteración.

| Situación                        | HTTP |
|----------------------------------|------|
| Mensaje inválido                 | 422  |
| `LLMRateLimitError`              | 429  |
| `LLMProviderError`               | 502  |
| `LLMConfigurationError`          | 503  |
| `RetrievalError`                 | 503  |
| Servicio de chat no inicializado | 503  |
| `LLMTimeoutError`                | 504  |

Pendiente para la Fase 4: `PostgresRetriever` todavía devuelve `[]` cuando
falla; debe lanzar `RetrievalError` para que el 503 ocurra con el sistema real.

Las pruebas de la ruta están en `backend/tests/test_routes_chat.py`.
