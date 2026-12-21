"""Auditoría del candidate pool para E0, Hybrid RRF(10) y RRF(60).

Recupera hasta 50 candidatos y calcula Recall/Hit@1,3,5,10,20,50, MRR,
distribución del rango de la primera evidencia y el techo teórico de un
reranker ideal. No descarga ni ejecuta ningún reranker.

Uso:
    P31_POSTGRES_URL='postgresql+psycopg_async://postgres@127.0.0.1:55433/rag_test_real' \
      uv run python evaluation/runners/candidate_recall.py
"""

from __future__ import annotations

import asyncio
import json
import math
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
for entry in (ROOT_DIR, ROOT_DIR / "backend"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from sqlalchemy import create_engine, text

from app.config.settings import OLLAMA_BASE_URL, OLLAMA_EMBEDDING_MODEL
from app.ingestion.manifest import load_manifest
from app.rag.retriever import PostgresRetriever
from evaluation.dataset.evidence import derive_relevant_chunk_ids
from evaluation.dataset.loader import load_cases
from evaluation.retrieval.bm25 import BM25Index
from evaluation.retrieval.fusion import reciprocal_rank_fusion

SYNC_URL = "postgresql+psycopg://postgres@127.0.0.1:55433/rag_test_real"
ASYNC_URL = "postgresql+psycopg_async://postgres@127.0.0.1:55433/rag_test_real"
COLLECTION = "eval_baseline_demo_v1"
DATASET = ROOT_DIR / "evaluation" / "datasets" / "dev.jsonl"
CORPUS_MANIFEST = ROOT_DIR / "data" / "manifests" / "corpus.demo.json"
DATA_DIR = ROOT_DIR / "data"
OUTPUT = ROOT_DIR / "reports" / "experiments" / "phase3_1" / "candidate_recall"
K_VALUES = (1, 3, 5, 10, 20, 50)
POOL = 50


def recall_at(ranking: list[str], relevant: set[str], k: int) -> Optional[float]:
    if not relevant:
        return None
    return len(set(ranking[:k]) & relevant) / len(relevant)


def hit_at(ranking: list[str], relevant: set[str], k: int) -> Optional[float]:
    if not relevant:
        return None
    return 1.0 if set(ranking[:k]) & relevant else 0.0


def rank_of_first(ranking: list[str], relevant: set[str]) -> Optional[int]:
    return next((rank for rank, item in enumerate(ranking, start=1) if item in relevant), None)


def bucket(rank: Optional[int]) -> str:
    if rank is None:
        return "absent"
    if rank == 1:
        return "1"
    if rank <= 3:
        return "2-3"
    if rank <= 5:
        return "4-5"
    if rank <= 10:
        return "6-10"
    if rank <= 20:
        return "11-20"
    return "21-50"


def mean(values: list[Optional[float]]) -> Optional[float]:
    clean = [value for value in values if value is not None]
    return round(statistics.mean(clean), 4) if clean else None


def load_chunks(engine: Any) -> dict[str, dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """
                SELECT e.cmetadata->>'chunk_id', e.cmetadata->>'document_id',
                       e.document, e.cmetadata->>'content_hash'
                FROM langchain_pg_embedding e
                JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                WHERE c.name = :collection
                """
            ),
            {"collection": COLLECTION},
        ).all()
    return {row[0]: {"document_id": row[1], "text": row[2], "content_hash": row[3]} for row in rows}


async def run(dataset: Path = DATASET, output: Path = OUTPUT) -> int:
    cases = [case for case in load_cases(dataset) if case.answerability == "answerable"]
    corpus = load_manifest(CORPUS_MANIFEST)
    engine = create_engine(SYNC_URL, future=True)
    retriever = PostgresRetriever(
        connection_string=ASYNC_URL,
        collection_name=COLLECTION,
        ollama_base_url=OLLAMA_BASE_URL,
        embedding_model=OLLAMA_EMBEDDING_MODEL,
    )
    chunks = load_chunks(engine)
    bm25 = BM25Index({chunk_id: item["text"] for chunk_id, item in chunks.items()})

    configs = {"E0-dense": 0, "RRF10": 10, "RRF60": 60}
    records: dict[str, list[dict[str, Any]]] = {name: [] for name in configs}
    try:
        for case in cases:
            relevant = sorted(
                {
                    chunk_id
                    for ids in derive_relevant_chunk_ids(
                        corpus_manifest=corpus,
                        data_dir=DATA_DIR,
                        spans=case.evidence_spans,
                    ).values()
                    for chunk_id in ids
                }
            )
            relevant_set = set(relevant)

            started = time.perf_counter()
            dense_chunks = await retriever.retrieve(case.query, limit=POOL)
            dense_latency = (time.perf_counter() - started) * 1000
            dense_ids = [chunk.chunk_id for chunk in dense_chunks if chunk.chunk_id]

            started = time.perf_counter()
            sparse_hits = bm25.search(case.query, k=POOL)
            sparse_latency = (time.perf_counter() - started) * 1000
            sparse_ids = [hit.document_id for hit in sparse_hits]

            for name, rrf_k in configs.items():
                if rrf_k == 0:
                    ranking = dense_ids
                    latency = dense_latency
                else:
                    ranking = [
                        chunk_id
                        for chunk_id, _ in reciprocal_rank_fusion(
                            [dense_ids, sparse_ids], k=rrf_k
                        )[:POOL]
                    ]
                    latency = dense_latency + sparse_latency
                first = rank_of_first(ranking, relevant_set)
                records[name].append(
                    {
                        "task_id": case.task_id,
                        "category": case.category,
                        "relevant_chunk_ids": relevant,
                        "ranking": ranking,
                        "rank_first_relevant": first,
                        "recall": {k: recall_at(ranking, relevant_set, k) for k in K_VALUES},
                        "hit": {k: hit_at(ranking, relevant_set, k) for k in K_VALUES},
                        "mrr": (1 / first) if first else 0.0,
                        "latency_ms": round(latency, 3),
                    }
                )

        summary: dict[str, Any] = {}
        for name, items in records.items():
            ranks = [item["rank_first_relevant"] for item in items]
            in_pool = [item for item in items if item["rank_first_relevant"] is not None]
            # Techo ideal: si el reranker ordenara perfectamente el pool, un
            # relevante presente quedaría en rank 1. Es una cota, no un resultado.
            oracle_recall = {
                k: mean(
                    [
                        min(len(set(item["relevant_chunk_ids"])), k)
                        / len(item["relevant_chunk_ids"])
                        if item["rank_first_relevant"] is not None
                        else 0.0
                        for item in items
                    ]
                )
                for k in K_VALUES
            }
            summary[name] = {
                "n": len(items),
                "recall": {k: mean([item["recall"][k] for item in items]) for k in K_VALUES},
                "hit": {k: mean([item["hit"][k] for item in items]) for k in K_VALUES},
                "mrr": mean([item["mrr"] for item in items]),
                "mrr_at_50": mean([item["mrr"] for item in items]),
                "cases_with_relevant_in_pool": len(in_pool),
                "ideal_reranker_ceiling": {
                    "note": "Cota teórica si el pool se ordenara perfectamente; no es alcanzable automáticamente.",
                    "hit_at_3": round(len(in_pool) / len(items), 4),
                    "mrr": round(len(in_pool) / len(items), 4),
                    "recall": oracle_recall,
                },
                "rank_distribution": {
                    label: sum(1 for rank in ranks if bucket(rank) == label)
                    for label in ("1", "2-3", "4-5", "6-10", "11-20", "21-50", "absent")
                },
                "latency_p50_ms": round(
                    statistics.median([item["latency_ms"] for item in items]), 3
                ),
                "latency_p95_ms": round(
                    sorted(item["latency_ms"] for item in items)[
                        max(0, math.ceil(0.95 * len(items)) - 1)
                    ],
                    3,
                ),
                "failure_breakdown_top3_miss": {
                    "rerankable_in_pool": sum(
                        1 for item in items if (item["hit"][3] or 0) == 0 and item["rank_first_relevant"]
                    ),
                    "absent_from_pool": sum(
                        1 for item in items if (item["hit"][3] or 0) == 0 and item["rank_first_relevant"] is None
                    ),
                },
            }

        output.mkdir(parents=True, exist_ok=True)
        for name, items in records.items():
            directory = output / name
            directory.mkdir(parents=True, exist_ok=True)
            with (directory / "per_query.jsonl").open("w", encoding="utf-8") as handle:
                for item in items:
                    handle.write(json.dumps(item, ensure_ascii=False) + "\n")
        (output / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0
    finally:
        await retriever.close()
        engine.dispose()


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    # El held-out solo se evalúa con la configuración final congelada (ver
    # docs/evaluation/FINAL_RETRIEVAL_CONFIGURATION.md); esta bandera lo deja
    # explícito en cada ejecución.
    if args.dataset.name == "heldout.jsonl":
        print(
            "AVISO: evaluando held-out; la selección del sistema debe estar "
            "congelada antes de esta ejecución."
        )
    return asyncio.run(run(dataset=args.dataset, output=args.output))


if __name__ == "__main__":
    raise SystemExit(main())
