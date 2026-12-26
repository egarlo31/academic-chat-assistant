#!/usr/bin/env python3
"""Configuración segura de ``.env`` para Academic Chat Assistant.

- Si ``.env`` no existe, se crea a partir de ``.env.example`` (con copia
  atómica y permisos 0600) y nunca se sobrescriben valores existentes.
- Los valores placeholder de la plantilla se tratan como AUSENTES: se
  solicitan con ``getpass`` (sin eco en terminal) y nunca se imprimen
  ni se registran.
- ``GROQ_API_KEY`` puede omitirse (Enter vacío): el sistema arranca en
  modo degradado y ``make run`` lo reporta explícitamente.
- ``POSTGRES_PASSWORD`` es obligatoria.
- En entornos no interactivos sin datos por stdin se aborta con código 2
  en lugar de inventar credenciales. Para pruebas automatizadas se
  pueden pasar ``ACA_GROQ_API_KEY`` / ``ACA_POSTGRES_PASSWORD`` por el
  entorno del proceso (nunca se escriben en logs).

Salida por stdout (sin secretos): ``GROQ_CONFIGURED=yes|no``.
"""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
EXAMPLE_PATH = ROOT / ".env.example"
PLACEHOLDERS = {"", "tu_api_key_aqui", "cambia-esta-clave", "contraseña", "tu-clave", "change-me"}


def _parse(text: str) -> tuple[list[str], dict[str, str]]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        value = value.strip().strip("'\"")
        values[key.strip()] = value
    return text.splitlines(), values


def _quote(value: str) -> str:
    if any(c in value for c in " \t#\"'"):
        return "'" + value.replace("'", "'\\''") + "'"
    return value


def _write(lines: list[str], updates: dict[str, str]) -> None:
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.partition("=")[0].strip()
            if key in updates:
                out.append(f"{key}={_quote(updates[key])}")
                seen.add(key)
                continue
        out.append(line)
    for key, value in updates.items():
        if key not in seen:
            out.append(f"{key}={_quote(value)}")
    tmp = ENV_PATH.with_suffix(".env.tmp")
    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(ENV_PATH)
    ENV_PATH.chmod(0o600)


def _read_secret(prompt: str) -> str:
    """Lee un secreto sin eco si hay TTY; por stdin si no (pruebas)."""
    if sys.stdin.isatty():
        return getpass.getpass(prompt, stream=sys.stderr)
    print(prompt, end="", file=sys.stderr, flush=True)
    line = sys.stdin.readline()
    if line == "":
        raise EOFError("stdin cerrado sin datos")
    return line.rstrip("\r\n")


def _prompt(label: str, *, allow_skip: bool) -> str:
    hint = " (Enter para omitir)" if allow_skip else ""
    for _attempt in range(2):
        first = _read_secret(f"{label}{hint}: ")
        if allow_skip and not first.strip():
            return ""
        second = _read_secret(f"Confirmar {label}: ")
        if first == second:
            return first
        print("Las entradas no coinciden; inténtalo de nuevo.", file=sys.stderr)
    raise ValueError(f"No se pudo confirmar {label}")


def main(argv: list[str] | None = None) -> int:
    check_only = "--check" in (argv or [])
    if not ENV_PATH.exists():
        ENV_PATH.write_text(EXAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")
        ENV_PATH.chmod(0o600)
        print("Creado .env a partir de .env.example", file=sys.stderr)

    raw_text = ENV_PATH.read_text(encoding="utf-8")
    _lines, values = _parse(raw_text)
    # Marca escrita tras configurar la contraseña (valida también si el
    # usuario aceptó explícitamente el valor de la plantilla porque la BD
    # ya existente se creó con él): evita repreguntar en cada ejecución.
    pg_marker = "ACA_POSTGRES_PASSWORD_CONFIGURED=1" in raw_text
    updates: dict[str, str] = {}

    # --- Groq (opcional: sin clave el sistema queda degradado) ---
    groq = os.environ.get("ACA_GROQ_API_KEY") or values.get("GROQ_API_KEY", "")
    groq_configured = groq.strip() not in PLACEHOLDERS
    if not groq_configured and not check_only:
        env_groq = os.environ.get("ACA_GROQ_API_KEY")
        if env_groq:
            groq, groq_configured = env_groq, True
        else:
            try:
                entered = _prompt("GROQ_API_KEY", allow_skip=True)
            except (EOFError, ValueError) as exc:
                print(f"Sin entrada interactiva para GROQ_API_KEY ({exc}); "
                      "se continúa en modo degradado.", file=sys.stderr)
                entered = ""
            if entered.strip():
                groq, groq_configured = entered.strip(), True
            else:
                groq = ""
    if check_only:
        groq_configured = groq.strip() not in PLACEHOLDERS
    updates["GROQ_API_KEY"] = groq if groq_configured else ""

    # --- PostgreSQL (obligatoria) ---
    pg = os.environ.get("ACA_POSTGRES_PASSWORD") or values.get("POSTGRES_PASSWORD", "")
    if pg.strip() in PLACEHOLDERS and pg_marker and not os.environ.get("ACA_POSTGRES_PASSWORD"):
        print("AVISO: POSTGRES_PASSWORD coincide con el valor de ejemplo de "
              ".env.example (aceptado en una configuración previa); cámbiala solo "
              "sabiendo que no altera una BD ya creada.", file=sys.stderr)
    elif pg.strip() in PLACEHOLDERS:
        if check_only:
            print("ERROR: POSTGRES_PASSWORD ausente o con valor de plantilla en .env. "
                  "Ejecuta 'make run' en una terminal interactiva para configurarla.",
                  file=sys.stderr)
            print("GROQ_CONFIGURED=" + ("yes" if groq_configured else "no"))
            return 2
        if os.environ.get("ACA_POSTGRES_PASSWORD"):
            pg = os.environ["ACA_POSTGRES_PASSWORD"]
        else:
            try:
                entered = _prompt("POSTGRES_PASSWORD", allow_skip=False)
            except (EOFError, ValueError) as exc:
                print(f"ERROR: POSTGRES_PASSWORD es obligatoria y no se pudo leer ({exc}). "
                      "Edita .env manualmente o ejecuta 'make run' en terminal interactiva.",
                      file=sys.stderr)
                print("GROQ_CONFIGURED=" + ("yes" if groq_configured else "no"))
                return 2
            pg = entered
        if not pg.strip():
            print("ERROR: POSTGRES_PASSWORD vacía.", file=sys.stderr)
            print("GROQ_CONFIGURED=" + ("yes" if groq_configured else "no"))
            return 2
        if pg.strip() in PLACEHOLDERS:
            # El usuario la ha introducido explícitamente (p. ej. la BD ya
            # existente se creó con el valor de la plantilla): se acepta con
            # aviso. Ojo: cambiarla después NO cambia la contraseña del
            # volumen PostgreSQL ya creado.
            print("AVISO: POSTGRES_PASSWORD coincide con el valor de ejemplo de "
                  ".env.example; acéptala solo para una BD local ya creada con ella.",
                  file=sys.stderr)
    updates["POSTGRES_PASSWORD"] = pg

    if not check_only:
        _write(_lines, updates)
        if not pg_marker:
            with ENV_PATH.open("a", encoding="utf-8") as fh:
                fh.write("# ACA_POSTGRES_PASSWORD_CONFIGURED=1\n")

    if not groq_configured:
        print("AVISO: GROQ_API_KEY no configurada: la generación real NO estará "
              "disponible (modo degradado). Configúrala en .env y ejecuta 'make restart'.",
              file=sys.stderr)
    print("GROQ_CONFIGURED=" + ("yes" if groq_configured else "no"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
