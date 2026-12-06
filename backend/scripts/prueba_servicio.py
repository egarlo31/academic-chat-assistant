import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.rag.retriever import PostgresRetriever


async def verificar_recuperacion() -> None:
    retriever = PostgresRetriever()
    try:
        resultados = await retriever.retrieve("¿Qué es un puntero en C?", limit=3)
        print(f"Fragmentos recuperados: {len(resultados)}")
        for idx, chunk in enumerate(resultados, start=1):
            print(
                f"[{idx}] score={chunk.score} | title={chunk.title} | source={chunk.source_url}"
            )
    finally:
        await retriever.close()


def main() -> None:
    if sys.platform == "win32":
        asyncio.run(verificar_recuperacion(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(verificar_recuperacion())


if __name__ == "__main__":
    main()