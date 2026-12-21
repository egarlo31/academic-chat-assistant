"""Derivación de ``relevant_chunk_ids`` a partir de spans de evidencia.

La evidencia se anota sobre el texto del documento, no sobre una configuración
de chunking concreta. Para cada configuración se vuelve a fragmentar el
documento y se marcan los chunks que solapan el span. Así se pueden comparar
estrategias de chunking sin favorecer a ninguna.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.ingestion.chunking import build_chunk_drafts, chunk_id_for
from app.ingestion.loader import load_document
from app.ingestion.manifest import resolve_document_path
from app.ingestion.models import CorpusManifest
from evaluation.schema import EvidenceSpan


class EvidenceError(ValueError):
    """Un span no puede localizarse en el documento."""


@dataclass(frozen=True)
class DerivedEvidence:
    document_id: str
    chunk_ids: list[str]
    matched_spans: int


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Normaliza espacios y mayúsculas conservando el índice original."""

    chars: list[str] = []
    index_map: list[int] = []
    previous_space = False
    for index, char in enumerate(text):
        if char.isspace():
            if previous_space:
                continue
            chars.append(" ")
            index_map.append(index)
            previous_space = True
        else:
            chars.append(char.lower())
            index_map.append(index)
            previous_space = False
    return "".join(chars), index_map


def locate_span(segment_text: str, quote: str) -> Optional[tuple[int, int]]:
    """Devuelve el rango [inicio, fin) del span en el texto original."""

    direct = segment_text.find(quote)
    if direct >= 0:
        return direct, direct + len(quote)

    normalized_text, index_map = _normalize_with_map(segment_text)
    normalized_quote, _ = _normalize_with_map(quote)
    position = normalized_text.find(normalized_quote)
    if position < 0:
        return None
    start = index_map[position]
    end = index_map[position + len(normalized_quote) - 1] + 1
    return start, end


def locate_partial_span(
    segment_text: str, quote: str, *, minimum_length: int = 40
) -> Optional[tuple[int, int]]:
    """Fallback cuando una cita cruza límites de bloque.

    Busca el mayor fragmento común entre segmento y cita. Solo se acepta si es
    suficientemente largo (≥40 caracteres) para no marcar coincidencias
    triviales. Se documenta como heurística del instrumento de evaluación.
    """

    direct = locate_span(segment_text, quote)
    if direct is not None:
        return direct
    matcher = difflib.SequenceMatcher(None, segment_text, quote, autojunk=False)
    match = matcher.find_longest_match(0, len(segment_text), 0, len(quote))
    if match.size < minimum_length:
        return None
    return match.a, match.a + match.size


def derive_relevant_chunk_ids(
    *,
    corpus_manifest: CorpusManifest,
    data_dir: Path,
    spans: list[EvidenceSpan],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    section_aware: bool = False,
    clean_boilerplate: bool = False,
) -> dict[str, list[str]]:
    """Documento → IDs de chunk que solapan cada span de evidencia."""

    entries = {entry.document_id: entry for entry in corpus_manifest.active_documents()}
    by_document: dict[str, list[EvidenceSpan]] = {}
    for span in spans:
        by_document.setdefault(span.document_id, []).append(span)

    result: dict[str, list[str]] = {}
    for document_id, document_spans in by_document.items():
        entry = entries.get(document_id)
        if entry is None:
            raise EvidenceError(f"Documento no activo en el corpus: {document_id}")
        loaded = load_document(
            resolve_document_path(entry, data_dir),
            section_aware=section_aware,
            clean_boilerplate=clean_boilerplate,
        )
        drafts = build_chunk_drafts(loaded, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        matched: set[str] = set()
        for span in document_spans:
            found = False
            for segment_index, segment in enumerate(loaded.segments):
                located = locate_partial_span(segment.text, span.quote)
                if located is None:
                    continue
                start, end = located
                for draft in drafts:
                    if draft.segment_index != segment_index:
                        continue
                    draft_start = draft.start_offset
                    draft_end = draft.end_offset
                    if draft_start is None or draft_end is None:
                        continue
                    if draft_start < end and draft_end > start:
                        matched.add(chunk_id_for(document_id, draft.chunk_index))
                        found = True
            if not found:
                raise EvidenceError(
                    f"No se pudo localizar el span de {document_id}: {span.quote[:80]!r}"
                )
        result[document_id] = sorted(matched)
    return result
