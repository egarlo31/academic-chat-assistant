import logging
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from langchain_community.document_loaders import BSHTMLLoader, DirectoryLoader, PyPDFLoader
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config.settings import (
    OLLAMA_BASE_URL,
    OLLAMA_EMBEDDING_MODEL,
    PG_VECTOR_COLLECTION,
    get_database_url_sync,
)

logger = logging.getLogger(__name__)
DEFAULT_DATA_DIR = BACKEND_DIR.parent / "data"


def load_documents(data_dir: Path) -> List[Document]:
    if not data_dir.exists():
        logger.warning("El directorio de datos no existe: %s", data_dir)
        return []

    pdf_loader = DirectoryLoader(
        str(data_dir),
        glob="**/*.pdf",
        loader_cls=PyPDFLoader,
        show_progress=False,
    )
    html_loader = DirectoryLoader(
        str(data_dir),
        glob="**/*.html",
        loader_cls=BSHTMLLoader,
        loader_kwargs={"open_encoding": "utf-8"},
        show_progress=False,
    )
    return pdf_loader.load() + html_loader.load()


def normalize_chunks_metadata(chunks: List[Document], target_dir: Path) -> List[Document]:
    base_dir = target_dir.resolve()
    contadores: Dict[Tuple[str, int], int] = {}

    for chunk in chunks:
        raw_source = str(chunk.metadata.get("source", "")).strip()
        if raw_source:
            try:
                rel_source = Path(raw_source).resolve().relative_to(base_dir).as_posix()
            except ValueError:
                rel_source = Path(raw_source).name
        else:
            rel_source = "desconocido"

        page = int(chunk.metadata.get("page", 0))
        clave = (rel_source, page)
        contadores[clave] = contadores.get(clave, 0) + 1

        raw_title = str(chunk.metadata.get("title", "")).strip()
        chunk.metadata["source"] = rel_source
        chunk.metadata["title"] = raw_title or Path(rel_source).stem
        chunk.metadata["chunk_id"] = f"{rel_source}:p{page}:c{contadores[clave]}"

    return chunks


def run_ingestion(
    data_dir: Optional[Path] = None,
    collection_name: Optional[str] = None,
) -> int:
    target_dir = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
    docs = load_documents(target_dir)
    if not docs:
        logger.info("No se encontraron documentos PDF o HTML en %s", target_dir)
        return 0

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
    )
    chunks = splitter.split_documents(docs)
    chunks = normalize_chunks_metadata(chunks, target_dir)

    embedder = OllamaEmbeddings(
        model=OLLAMA_EMBEDDING_MODEL,
        base_url=OLLAMA_BASE_URL,
    )
    vector_store = PGVector(
        embeddings=embedder,
        collection_name=collection_name or PG_VECTOR_COLLECTION,
        connection=get_database_url_sync(),
        use_jsonb=True,
    )

    batch_size = 64
    total_chunks = len(chunks)
    for inicio in range(0, total_chunks, batch_size):
        lote = chunks[inicio : inicio + batch_size]
        vector_store.add_documents(lote)
        logger.info(
            "Progreso de ingesta: %d/%d fragmentos indexados.",
            min(inicio + batch_size, total_chunks),
            total_chunks,
        )

    logger.info("Ingesta completada: %d fragmentos indexados.", total_chunks)
    return total_chunks


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run_ingestion()


if __name__ == "__main__":
    main()