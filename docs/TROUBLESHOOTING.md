# Troubleshooting

## Arranque

- **`ingest` no termina / backend no arranca:** el backend espera a que
  `ingest` complete (corpus + modelo + embeddings en CPU; la primera vez
  descarga ~550 MB de modelo). Mira `make logs SERVICE=ingest`. Reejecutar
  `docker compose up -d --build` reanuda de forma idempotente.
- **`/ready` devuelve 503 pero la app carga:** modo degradado — falta
  `GROQ_API_KEY` (proveedor `groq`) o el servidor local no responde
  (`LLM_PROVIDER=local`). Configura el proveedor y reinicia el backend.
- **Puertos ocupados (5432/8000/8080/8090/8091):** libera el puerto o haz
  `make stop` antes; `lsof -iTCP:8080 -sTCP:LISTEN` identifica el proceso.
- **Error de autenticación PostgreSQL tras editar `.env`:** la contraseña
  debe coincidir con la del volumen `pgdata` ya creado (cambiarla en
  `.env` no la cambia dentro de un volumen existente).

## Ingesta

- **Tarda varios minutos:** inferencia ONNX en CPU (360 chunks). Si quería
  reutilizar, la corpus/modelo ya están en volúmenes; el recómputo por
  recreación de `ingest` está registrado como REM-078.
- **`Ya hay una ingesta en curso`:** otra ingesta retiene el lock de la
  colección (REM-079). Espera a que termine o revisa procesos con
  `docker compose ps`.

## LLM local

- **`/health` del llm devuelve 503 «Loading model»:** el GGUF aún se está
  cargando/descargando al volumen `llm-cache`; espera y reintenta.
- **El chat tarda mucho:** es inferencia CPU real (no el fake); revisa
  límites `LOCAL_LLM_TIMEOUT_SECONDS` y el consumo del perfil.

## Diagnóstico C

- **Sin diagnósticos verificados en el chat:** el servicio está apagado
  por defecto. Actívalo con
  `docker compose --profile diagnostics up -d diagnostics` y
  `C_DIAGNOSTICS_URL=http://diagnostics:8090` para el backend.

## Desarrollo en host

- **Tests de integración omitidos:** sin `TEST_POSTGRES_URL` la suite PG
  aislada se omite (nunca se apunta a la BD del usuario por defecto).
- **Embeddings en host:** usa `HF_HOME=$HOME/.cache/huggingface`; sin eso
  el proveedor intenta `/cache/huggingface`.
