# LLM local (llama.cpp + GGUF)

## Selección del modelo

Candidato único descargado y probado (sin descargas múltiples):

| Criterio | Qwen2.5-Coder-3B-Instruct (GGUF Q4_K_M) |
|---|---|
| Parámetros / cuantización | 3B, Q4_K_M (~1,9 GB; ~1,5 GB medidos en caché) |
| Licencia | Apache-2.0 (tarjeta del modelo en HF) |
| Fortalezas | Código (C incluido), seguimiento de instrucciones en español, uso de contexto |
| CPU | Sí, objetivo del despliegue; GPU opcional no probada en este equipo |
| Instruct | Sí (chat) |

Alternativas descartadas por alcance: modelos <1,5B pierden seguimiento de
instrucciones; 7B+ duplican memoria/latencia en CPU sin evidencia de
necesidad. Sin fine-tuning.

## Uso

```bash
# 1) Levanta el servidor de inferencia (perfil opcional, caché en `llm-cache`)
docker compose --profile local-llm up -d llm
# 2) Apunta el backend al proveedor local (sin claves, sin fallback)
LLM_PROVIDER=local docker compose up -d backend   # o edita .env: LLM_PROVIDER=local
curl http://127.0.0.1:8091/health                  # healthcheck del servidor
```

- Interfaz: servidor llama.cpp con API OpenAI-compatible
  (`/v1/chat/completions`, `/health`), consumido por `LocalLLMProvider`
  (httpx, timeout configurable `LOCAL_LLM_TIMEOUT_SECONDS`, cancelación de
  la corrutina del llamante cancela la petición).
- Límites: servicio `llm` con 4 CPU / 6 GiB; contexto 4096; hilos 4.
- Errores: timeout → `LLMTimeoutError`; HTTP/red → `LLMProviderError`.
  Nunca se cae a Groq automáticamente (sin consentimiento explícito vía
  `LLM_PROVIDER=groq`).
- Evidencia en este equipo: `/health` OK tras la carga; generación real de
  una explicación correcta sobre índices de arrays en ~3 s; benchmark de C
  en subconjunto: **13/20 (65 %) en 167 s** (~31 tok/s), en
  `reports/experiments/c_benchmark/results_local.json`. La ejecución
  completa de los 106 casos y la evaluación humana quedan pendientes
  (ver `C_TUTOR_EVALUATION.md`).
