"""Servidor HTTP mínimo del servicio aislado de diagnóstico C (stdlib)."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from app.diagnostics.cdiag import MAX_SOURCE_BYTES, diagnose_c


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - firma stdlib
        return

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - stdlib
        if self.path == "/health":
            self._json(200, {"status": "ok"})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802 - stdlib
        if self.path != "/diagnose":
            self._json(404, {"error": "not found"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_SOURCE_BYTES * 4:
            self._json(413, {"error": "payload too large"})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            source = str(payload["source_code"])
        except Exception:
            self._json(400, {"error": "invalid json or missing source_code"})
            return
        result = diagnose_c(source)
        self._json(
            200,
            {
                "ok": result.ok,
                "compiler": result.compiler,
                "error": result.error,
                "diagnostics": [
                    {
                        "severity": d.severity,
                        "message": d.message,
                        "line": d.line,
                        "column": d.column,
                    }
                    for d in result.diagnostics
                ],
            },
        )


def main() -> None:
    HTTPServer(("0.0.0.0", 8090), Handler).serve_forever()


if __name__ == "__main__":
    main()
