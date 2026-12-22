"""Comprobación de sintaxis C con GCC/Clang en un proceso aislado y efímero.

Seguridad: sin shell, argumentos fijos, directorio temporal privado,
sin variables de entorno del proceso llamante (solo PATH mínimo), sin
red (el compilador no la usa para `-fsyntax-only`), timeout duro y
límites de tamaño de entrada y salida. Nunca ejecuta el código analizado.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

MAX_SOURCE_BYTES = 16_384
MAX_OUTPUT_CHARS = 8_000
DEFAULT_TIMEOUT_SECONDS = 5.0
_LINE_RE = re.compile(r"^(?P<file>.+?):(?P<line>\d+):(?:(?P<col>\d+):)?\s*(?P<severity>error|warning|note):\s*(?P<message>.+)$")


@dataclass(frozen=True)
class Diagnostic:
    severity: str
    message: str
    line: int | None = None
    column: int | None = None


@dataclass(frozen=True)
class DiagnosticsResult:
    ok: bool
    compiler: str
    diagnostics: list[Diagnostic] = field(default_factory=list)
    timed_out: bool = False
    error: str | None = None


def _find_compiler(preferred: str | None = None) -> str | None:
    for candidate in (preferred, "gcc", "clang", "cc"):
        if candidate and shutil.which(candidate):
            return candidate
    return None


def parse_diagnostics(output: str, *, source_name: str) -> list[Diagnostic]:
    parsed: list[Diagnostic] = []
    for raw in output.splitlines():
        match = _LINE_RE.match(raw.strip())
        if not match or Path(match.group("file")).name != source_name:
            continue
        parsed.append(
            Diagnostic(
                severity=match.group("severity"),
                message=match.group("message").strip()[:300],
                line=int(match.group("line")),
                column=int(match.group("col")) if match.group("col") else None,
            )
        )
    return parsed


def diagnose_c(
    source: str,
    *,
    compiler: str | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    std: str = "c11",
) -> DiagnosticsResult:
    """Analiza `source` con `-fsyntax-only`; no ejecuta nada del código."""
    chosen = _find_compiler(compiler)
    if chosen is None:
        return DiagnosticsResult(
            ok=False, compiler="", error="No hay compilador C disponible (gcc/clang/cc)."
        )
    encoded = source.encode("utf-8", errors="ignore")
    if len(encoded) > MAX_SOURCE_BYTES:
        return DiagnosticsResult(
            ok=False,
            compiler=chosen,
            error=f"Código demasiado grande (máx. {MAX_SOURCE_BYTES} bytes).",
        )
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C"}
    with tempfile.TemporaryDirectory(prefix="cdiag-") as tmp:
        target = Path(tmp) / "snippet.c"
        target.write_bytes(encoded)
        try:
            proc = subprocess.run(
                [chosen, f"-std={std}", "-Wall", "-Wextra", "-fsyntax-only", str(target)],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=env,
                cwd=tmp,
                shell=False,
            )
            output = (proc.stderr or proc.stdout or "")[:MAX_OUTPUT_CHARS]
            diagnostics = parse_diagnostics(output, source_name="snippet.c")
            return DiagnosticsResult(
                ok=proc.returncode == 0, compiler=chosen, diagnostics=diagnostics
            )
        except subprocess.TimeoutExpired:
            return DiagnosticsResult(
                ok=False, compiler=chosen, timed_out=True, error="Timeout del análisis."
            )
        except OSError as exc:
            return DiagnosticsResult(ok=False, compiler=chosen, error=f"Fallo al ejecutar el compilador: {exc.__class__.__name__}")
