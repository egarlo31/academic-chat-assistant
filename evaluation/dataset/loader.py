"""Carga y guardado del dataset en JSONL."""

from __future__ import annotations

import json
from pathlib import Path

from evaluation.schema import EvaluationCase


class DatasetError(ValueError):
    """El dataset no existe o no puede interpretarse."""


def load_cases(path: Path) -> list[EvaluationCase]:
    if not path.exists():
        raise DatasetError(f"No existe el dataset: {path}")
    cases: list[EvaluationCase] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise DatasetError(f"{path}:{line_number}: JSON inválido: {exc}") from exc
        try:
            cases.append(EvaluationCase.model_validate(payload))
        except Exception as exc:  # noqa: BLE001 - se añade contexto de línea
            raise DatasetError(f"{path}:{line_number}: caso inválido: {exc}") from exc
    return cases


def save_cases(cases: list[EvaluationCase], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps(case.model_dump(mode="json"), ensure_ascii=False) for case in cases
    ]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def load_split(directory: Path, split: str) -> list[EvaluationCase]:
    return load_cases(directory / f"{split}.jsonl")
