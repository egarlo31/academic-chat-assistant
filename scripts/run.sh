#!/usr/bin/env bash
# Arranque completo e idempotente de Academic Chat Assistant con un comando:
#   make run        (desde la raíz del repositorio)
# Opciones: --no-ingest (restart), --status
set -u
set -o pipefail

MODE="run"
[ "${1:-}" = "--no-ingest" ] && MODE="restart"
[ "${1:-}" = "--status" ] && MODE="status"

say()  { printf '\n==> %s\n' "$*"; }
ok()   { printf '  [OK] %s\n' "$*"; }
warn() { printf '  [AVISO] %s\n' "$*" >&2; }
die()  { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- raíz ----
# Debe ejecutarse desde la raíz del repo (donde están estos marcadores).
if [ ! -f docker-compose.yml ] || [ ! -f backend/main.py ] || [ ! -f pyproject.toml ]; then
  die "No parece la raíz de Academic Chat Assistant (cwd: $PWD). \
Regresa con: cd \"\$(git rev-parse --show-toplevel 2>/dev/null || echo /ruta/a/academic-chat-assistant)\" y ejecuta: make run"
fi

load_env() {
  [ -f .env ] || return 1
  set -a; . ./.env; set +a
}

port_busy() {  # $1=puerto; 0 si ocupado
  python3 - "$1" <<'PY'
import socket, sys
s = socket.socket()
s.settimeout(0.5)
sys.exit(0 if s.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0 else 1)
PY
}

check_port_free() {  # $1=puerto $2=servicio compose
  port_busy "$1" || return 0
  if docker compose ps --format '{{.Service}} {{.Ports}}' 2>/dev/null | grep -q "^$2 .*:$1"; then
    return 0  # ocupado por nuestro propio contenedor: compose es idempotente
  fi
  die "El puerto $1 está ocupado por otro proceso (no es el servicio '$2'). \
Libéralo o cambia el puerto. Puertos en uso: $(lsof -iTCP:"$1" -sTCP:LISTEN -P -n 2>/dev/null | tail -n +2 || echo 'desconocido')"
}

wait_url() {  # $1=url $2=segundos $3=etiqueta
  local deadline=$((SECONDS + $2))
  while [ "$SECONDS" -lt "$deadline" ]; do
    curl -fsS -m 3 "$1" >/dev/null 2>&1 && return 0
    sleep 2
  done
  warn "Sin respuesta en $3 ($1) tras $2 s"
  return 1
}

ollama_has_model() {  # $1=modelo
  curl -fsS -m 5 http://127.0.0.1:11434/api/tags 2>/dev/null | python3 -c "
import json, sys
model = sys.argv[1]
try: data = json.load(sys.stdin)
except Exception: sys.exit(1)
names = [m.get('name','') for m in data.get('models', [])]
ok = any(n == model or n.startswith(model + ':') for n in names)
sys.exit(0 if ok else 1)
" "$1"
}

# ------------------------------------------------------------- status ----
if [ "$MODE" = "status" ]; then
  say "Estado de los servicios"
  docker compose ps 2>&1 || true
  curl -fsS -m 3 http://127.0.0.1:8000/health >/dev/null 2>&1 && ok "/health responde" || warn "/health sin respuesta (backend caído o no arrancado)"
  curl -fsS -m 3 http://127.0.0.1:8000/ready >/dev/null 2>&1 && ok "/ready responde (ready)" || warn "/ready NO ready (revisa logs: make logs)"
  curl -fsS -m 3 http://127.0.0.1:8080/ >/dev/null 2>&1 && ok "Frontend responde en http://127.0.0.1:8080" || warn "Frontend sin respuesta en :8080"
  curl -fsS -m 3 http://127.0.0.1:11434/api/tags >/dev/null 2>&1 && ok "Ollama responde en :11434" || warn "Ollama sin respuesta en :11434"
  exit 0
fi

# ---------------------------------------------------------- 1-4: deps ----
say "1/9 Verificando dependencias y servicios del host"
for cmd in python3 node npm uv docker curl; do
  command -v "$cmd" >/dev/null 2>&1 || die "Falta '$cmd' en PATH. Instala: Python 3.12, Node 22, uv y Docker."
  ok "$cmd: $(command -v "$cmd")"
done
command -v ollama >/dev/null 2>&1 || die "Falta 'ollama' en PATH. Instala Ollama (https://ollama.com) y vuelve a ejecutar."
docker info >/dev/null 2>&1 || die "Docker Engine no disponible. Abre Docker Desktop (o inicia el daemon) y reintenta."
ok "Docker Engine disponible"

curl -fsS -m 5 http://127.0.0.1:11434/api/tags >/dev/null 2>&1 \
  || die "Ollama no responde en http://127.0.0.1:11434. Ábrelo (app Ollama) o ejecuta 'ollama serve' en otra terminal."
ok "Ollama ejecutándose"

# ------------------------------------------------------- 5: .env seguro ----
say "2/9 Configuración (.env)"
ENV_OUT="$(python3 scripts/ensure_env.py)" || die "Configuración incompleta (ver mensajes anteriores)."
case "$ENV_OUT" in
  *GROQ_CONFIGURED=yes*) GROQ_OK=1 ;;
  *) GROQ_OK=0; warn "GROQ_API_KEY no configurada: generación real NO disponible (modo degradado). NO está completamente operativo." ;;
esac
load_env || die "No se pudo cargar .env"
[ -n "${POSTGRES_PASSWORD:-}" ] || die "POSTGRES_PASSWORD vacía tras la configuración."
ok ".env listo (permisos 600; secretos no impresos)"

EMBED_MODEL="${OLLAMA_EMBEDDING_MODEL:-nomic-embed-text}"
if ollama_has_model "$EMBED_MODEL"; then
  ok "Modelo de embeddings '$EMBED_MODEL' presente"
else
  say "Descargando modelo de embeddings ausente: $EMBED_MODEL"
  ollama pull "$EMBED_MODEL" || die "Fallo al descargar '$EMBED_MODEL' (¿red?). Reintenta con: ollama pull $EMBED_MODEL"
  ok "Modelo '$EMBED_MODEL' descargado"
fi

if [ "$MODE" = "restart" ]; then
  say "Restart (sin descargar corpus ni reingerir)"
  check_port_free 5432 db; check_port_free 8000 backend; check_port_free 8080 frontend
  docker compose up -d --build || die "Fallo al construir/levantar con Docker Compose."
  wait_url http://127.0.0.1:8000/health 90 "backend" || die "Backend no responde: revisa 'make logs'"
  wait_url http://127.0.0.1:8080/ 60 "frontend" || die "Frontend no responde: revisa 'make logs'"
  if [ "$GROQ_OK" = 1 ]; then wait_url http://127.0.0.1:8000/ready 60 "/ready" || warn "/ready no responde aún (revisa logs)"; fi
  echo; docker compose ps
  echo "Aplicación: http://127.0.0.1:8080"
  [ "$GROQ_OK" = 1 ] || { warn "Modo degradado: sin GROQ_API_KEY la generación no estará disponible."; exit 2; }
  exit 0
fi

# ------------------------------------------------- 6: dependencias ----
say "3/9 Dependencias del proyecto (uv)"
uv sync --frozen || die "Fallo en 'uv sync --frozen'."
ok "Entorno Python sincronizado"
if [ ! -d frontend/node_modules ]; then
  say "    Instalando dependencias del frontend (npm ci)..."
  (cd frontend && npm ci) || die "Fallo en 'npm ci'."
fi

# ------------------------------------------------------- 7: corpus ----
say "4/9 Corpus (descarga verificada por SHA-256 si falta)"
uv run python scripts/fetch_demo_corpus.py --ipv4 || die "Fallo al descargar/verificar el corpus."
ok "Corpus presente y verificado"

check_port_free 5432 db; check_port_free 8000 backend; check_port_free 8080 frontend
ok "Puertos 5432/8000/8080 libres o nuestros"

# ---------------------------------------------------- 8-9: PostgreSQL ----
say "5/9 PostgreSQL + pgvector"
docker compose up -d db || die "Fallo al iniciar PostgreSQL."
HEALTHY=0
for _ in $(seq 1 30); do
  st="$(docker compose ps --format '{{.Health}}' db 2>/dev/null | head -1)"
  [ "$st" = "healthy" ] && { HEALTHY=1; break; }
  sleep 2
done
[ "$HEALTHY" = 1 ] || die "PostgreSQL no llegó a 'healthy' en 60 s. Revisa: docker compose logs db"
ok "PostgreSQL saludable"
docker compose exec -T db psql -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-rag_db}" \
  -tAc "CREATE EXTENSION IF NOT EXISTS vector; SELECT 1 FROM pg_extension WHERE extname='vector';" \
  | grep -q "^1$" || die "La extensión pgvector (vector) no está disponible en la BD."
ok "Extensión pgvector disponible"

# ------------------------------------------------- 10-11: ingesta ----
COLLECTION="${PG_VECTOR_COLLECTION:-tutor_c}"
say "6/9 Ingesta idempotente (colección: $COLLECTION)"
uv run python backend/scripts/ingesta.py --manifest data/manifests/corpus.demo.json \
  --collection "$COLLECTION" || die "Falló la ingesta. Si fue interrumpida, reejecuta 'make run': es idempotente (upserts, sin duplicados)."
ok "Ingesta completada/no-op"

# El retriever usa PG_VECTOR_COLLECTION (.env): debe coincidir con lo indexado.
INDEX_JSON="data/indexes/${COLLECTION}.json"
[ -f "$INDEX_JSON" ] || die "No existe $INDEX_JSON: la colección indexada no coincide con la del retriever ($COLLECTION)."
grep -q "\"collection_name\": \"$COLLECTION\"" "$INDEX_JSON" \
  || die "$INDEX_JSON no declara collection_name=$COLLECTION."
N_CHUNKS="$(docker compose exec -T db psql -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-rag_db}" -tAc \
  "SELECT count(*) FROM langchain_pg_embedding e JOIN langchain_pg_collection c ON e.collection_id=c.uuid WHERE c.name='$COLLECTION';")" \
  || die "No se pudo contar la colección $COLLECTION en PostgreSQL."
[ "${N_CHUNKS:-0}" -gt 0 ] 2>/dev/null || die "La colección '$COLLECTION' está vacía (0 chunks): retriever sin datos."
ok "Colección retriever == indexada: $COLLECTION ($N_CHUNKS chunks)"

# ------------------------------------------------ 12-14: app + salud ----
say "7/9 Construyendo e iniciando backend y frontend"
docker compose up -d --build backend frontend || die "Fallo al construir/iniciar backend/frontend."

say "8/9 Esperando /health y /ready"
wait_url http://127.0.0.1:8000/health 120 "/health" || die "Backend no responde en /health. Revisa: make logs"
ok "/health responde"
if [ "$GROQ_OK" = 1 ]; then
  wait_url http://127.0.0.1:8000/ready 90 "/ready" || die "Backend no está ready (¿PG/Ollama?). Revisa: make logs"
  ok "/ready responde"
fi
wait_url http://127.0.0.1:8080/ 90 "frontend" || die "El frontend no responde en http://127.0.0.1:8080. Revisa: make logs"
ok "Frontend responde"

say "9/9 Conectividad Docker -> Ollama"
docker compose exec -T backend python -c "
import json, urllib.request
data = json.load(urllib.request.urlopen('http://host.docker.internal:11434/api/tags', timeout=10))
names = [m.get('name','') for m in data.get('models', [])]
assert any(n.startswith('$EMBED_MODEL') for n in names), names
print('ok')
" >/dev/null 2>&1 || die "El backend (Docker) no alcanza Ollama/modelo '$EMBED_MODEL' vía host.docker.internal:11434. Revisa Ollama y 'make logs'."
ok "Backend alcanza Ollama y el modelo de embeddings"

say "Estado final"
docker compose ps
echo
echo "  Aplicación : http://127.0.0.1:8080"
echo "  Backend    : http://127.0.0.1:8000/health  /ready"
echo "  PostgreSQL : 127.0.0.1:5432 (base ${POSTGRES_DB:-rag_db}, colección $COLLECTION, $N_CHUNKS chunks)"
echo "  Ollama     : http://127.0.0.1:11434 (modelo $EMBED_MODEL)"
echo "  Logs       : make logs      Parar: make stop (conserva datos)"
if [ "$GROQ_OK" = 1 ]; then
  echo "  ESTADO     : OPERATIVO (con generación Groq configurada)"
  exit 0
fi
echo "  ESTADO     : DEGRADADO — sin GROQ_API_KEY la generación real NO está disponible."
echo "               Configura GROQ_API_KEY en .env (sin mostrarla) y ejecuta: make restart"
exit 2
