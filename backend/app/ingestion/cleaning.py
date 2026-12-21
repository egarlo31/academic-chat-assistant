"""Limpieza reproducible de boilerplate HTML.

No modifica el archivo original: transforma el contenido en memoria antes de la
fragmentación. Se eliminan menús, cabeceras, pies, índices, avisos de copyright
y licencias del manual; se conserva el contenido técnico y los bloques de código.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

CLEANING_VERSION = "html-v2"

REMOVED_TAGS = (
    "script",
    "style",
    "nav",
    "header",
    "footer",
    "aside",
    "form",
    "noscript",
    "svg",
    "iframe",
)
REMOVED_ROLES = {"navigation", "banner", "contentinfo", "complementary", "search"}
BOILERPLATE_ATTRIBUTE = re.compile(
    r"(?:^|[-_\s])(nav|navbar|menu|sidebar|breadcrumb|footer|header|banner|"
    r"copyright|license|licence|toc|index)(?:$|[-_\s])",
    re.IGNORECASE,
)
INLINE_NAVIGATION = re.compile(
    r"(Next|Previous|Up):[^\n]*?\[Contents\]\[Index\]", re.IGNORECASE
)
CONTENTS_MARKER = re.compile(r"\[Contents\]\[Index\]", re.IGNORECASE)


def cleaning_configuration(enabled: bool) -> str:
    """Identificador estable para el manifiesto del índice."""

    return CLEANING_VERSION if enabled else "none"


def clean_html_soup(html: str) -> BeautifulSoup:
    """Devuelve el HTML sin nodos de navegación/licencia identificables.

    Usa el parser ``lxml`` para que la extracción de texto sea comparable con la
    del loader original de la línea base.
    """

    soup = BeautifulSoup(html, "lxml")
    for tag_name in REMOVED_TAGS:
        for element in soup.find_all(tag_name):
            element.decompose()

    for element in list(soup.find_all(True)):
        if getattr(element, "decomposed", False):
            continue
        role = str(element.get("role") or "").lower()
        if role in REMOVED_ROLES:
            element.decompose()
            continue
        attributes = " ".join(element.get("class") or []) + " " + str(element.get("id") or "")
        if attributes.strip() and BOILERPLATE_ATTRIBUTE.search(attributes):
            element.decompose()

    return soup


def soup_to_text(soup: BeautifulSoup) -> str:
    """Texto del contenido principal con la misma extracción que la línea base.

    ``get_text("")`` evita insertar separadores entre elementos inline, que
    romperían la correspondencia con las citas de evidencia. Solo se eliminan
    las líneas de navegación inline del manual.
    """

    root = soup.find("main") or soup.find("article") or soup.body or soup
    text_value = root.get_text("")
    text_value = INLINE_NAVIGATION.sub(" ", text_value)
    text_value = CONTENTS_MARKER.sub(" ", text_value)
    return text_value.strip()


def clean_html_text(html: str) -> str:
    return soup_to_text(clean_html_soup(html))
