import hashlib
import logging
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv
from langchain_community.document_loaders import (
    BSHTMLLoader,
    DirectoryLoader,
    PyPDFLoader,
)
from langchain_ollama import OllamaEmbeddings
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.engine import URL

logger = logging.getLogger(__name__)
DEFAULT_DATA_DIR = BACKEND_DIR / "data"


def build_connection_string() -> str:
    password = os.getenv("POSTGRES_PASSWORD")
    if not password:
        raise ValueError("Falta la variable de entorno obligatoria POSTGRES_PASSWORD.")

    return URL.create(
        drivername="postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "postgres"),
        password=password,
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "rag_db"),
    ).render_as_string(hide_password=False)


def make_chunk_id(source: str, page: object, index: int, text: str) -> str:
    raw = f"{source}|{page}|{index}|{text}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def run_ingestion(data_dir: str | Path = DEFAULT_DATA_DIR) -> None:
    collection_name = os.getenv("PG_VECTOR_COLLECTION", "tutor_c")
    ollama_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    embedding_model = os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text")
    connection_string = build_connection_string()
    target_dir = str(data_dir)

    logger.info("1. Escaneando documentos PDF y HTML en %s ...", target_dir)
    pdf_loader = DirectoryLoader(target_dir, glob="**/*.pdf", loader_cls=PyPDFLoader)
    html_loader = DirectoryLoader(target_dir, glob="**/*.html", loader_cls=BSHTMLLoader)

    documentos = pdf_loader.load() + html_loader.load()
    if not documentos:
        logger.warning("No se encontraron documentos en %s.", target_dir)
        return
    logger.info("Total de páginas/documentos cargados: %d", len(documentos))

    logger.info("2. Aplicando chunking recursivo (size=1000, overlap=200)...")
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = text_splitter.split_documents(documentos)

    ids = []
    for idx, chunk in enumerate(chunks):
        raw_source = chunk.metadata.get("source", "desconocido")
        rel_source = Path(raw_source).as_posix()
        title = chunk.metadata.get("title") or Path(raw_source).stem.replace("_", " ")
        page = chunk.metadata.get("page")

        chunk_id = make_chunk_id(rel_source, page, idx, chunk.page_content)
        ids.append(chunk_id)

        chunk.metadata.update(
            {
                "chunk_id": chunk_id,
                "title": title,
                "source": rel_source,
                "language": "c",
                "review_status": "curated",
            }
        )

    logger.info("Total de fragmentos generados: %d", len(chunks))

    logger.info("3. Conectando a Ollama (%s) y PostgreSQL...", embedding_model)
    embedder = OllamaEmbeddings(model=embedding_model, base_url=ollama_url)
    vector_store = PGVector(
        embeddings=embedder,
        collection_name=collection_name,
        connection=connection_string,
        use_jsonb=True,
    )

    logger.info("4. Insertando/actualizando fragmentos por lotes...")
    batch_size = 100
    total = len(chunks)

    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        batch_chunks = chunks[start:end]
        batch_ids = ids[start:end]

        for c in batch_chunks:
            c.page_content = c.page_content.replace("\x00", "")

        vector_store.add_documents(documents=batch_chunks, ids=batch_ids)
        logger.info("Progreso: %d / %d fragmentos guardados", end, total)

    logger.info("Ingesta completada con éxito en la colección '%s'.", collection_name)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    load_dotenv(BACKEND_DIR / ".env")
    run_ingestion()


if __name__ == "__main__":
    main()