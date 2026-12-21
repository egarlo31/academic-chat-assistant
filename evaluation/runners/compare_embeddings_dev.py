"""Comparación dev-only: proveedor histórico Ollama vs Hugging Face ONNX.

Mismo corpus, chunking y colección física por proveedor (distinto espacio
vectorial, distinta colección: ``tutor_c`` vs ``tutor_c_hf_v15``), mismo
dataset **dev** y misma fusión RRF(10) congelada. NO usa held-out.

    POSTGRES_PASSWORD=... uv run python evaluation/runners/compare_embeddings_dev.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

ROOT_DIR = Path(__file__).resolve().parents[2]
for entry in (ROOT_DIR, ROOT_DIR / "backend"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from sqlalchemy import create_engine, text  # noqa: E402

from app.ingestion.manifest import load_manifest  # noqa: E402
from app.rag.retriever import PostgresRetriever  # noqa: E402
from evaluation.dataset.evidence import derive_relevant_chunk_ids  # noqa: E402
from evaluation.dataset.loader import load_cases  # noqa: E402
from evaluation.retrieval.bm25 import BM25Index  # noqa: E402
from evaluation.retrieval.fusion import reciprocal_rank_fusion  # noqa: E402
from evaluation.runners.candidate_recall import hit_at, mean, rank_of_first, recall_at  # noqa: E402

POOL = 50
K_VALUES = (1, 3, 5, 10, 50)
DATASET = ROOT_DIR / "evaluation" / "datasets" / "dev.jsonl"
MANIFEST = ROOT_DIR / "data" / "manifests" / "corpus.demo.json"
DATA_DIR = ROOT_DIR / "data"
OUTPUT = ROOT_DIR / "reports" / "experiments" / "embeddings_provider_dev"

CONFIGS = [
    {"name": "ollama_nomic", "provider": "ollama", "collection": "tutor_c"},
    {"name": "hf_nomic_v15_onnx", "provider": "huggingface", "collection": "tutor_c_hf_v15"},
]


def _urls() -> tuple[str, str]:
    password = quote_plus(os.environ.get("POSTGRES_PASSWORD", "cambia-esta-clave"))
    user = os.environ.get("POSTGRES_USER", "postgres")
    db = os.environ.get("POSTGRES_DB", "rag_db")
    sync = f"postgresql+psycopg://{user}:{password}@127.0.0.1:5432/{db}"
    return sync, sync.replace("postgresql+psycopg://", "postgresql+psycopg_async://")


def load_chunk_texts(engine, collection: str) -> dict[str, str]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT e.cmetadata->>'chunk_id', e.document FROM langchain_pg_embedding e "
                "JOIN langchain_pg_collection c ON e.collection_id = c.uuid WHERE c.name = :c"
            ),
            {"c": collection},
        ).all()
    return {row[0]: row[1] for row in rows}


async def evaluate_config(cfg: dict, cases, corpus, sync_url: str, async_url: str) -> dict:
    engine = create_engine(sync_url, future=True)
    texts = load_chunk_texts(engine, cfg["collection"])
    if not texts:
        raise RuntimeError(f"Colección vacía o inexistente: {cfg['collection']}")
    bm25 = BM25Index(texts)
    retriever = PostgresRetriever(
        connection_string=async_url, collection_name=cfg["collection"], provider=cfg["provider"]
    )
    dense_records, rrf_records = [], []
    dense_lat, rrf_lat = [], []
    try:
        for case in cases:
            relevant = {
                cid
                for ids in derive_relevant_chunk_ids(
                    corpus_manifest=corpus, data_dir=DATA_DIR, spans=case.evidence_spans
                ).values()
                for cid in ids
            }
            t0 = time.perf_counter()
            dense = await retriever.retrieve(case.query, limit=POOL)
            dense_ms = (time.perf_counter() - t0) * 1000
            dense_ids = [c.chunk_id for c in dense if c.chunk_id]
            sparse_ids = [h.document_id for h in bm25.search(case.query, k=POOL)]
            rrf_ids = [cid for cid, _ in reciprocal_rank_fusion([dense_ids, sparse_ids], k=10)[:POOL]]
            for ranking, bucket, lat in (
                (dense_ids, dense_records, dense_lat),
                (rrf_ids, rrf_records, rrf_lat),
            ):
                first = rank_of_first(ranking, relevant)
                bucket.append(
                    {
                        "recall@5": recall_at(ranking, relevant, 5),
                        "hit@3": hit_at(ranking, relevant, 3),
                        "mrr": (1 / first) if first else 0.0,
                    }
                )
                lat.append(dense_ms)
    finally:
        await retriever.close()

    def summarize(records: list[dict]) -> dict:
        return {
            "n": len(records),
            "hit@3": mean([r["hit@3"] for r in records]),
            "recall@5": mean([r["recall@5"] for r in records]),
            "mrr": mean([r["mrr"] for r in records]),
        }

    def p95(values: list[float]) -> float:
        ordered = sorted(values)
        index = min(len(ordered) - 1, int(0.95 * len(ordered)))
        return round(ordered[index], 1) if ordered else None

    return {
        **cfg,
        "chunks": len(texts),
        "dense": summarize(dense_records),
        "rrf10": summarize(rrf_records),
        "dense_p95_ms": p95(dense_lat),
    }


async def main() -> int:
    cases = [c for c in load_cases(DATASET) if c.answerability == "answerable"]
    corpus = load_manifest(MANIFEST)
    sync_url, async_url = _urls()
    results = []
    for cfg in CONFIGS:
        print(f"Evaluando {cfg['name']} ({cfg['collection']})…", flush=True)
        results.append(await evaluate_config(cfg, cases, corpus, sync_url, async_url))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    payload = {"dataset": "dev", "n_answerable": len(cases), "configs": results,
               "note": "Held-out no utilizado; RRF(10) y chunking (1000/200) constantes."}
    (OUTPUT / "results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    lines = [
        "# Comparación de proveedores de embeddings (dev)",
        "",
        f"Casos dev respondibles: {len(cases)}. Mismo corpus/chunking y RRF(10); held-out no usado.",
        "",
        "| Configuración | Colección | Modo | Hit@3 | Recall@5 | MRR | p95 dense (ms) |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for r in results:
        for mode in ("dense", "rrf10"):
            m = r[mode]
            lines.append(
                f"| {r['name']} | {r['collection']} | {mode} | {m['hit@3']} | {m['recall@5']} | {m['mrr']} | {r['dense_p95_ms']} |"
            )
        lines.append("")
    lines.append("Resultados históricos previos (Ollama) en docs/evaluation/; no atribuirlos al proveedor HF.")
    (OUTPUT / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
