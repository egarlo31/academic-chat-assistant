"""Regresiones del validador de citas: nunca debe alterar código C.

Cada caso produce un fallo sin la segmentación por código y la detección
de contexto (un `[n]` global borraba `a[10]` y aceptaba índices como citas).
"""

from app.application.chat_service import Citation, validate_citations


def _citations(*ns: int) -> list[Citation]:
    return [
        Citation(n=n, chunk_id=f"c{n}", title=f"T{n}", url=f"https://example.com/{n}", score=0.9)
        for n in ns
    ]


def test_preserva_indices_en_codigo_inline_y_bloques():
    answer = (
        "Usa `a[10]` y luego:\n\n```c\nreturn a[0];\nint m[1][2];\n```\n"
        "char buffer[256]; según la guía [1]."
    )
    cleaned, used = validate_citations(answer, _citations(1))
    assert "`a[10]`" in cleaned
    assert "return a[0];" in cleaned
    assert "int m[1][2];" in cleaned
    assert "char buffer[256];" in cleaned  # pegado a identificador: no es cita
    assert [c.n for c in used] == [1]


def test_preserva_arrays_y_multidimensionales_en_prosa():
    answer = "Declara int values [5]; asigna argv[1] y lee matrix[1][2] sin miedo."
    cleaned, used = validate_citations(answer, _citations(1, 2))
    assert cleaned == answer
    assert used == []


def test_citas_validas_y_consecutivas_se_conservan():
    cleaned, used = validate_citations("Primero [1] y segundo [2][1].", _citations(1, 2))
    assert cleaned == "Primero [1] y segundo [2][1]."
    assert [c.n for c in used] == [1, 2]


def test_citas_inventadas_en_prosa_se_eliminan():
    cleaned, used = validate_citations("Esto no existe [99] en el corpus.", _citations(1))
    assert "[99]" not in cleaned
    assert used == []


def test_cita_al_inicio_y_tras_dos_puntos():
    cleaned, used = validate_citations("[1] dice: malloc reserva memoria [1].", _citations(1))
    assert cleaned.startswith("[1] dice:")
    assert [c.n for c in used] == [1]


def test_sin_citas_no_registra_fuentes():
    cleaned, used = validate_citations("Respuesta sin referencias.", _citations(1, 2))
    assert cleaned == "Respuesta sin referencias."
    assert used == []
