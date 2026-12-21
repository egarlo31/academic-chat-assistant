"""Carga de documentos del corpus y extracción de segmentos.

Un documento puede producir varios segmentos (por ejemplo, una página por
elemento en un PDF). Cada segmento conserva únicamente metadatos que el loader
puede aportar de forma fiable: página y título. La sección no se inventa.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from bs4 import BeautifulSoup
from langchain_community.document_loaders import BSHTMLLoader, PyPDFLoader, TextLoader

from app.ingestion.cleaning import clean_html_soup, soup_to_text

SUPPORTED_EXTENSIONS = {
    ".pdf": "pdf",
    ".html": "html",
    ".htm": "html",
    ".txt": "text",
    ".md": "markdown",
}


class DocumentLoadError(ValueError):
    """El documento no existe, no es legible o su formato no está soportado."""


@dataclass(frozen=True)
class LoadedSegment:
    """Fragmento textual tal como lo entrega el loader original."""

    text: str
    page: Optional[int] = None
    section: Optional[str] = None
    title: Optional[str] = None


@dataclass(frozen=True)
class LoadedDocument:
    """Resultado de cargar un archivo del corpus."""

    path: Path
    file_type: str
    title: Optional[str]
    segments: list[LoadedSegment] = field(default_factory=list)

    @property
    def text_length(self) -> int:
        return sum(len(segment.text) for segment in self.segments)


def detect_file_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise DocumentLoadError(
            f"Formato no soportado {suffix!r} en {path.name}. "
            f"Extensiones válidas: {sorted(SUPPORTED_EXTENSIONS)}"
        )
    return SUPPORTED_EXTENSIONS[suffix]


def _document_to_segment(document: object) -> LoadedSegment:
    metadata = getattr(document, "metadata", {}) or {}
    page = metadata.get("page")
    return LoadedSegment(
        text=str(getattr(document, "page_content", "")),
        page=int(page) if page is not None else None,
        section=metadata.get("section") or None,
        title=metadata.get("title") or None,
    )


_HTML_BLOCK_TAGS = ["h1", "h2", "h3", "h4", "h5", "h6", "p", "pre", "li", "dt", "dd"]
_HTML_HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


def _load_html_sectioned(soup: BeautifulSoup, path: Path) -> list[LoadedSegment]:
    """Extrae HTML en segmentos por sección usando la jerarquía de encabezados.

    Solo aporta ``section`` cuando existe un encabezado real; nunca la inventa.
    """

    body = soup.body or soup
    title = soup.title.get_text(strip=True) if soup.title else None

    heading_path: list[tuple[int, str]] = []
    segments: list[LoadedSegment] = []
    buffer: list[str] = []

    def flush() -> None:
        text = "\n".join(buffer).strip()
        if text:
            section = " > ".join(item for _, item in heading_path) or None
            segments.append(LoadedSegment(text=text, section=section, title=title))
        buffer.clear()

    for element in body.find_all(_HTML_BLOCK_TAGS):
        # Evita duplicar texto de un <p> dentro de un <li>, etc.
        if element.find_parent(["p", "pre", "li", "dt", "dd"]) is not None:
            continue
        text = element.get_text(" ", strip=True)
        if not text:
            continue
        if element.name in _HTML_HEADING_TAGS:
            flush()
            level = int(element.name[1])
            heading_path = [item for item in heading_path if item[0] < level]
            heading_path.append((level, text))
        else:
            buffer.append(text)

    flush()
    if not segments:
        raise DocumentLoadError(f"El documento {path.name} no contiene texto extraíble.")
    return segments


def load_document(
    path: Path,
    *,
    section_aware: bool = False,
    clean_boilerplate: bool = False,
) -> LoadedDocument:
    """Carga un archivo soportado y devuelve sus segmentos.

    ``section_aware`` y ``clean_boilerplate`` solo aplican a HTML. Por defecto
    se mantiene el comportamiento de la línea base (un segmento por
    documento/página, sin limpieza).
    """

    if not path.exists():
        raise DocumentLoadError(f"No existe el documento: {path}")
    if not path.is_file():
        raise DocumentLoadError(f"La ruta no es un archivo: {path}")

    file_type = detect_file_type(path)

    try:
        if file_type == "pdf":
            documents = PyPDFLoader(str(path)).load()
        elif file_type == "html" and (section_aware or clean_boilerplate):
            raw = path.read_text(encoding="utf-8", errors="replace")
            soup = clean_html_soup(raw) if clean_boilerplate else BeautifulSoup(raw, "lxml")
            if section_aware:
                return LoadedDocument(
                    path=path,
                    file_type=file_type,
                    title=soup.title.get_text(strip=True) if soup.title else None,
                    segments=_load_html_sectioned(soup, path),
                )
            text_value = soup_to_text(soup)
            if not text_value.strip():
                raise DocumentLoadError(f"El documento {path.name} no contiene texto extraíble.")
            title = soup.title.get_text(strip=True) if soup.title else None
            return LoadedDocument(
                path=path,
                file_type=file_type,
                title=title,
                segments=[LoadedSegment(text=text_value, title=title)],
            )
        elif file_type == "html":
            documents = BSHTMLLoader(str(path), open_encoding="utf-8").load()
        else:
            documents = TextLoader(str(path), encoding="utf-8").load()
    except DocumentLoadError:
        raise
    except Exception as exc:  # noqa: BLE001 - se normaliza a un error de dominio
        raise DocumentLoadError(f"No se pudo leer {path.name}: {exc}") from exc

    segments = [
        segment
        for segment in (_document_to_segment(document) for document in documents)
        if segment.text.strip()
    ]
    if not segments:
        raise DocumentLoadError(f"El documento {path.name} no contiene texto extraíble.")

    title = next((segment.title for segment in segments if segment.title), None)
    return LoadedDocument(path=path, file_type=file_type, title=title, segments=segments)
