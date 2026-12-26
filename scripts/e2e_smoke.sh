#!/usr/bin/env bash
# E2E determinista: stack Docker real (Nginx -> backend -> PG) con
# LLM_PROVIDER=fake. Sin red externa, sin claves, sin coste.
# Uso: ./scripts/e2e_smoke.sh   (restaura el backend al terminar)
set -u
set -o pipefail

cd "$(git rev-parse --show-toplevel 2>/dev/null || echo .)"

cleanup() {
  docker compose up -d backend >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "==> Levantando backend con LLM_PROVIDER=fake (ingesta ya aplicada)"
LLM_PROVIDER=fake docker compose up -d backend frontend >/dev/null 2>&1 || {
  echo "ERROR: no se pudo levantar el stack" >&2; exit 1; }

for i in $(seq 1 30); do
  curl -fsS -m 3 http://127.0.0.1:8000/health >/dev/null 2>&1 && break
  sleep 2
done
curl -fsS -m 3 http://127.0.0.1:8000/health >/dev/null || { echo "ERROR: /health no responde" >&2; exit 1; }
curl -fsS -m 5 http://127.0.0.1:8080/ >/dev/null || { echo "ERROR: frontend no responde" >&2; exit 1; }

echo "==> POST /api/v1/chat a través de Nginx"
RESPONSE="$(curl -fsS -m 30 -X POST http://127.0.0.1:8080/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"¿Qué hace malloc en C?"}')" || { echo "ERROR: chat falló" >&2; exit 1; }

echo "$RESPONSE" | python3 -c "
import json, sys
payload = json.load(sys.stdin)
assert payload.get('answer'), payload
assert 'determinista' in payload['answer'], payload['answer']
assert payload.get('sources'), 'sin fuentes'
print('answer:', payload['answer'][:120])
print('sources:', len(payload['sources']), 'citations:', len(payload.get('citations') or []))
"
echo "E2E determinista OK"
