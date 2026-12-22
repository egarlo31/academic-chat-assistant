"""Diagnóstico de código C con herramientas del sistema (GCC/Clang)."""

from app.diagnostics.cdiag import (
    Diagnostic,
    DiagnosticsResult,
    diagnose_c,
)

__all__ = ["Diagnostic", "DiagnosticsResult", "diagnose_c"]
