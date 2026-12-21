"""Fragmentación determinista de documentos.

La configuración por defecto reproduce la línea base (1000 caracteres, 200 de
solapamiento, ``RecursiveCharacterTextSplitter``). No se optimiza aquí.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ingestion.hashing import sha256_text
from app.ingestion.loader import LoadedDocument

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_CHUNK_OVERLAP = 200
CHUNKING_ALGORITHM_VERSION = "1"


def chunking_configuration(
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    section_aware: bool = False,
    cleaning: str = "none",
) -> str:
    """Identificador estable de la configuración de indexación.

    La configuración de la línea base no cambia. Los modos de secciones y
    limpieza se añaden como sufijos para que cada índice sea distinguible.
    """

    base = (
        f"recursive-character|size={chunk_size}|overlap={chunk_overlap}"
        f"|version={CHUNKING_ALGORITHM_VERSION}"
    )
    if section_aware:
        base += "|sections=html-v1"
    if cleaning != "none":
        base += f"|clean={cleaning}"
    return base


@dataclass(frozen=True)
class ChunkDraft:
    """Fragmento antes de asociarle identidad de documento."""

    text: str
    chunk_index: int
    segment_index: int
    page: Optional[int]
    section: Optional[str]
    start_offset: Optional[int]
    end_offset: Optional[int]
    content_hash: str


def _locate(text: str, fragment: str, cursor: int) -> tuple[Optional[int], Optional[int]]:
    """Localiza un fragmento desde ``cursor`` sin inventar offsets si no aparece."""

    start = text.find(fragment, cursor)
    if start < 0:
        return None, None
    return start, start + len(fragment)


def build_chunk_drafts(
    document: LoadedDocument,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[ChunkDraft]:
    """Divide cada segmento y asigna índices globales dentro del documento."""

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    drafts: list[ChunkDraft] = []
    for segment_index, segment in enumerate(document.segments):
        cursor = 0
        for fragment in splitter.split_text(segment.text):
            if not fragment.strip():
                continue
            start, end = _locate(segment.text, fragment, cursor)
            if start is not None:
                cursor = start
            drafts.append(
                ChunkDraft(
                    text=fragment,
                    chunk_index=len(drafts),
                    segment_index=segment_index,
                    page=segment.page,
                    section=segment.section,
                    start_offset=start,
                    end_offset=end,
                    content_hash=sha256_text(fragment),
                )
            )
    return drafts


def chunk_id_for(document_id: str, chunk_index: int) -> str:
    """ID estable y legible: el índice dentro de la versión del documento."""

    return f"{document_id}:c{chunk_index:04d}"
