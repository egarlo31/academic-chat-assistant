#!/usr/bin/env bash
# Arranque Docker-only (herramienta opcional de desarrollo):
#   make run        (desde la raíz del repositorio)
# Opciones: --no-ingest (restart sin forzar ingesta extra), --status
#
# El despliegue canónico es `docker compose up -d --build` sin este script.
# Aquí solo se añade, si hay Python 3 en el host, la configuración segura
# de .env; todo lo demás lo hace Docker Compose (incluida la ingesta).
set -u
set -o pipefail

MODE="run"
[ "${1:-}" = "--no-ingest" ] && MODE="restart"
[ "${1:-}" = "--status" ] && MODE="status"

say()  { printf '\n==> %s\n' "$*"; }
ok()   { printf '  [OK] %s\n' "$*"; }
warn() { printf '  [AVISO] %s\n' "$*" >&2; }
die()  { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

if [ ! -f docker-compose.yml ] || [ ! -f backend/main.py ] || [ ! -f pyproject.toml ]; then
  die "No parece la raíz de Academic Chat Assistant (cwd: $PWD). \
Regresa con: cd \"\$(git rev-parse --show-toplevel 2>/dev/null || echo /ruta/a/academic-chat-assistant)\" y ejecuta: make run"
fi

wait_url() {  # $1=url $2=segundos $3=etiqueta
  local deadline=$((SECONDS + $2))
  while [ "$SECONDS" -lt "$deadline" ]; do
    curl -fsS -m 3 "$1" >/dev/null 2>&1 && return 0
    sleep 2
  done
  warn "Sin respuesta en $3 ($1) tras $2 s"
  return 1
}

if [ "$MODE" = "status" ]; then
  say "Estado de los servicios (Docker)"
  docker compose ps 2>&1 || true
  curl -fsS -m 3 http://127.0.0.1:8000/health >/dev/null 2>&1 && ok "/health responde" || warn "/health sin respuesta (backend caído o no arrancado)"
  curl -fsS -m 3 http://127.0.0.1:8000/ready >/dev/null 2>&1 && ok "/ready responde (ready)" \
    || warn "/ready NO ready (sin GROQ_API_KEY queda en degradado; revisa: make logs)"
  curl -fsS -m 3 http://127.0.0.1:8080/ >/dev/null 2>&1 && ok "Frontend responde en http://127.0.0.1:8080" || warn "Frontend sin respuesta en :8080"
  exit 0
fi

# ---------------------------------------------------------- 1: Docker ----
say "1/4 Verificando Docker"
command -v docker >/dev/null 2>&1 || die "Falta 'docker' en PATH. Instala Docker Desktop/Engine: es la única dependencia del host."
docker info >/dev/null 2>&1 || die "Docker Engine no disponible. Abre Docker Desktop (o inicia el daemon) y reintenta."
ok "Docker Engine disponible (sin Python/Node/uv/Ollama en el host)"

# ----------------------------------------------------- 2: configuración ----
say "2/4 Configuración (.env)"
GROQ_OK=0
if command -v python3 >/dev/null 2>&1; then
  ENV_OUT="$(python3 scripts/ensure_env.py)" || die "Configuración incompleta (ver mensajes anteriores)."
  case "$ENV_OUT" in *GROQ_CONFIGURED=yes*) GROQ_OK=1 ;; esac
else
  [ -f .env ] || cp .env.example .env
  warn "Sin python3 en el host: se usa .env tal cual; configura GROQ_API_KEY a mano si la quieres."
  grep -q '^GROQ_API_KEY=.\+' .env 2>/dev/null && GROQ_OK=1
fi
[ "$GROQ_OK" = 1 ] || warn "GROQ_API_KEY no configurada: generación deshabilitada (modo degradado). NO está completamente operativo."

# ------------------------------------------------- 3: compose (ingest) ----
say "3/4 docker compose up -d --build (incluye ingesta automática en contenedor)"
docker compose up -d --build || die "Fallo en docker compose up. Revisa: make logs"

# ------------------------------------------------------- 4: salud ----
say "4/4 Esperando salud y mostrando estado"
wait_url http://127.0.0.1:8000/health 180 "/health" || die "Backend no responde en /health. Revisa: make logs"
ok "/health responde"
wait_url http://127.0.0.1:8080/ 120 "frontend" || die "El frontend no responde en http://127.0.0.1:8080. Revisa: make logs"
ok "Frontend responde"
if [ "$GROQ_OK" = 1 ]; then
  wait_url http://127.0.0.1:8000/ready 120 "/ready" || die "Backend no está ready (¿ingesta/PG?). Revisa: make logs"
  ok "/ready responde"
fi

echo; docker compose ps
echo
echo "  Aplicación : http://127.0.0.1:8080"
echo "  Backend    : http://127.0.0.1:8000/health  /ready"
echo "  Logs       : make logs      Parar: make stop (conserva datos/volúmenes)"
if [ "$GROQ_OK" = 1 ]; then
  echo "  ESTADO     : OPERATIVO (con generación Groq configurada)"
  exit 0
fi
echo "  ESTADO     : DEGRADADO — sin GROQ_API_KEY la generación real NO está disponible."
echo "               Configura GROQ_API_KEY en .env y ejecuta: docker compose up -d"
exit 2
