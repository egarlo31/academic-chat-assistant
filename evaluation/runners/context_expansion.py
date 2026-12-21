"""E12/E13: expansión de contexto por vecinos y por sección padre.

Mide cobertura de evidencia, tokens, redundancia y latencia de expansión por
separado del ranking original. No compara Recall@k con cobertura de contexto.

Uso:
    P31_POSTGRES_URL='postgresql+psycopg_async://postgres@127.0.0.1:55433/rag_test_real' \
      uv run python evaluation/runners/context_expansion.py
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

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
from evaluation.retrieval.expansion import (
    ChunkNode,
    apply_context_budget,
    context_stats,
    expand_neighbors,
    expand_parent_sections,
)

SYNC_URL = "postgresql+psycopg://postgres@127.0.0.1:55433/rag_test_real"
ASYNC_URL = "postgresql+psycopg_async://postgres@127.0.0.1:55433/rag_test_real"
DATASET = ROOT_DIR / "evaluation" / "datasets" / "dev.jsonl"
CORPUS_MANIFEST = ROOT_DIR / "data" / "manifests" / "corpus.demo.json"
DATA_DIR = ROOT_DIR / "data"
OUTPUT = ROOT_DIR / "reports" / "experiments" / "phase3_1" / "context_expansion"
CONTEXT_BUDGET = 3000
BASE_TOP_K = 3
RETRIEVAL_K = 10

INDEXES: list[dict[str, Any]] = [
    {
        "name": "baseline",
        "collection": "eval_baseline_demo_v1",
        "chunk_size": 1000,
        "chunk_overlap": 200,
        "section_aware": False,
        "clean_boilerplate": False,
    },
    {
        "name": "section",
        "collection": "p3_section_1000_200",
        "chunk_size": 1000,
        "chunk_overlap": 200,
        "section_aware": True,
        "clean_boilerplate": False,
    },
]


def _mean(values: list[float]) -> float | None:
    return round(statistics.mean(values), 4) if values else None


def load_nodes(engine: Any, collection: str) -> list[ChunkNode]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """
                SELECT e.cmetadata->>'chunk_id', e.cmetadata->>'document_id',
                       e.cmetadata->>'document_version',
                       (e.cmetadata->>'chunk_index')::int,
                       e.cmetadata->>'section', e.document,
                       e.cmetadata->>'content_hash'
                FROM langchain_pg_embedding e
                JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                WHERE c.name = :collection
                ORDER BY e.cmetadata->>'document_id', (e.cmetadata->>'chunk_index')::int
                """
            ),
            {"collection": collection},
        ).all()
    return [
        ChunkNode(
            chunk_id=row[0],
            document_id=row[1],
            document_version=row[2],
            chunk_index=row[3],
            section=row[4],
            text=row[5],
            content_hash=row[6],
        )
        for row in rows
    ]


async def evaluate_index(engine: Any, index_config: dict[str, Any]) -> dict[str, Any]:
    collection = index_config["collection"]
    nodes = load_nodes(engine, collection)
    by_id = {node.chunk_id: node for node in nodes}
    cases = [case for case in load_cases(DATASET) if case.answerability == "answerable"]
    corpus = load_manifest(CORPUS_MANIFEST)
    retriever = PostgresRetriever(
        connection_string=ASYNC_URL,
        collection_name=collection,
        ollama_base_url=OLLAMA_BASE_URL,
        embedding_model=OLLAMA_EMBEDDING_MODEL,
    )

    strategy_names = ["baseline", "neighbor_pm1", "neighbor_pm2"]
    has_sections = any(node.section for node in nodes)
    if has_sections:
        strategy_names.append("parent_section")

    per_query: list[dict[str, Any]] = []
    try:
        for case in cases:
            relevant = sorted(
                {
                    chunk_id
                    for ids in derive_relevant_chunk_ids(
                        corpus_manifest=corpus,
                        data_dir=DATA_DIR,
                        spans=case.evidence_spans,
                        chunk_size=index_config["chunk_size"],
                        chunk_overlap=index_config["chunk_overlap"],
                        section_aware=index_config["section_aware"],
                        clean_boilerplate=index_config["clean_boilerplate"],
                    ).values()
                    for chunk_id in ids
                }
            )
            relevant_set = set(relevant)

            started = time.perf_counter()
            retrieved = await retriever.retrieve(case.query, limit=RETRIEVAL_K)
            retrieval_ms = (time.perf_counter() - started) * 1000
            base = [by_id[chunk.chunk_id] for chunk in retrieved[:BASE_TOP_K] if chunk.chunk_id in by_id]

            contexts: dict[str, list[ChunkNode]] = {"baseline": base}
            timings: dict[str, float] = {}
            for name, window in (("neighbor_pm1", 1), ("neighbor_pm2", 2)):
                started = time.perf_counter()
                expanded = expand_neighbors(base, nodes, window=window)
                contexts[name] = apply_context_budget(expanded, max_chars=CONTEXT_BUDGET)
                timings[name] = (time.perf_counter() - started) * 1000
            if has_sections:
                started = time.perf_counter()
                contexts["parent_section"] = expand_parent_sections(
                    base, nodes, max_chars=CONTEXT_BUDGET
                )
                timings["parent_section"] = (time.perf_counter() - started) * 1000

            baseline_ids = {node.chunk_id for node in base}
            record: dict[str, Any] = {
                "task_id": case.task_id,
                "category": case.category,
                "relevant_chunk_ids": relevant,
                "retrieval_ms": round(retrieval_ms, 3),
                "strategies": {},
            }
            for name in strategy_names:
                context = contexts[name]
                ids = {node.chunk_id for node in context}
                stats = context_stats(context)
                record["strategies"][name] = {
                    "evidence_coverage": (
                        round(len(ids & relevant_set) / len(relevant_set), 4)
                        if relevant_set
                        else None
                    ),
                    "hit_context": 1 if ids & relevant_set else 0,
                    "chunks": stats["chunks"],
                    "estimated_tokens": stats["estimated_tokens"],
                    "unique_documents": stats["unique_documents"],
                    "redundancy": stats["redundancy"],
                    "added_chunks": len(ids - baseline_ids),
                    "added_tokens": stats["estimated_tokens"]
                    - context_stats(base)["estimated_tokens"],
                    "expansion_ms": round(timings.get(name, 0.0), 3),
                }
            per_query.append(record)
    finally:
        await retriever.close()

    summary: dict[str, Any] = {
        "index": index_config,
        "n": len(per_query),
        "context_budget_chars": CONTEXT_BUDGET,
        "strategies": {},
    }
    for name in strategy_names:
        items = [record["strategies"][name] for record in per_query]
        summary["strategies"][name] = {
            "evidence_coverage": _mean(
                [item["evidence_coverage"] for item in items if item["evidence_coverage"] is not None]
            ),
            "hit_context": _mean([float(item["hit_context"]) for item in items]),
            "tokens": _mean([float(item["estimated_tokens"]) for item in items]),
            "chunks": _mean([float(item["chunks"]) for item in items]),
            "unique_documents": _mean([float(item["unique_documents"]) for item in items]),
            "redundancy": _mean([float(item["redundancy"]) for item in items]),
            "added_chunks": _mean([float(item["added_chunks"]) for item in items]),
            "added_tokens": _mean([float(item["added_tokens"]) for item in items]),
            "expansion_ms": _mean([item["expansion_ms"] for item in items]),
        }
    summary["retrieval_ms_mean"] = _mean([record["retrieval_ms"] for record in per_query])

    directory = OUTPUT / index_config["name"]
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "per_query.jsonl").open("w", encoding="utf-8") as handle:
        for record in per_query:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    (directory / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return summary


async def run() -> int:
    engine = create_engine(SYNC_URL, future=True)
    try:
        summaries = [await evaluate_index(engine, config) for config in INDEXES]
    finally:
        engine.dispose()
    print(json.dumps(summaries, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    return asyncio.run(run())


if __name__ == "__main__":
    raise SystemExit(main())
