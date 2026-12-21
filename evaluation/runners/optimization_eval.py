"""Runner experimental de optimización de retrieval (Fase 3).

Ejecuta E0-E8 sobre el split de desarrollo con infraestructura real:

- E0 baseline dense 1000/200
- E1 limpieza de boilerplate
- E2 chunking estructural
- E3 búsqueda de parámetros de chunking
- E4 BM25
- E5 híbrido RRF
- E7 filtro de metadatos
- E8 diversificación de contexto

E6 (cross-encoder) no se ejecuta si no hay un modelo local autorizado.

Uso:
    P3_POSTGRES_URL='postgresql+psycopg://postgres@127.0.0.1:55433/rag_test_real' \
      uv run python evaluation/runners/optimization_eval.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
for entry in (ROOT_DIR, ROOT_DIR / "backend"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from langchain_ollama import OllamaEmbeddings
from sqlalchemy import create_engine, text

from app.config.settings import (
    OLLAMA_BASE_URL,
    OLLAMA_EMBEDDING_DIMENSION,
    OLLAMA_EMBEDDING_MODEL,
)
from app.ingestion.chunking import chunking_configuration
from app.ingestion.cleaning import cleaning_configuration
from app.ingestion.index import PostgresVectorIndex, compute_index_version
from app.ingestion.manifest import load_manifest
from app.ingestion.models import CorpusManifest, IndexManifest
from app.ingestion.pipeline import PIPELINE_VERSION, IngestionPipeline
from app.rag.retriever import PostgresRetriever
from evaluation.dataset.evidence import EvidenceError, derive_relevant_chunk_ids
from evaluation.dataset.loader import load_cases
from evaluation.metrics.bootstrap import paired_bootstrap
from evaluation.metrics.retrieval import evaluate_ranking
from evaluation.retrieval.bm25 import BM25Index
from evaluation.retrieval.diversity import RankedChunk, diversify
from evaluation.retrieval.filters import compiler_from_query, filter_entries_by_compiler
from evaluation.retrieval.fusion import reciprocal_rank_fusion
from evaluation.runners.metadata import build_run_metadata
from evaluation.runners.retrieval_eval import aggregate_records, redact_url
from evaluation.schema import EvaluationCase

K_VALUES = (1, 3, 5, 10)
CANDIDATE_K = 50
OUTPUT_ROOT = ROOT_DIR / "reports" / "experiments" / "phase3"
DATASET = ROOT_DIR / "evaluation" / "datasets" / "dev.jsonl"
CORPUS_MANIFEST = ROOT_DIR / "data" / "manifests" / "corpus.demo.json"
DATA_DIR = ROOT_DIR / "data"
SYNC_URL = "postgresql+psycopg://postgres@127.0.0.1:55433/rag_test_real"
ASYNC_URL = "postgresql+psycopg_async://postgres@127.0.0.1:55433/rag_test_real"


@dataclass(frozen=True)
class IndexConfig:
    key: str
    chunk_size: int
    chunk_overlap: int
    section_aware: bool
    clean_boilerplate: bool
    collection: str

    def chunking(self) -> str:
        return chunking_configuration(
            self.chunk_size,
            self.chunk_overlap,
            self.section_aware,
            cleaning=cleaning_configuration(self.clean_boilerplate),
        )


INDEXES: dict[str, IndexConfig] = {
    "baseline": IndexConfig("baseline", 1000, 200, False, False, "eval_baseline_demo_v1"),
    "clean": IndexConfig("clean", 1000, 200, False, True, "p3_clean_1000_200_v2"),
    "section": IndexConfig("section", 1000, 200, True, False, "p3_section_1000_200"),
    "c500o100": IndexConfig("c500o100", 500, 100, False, False, "p3_c500_o100"),
    "c750o150": IndexConfig("c750o150", 750, 150, False, False, "p3_c750_o150"),
    "c1000o0": IndexConfig("c1000o0", 1000, 0, False, False, "p3_c1000_o0"),
    "c1000o100": IndexConfig("c1000o100", 1000, 100, False, False, "p3_c1000_o100"),
    "c1500o300": IndexConfig("c1500o300", 1500, 300, False, False, "p3_c1500_o300"),
    "c2000o400": IndexConfig("c2000o400", 2000, 400, False, False, "p3_c2000_o400"),
}


@dataclass(frozen=True)
class Experiment:
    experiment_id: str
    description: str
    index_key: str
    mode: str  # dense | bm25 | hybrid | dense_filter | dense_diversity
    params: dict[str, Any]


EXPERIMENTS: list[Experiment] = [
    Experiment("E0", "Baseline dense 1000/200", "baseline", "dense", {}),
    Experiment("E1", "Eliminación de boilerplate HTML", "clean", "dense", {}),
    Experiment("E2", "Chunking estructural por secciones", "section", "dense", {}),
    Experiment("E3-500-100", "Chunking 500/100", "c500o100", "dense", {}),
    Experiment("E3-750-150", "Chunking 750/150", "c750o150", "dense", {}),
    Experiment("E3-1000-0", "Chunking 1000/0", "c1000o0", "dense", {}),
    Experiment("E3-1000-100", "Chunking 1000/100", "c1000o100", "dense", {}),
    Experiment("E3-1000-200", "Chunking 1000/200 (control = E0)", "baseline", "dense", {}),
    Experiment("E3-1500-300", "Chunking 1500/300", "c1500o300", "dense", {}),
    Experiment("E3-2000-400", "Chunking 2000/400", "c2000o400", "dense", {}),
    Experiment("E4", "BM25 sobre baseline", "baseline", "bm25", {}),
    Experiment("E5", "Híbrido dense+BM25 con RRF(60)", "baseline", "hybrid", {"rrf_k": 60}),
    Experiment("E7", "Filtro de metadatos por compilador mencionado", "baseline", "dense_filter", {}),
    Experiment("E8", "Diversificación de contexto", "baseline", "dense_diversity", {"max_per_document": 2, "near_duplicate_threshold": 0.9, "max_chars": 3000}),
    Experiment("E9-H-rrf10", "Híbrido RRF(10)", "baseline", "hybrid", {"rrf_k": 10}),
    Experiment("E9-H-rrf30", "Híbrido RRF(30)", "baseline", "hybrid", {"rrf_k": 30}),
    Experiment("E9-H-rrf100", "Híbrido RRF(100)", "baseline", "hybrid", {"rrf_k": 100}),
    Experiment("E9-H-c1000o0", "Híbrido sobre chunking 1000/0", "c1000o0", "hybrid", {"rrf_k": 60}),
    Experiment("E9-H-clean", "Híbrido sobre corpus limpio", "clean", "hybrid", {"rrf_k": 60}),
    Experiment("E9-H-filter", "Híbrido + filtro por compilador", "baseline", "hybrid", {"rrf_k": 60, "compiler_filter": True}),
    Experiment("E9-H-diversity", "Híbrido + diversificación", "baseline", "hybrid", {"rrf_k": 60, "diversity": {"max_per_document": 2, "near_duplicate_threshold": 0.9, "max_chars": 3000}}),
]


def _index_manifest(config: IndexConfig, corpus: CorpusManifest) -> IndexManifest:
    index_version = compute_index_version(
        corpus_version=corpus.corpus_version,
        chunking_configuration=config.chunking(),
        embedding_model=OLLAMA_EMBEDDING_MODEL,
        embedding_dimension=OLLAMA_EMBEDDING_DIMENSION,
        pipeline_version=PIPELINE_VERSION,
    )
    return IndexManifest(
        index_version=index_version,
        corpus_version=corpus.corpus_version,
        document_versions={entry.document_id: entry.document_version for entry in corpus.active_documents()},
        chunking_configuration=config.chunking(),
        embedding_model=OLLAMA_EMBEDDING_MODEL,
        embedding_dimension=OLLAMA_EMBEDDING_DIMENSION,
        pipeline_version=PIPELINE_VERSION,
        collection_name=config.collection,
    )


def ensure_index(
    config: IndexConfig,
    corpus: CorpusManifest,
    embedder: OllamaEmbeddings,
    engine: Any,
) -> dict[str, Any]:
    index = PostgresVectorIndex(
        connection=engine,
        collection_name=config.collection,
        embedding_function=embedder,
        embedding_model=OLLAMA_EMBEDDING_MODEL,
        embedding_dimension=OLLAMA_EMBEDDING_DIMENSION,
        chunking_configuration=config.chunking(),
        pipeline_version=PIPELINE_VERSION,
    )
    manifest = _index_manifest(config, corpus)
    try:
        try:
            already_indexed = index.collection_exists() and index.count() > 0
        except Exception:  # noqa: BLE001 - tablas aún no creadas
            already_indexed = False
        if already_indexed:
            index.ensure_ready(manifest)
            return {"index": config.key, "collection": config.collection, "reused": True, "duration_s": 0.0, "chunks": index.count()}
        started = time.perf_counter()
        stats = IngestionPipeline(
            manifest=corpus,
            data_dir=DATA_DIR,
            index=index,
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            section_aware=config.section_aware,
            clean_boilerplate=config.clean_boilerplate,
        ).run()
        duration = round(time.perf_counter() - started, 3)
        if stats.documents_failed:
            raise RuntimeError(f"Falló la indexación de {stats.documents_failed} documentos: {stats.errors}")
        return {
            "index": config.key,
            "collection": config.collection,
            "reused": False,
            "duration_s": duration,
            "chunks": stats.records_after,
            "documents": stats.documents_processed,
        }
    finally:
        index.close()


def collection_chunks(engine: Any, collection: str) -> dict[str, dict[str, Any]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """
                SELECT e.cmetadata->>'chunk_id', e.cmetadata->>'document_id',
                       e.document, e.cmetadata->>'content_hash'
                FROM langchain_pg_embedding e
                JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                WHERE c.name = :collection
                ORDER BY e.cmetadata->>'chunk_id'
                """
            ),
            {"collection": collection},
        ).all()
    return {
        row[0]: {"document_id": row[1], "text": row[2], "content_hash": row[3]}
        for row in rows
    }


def collection_storage(engine: Any, collection: str) -> dict[str, int]:
    with engine.connect() as connection:
        row = connection.execute(
            text(
                """
                SELECT count(*),
                       coalesce(sum(octet_length(e.document)), 0),
                       coalesce(sum(pg_column_size(e.embedding)), 0),
                       coalesce(sum(pg_column_size(e.cmetadata)), 0)
                FROM langchain_pg_embedding e
                JOIN langchain_pg_collection c ON e.collection_id = c.uuid
                WHERE c.name = :collection
                """
            ),
            {"collection": collection},
        ).one()
    return {
        "chunks": int(row[0]),
        "document_bytes": int(row[1]),
        "embedding_bytes": int(row[2]),
        "metadata_bytes": int(row[3]),
        "total_bytes": int(row[1] + row[2] + row[3]),
    }


def _dedupe(values: list[Optional[str]]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def _entry_to_ranked(entry: dict[str, Any]) -> RankedChunk:
    return RankedChunk(
        chunk_id=entry["chunk_id"],
        document_id=entry.get("document_id") or "",
        text=entry.get("text") or "",
        content_hash=entry.get("content_hash") or entry["chunk_id"],
        score=float(entry.get("score") or 0.0),
    )


def _ranked_to_entry(item: RankedChunk) -> dict[str, Any]:
    return {
        "chunk_id": item.chunk_id,
        "document_id": item.document_id,
        "text": item.text,
        "content_hash": item.content_hash,
        "score": item.score,
    }


async def dense_search(
    retriever: PostgresRetriever, query: str, k: int
) -> tuple[list[dict[str, Any]], float]:
    started = time.perf_counter()
    chunks = await retriever.retrieve(query, limit=k)
    latency = (time.perf_counter() - started) * 1000
    return (
        [
            {
                "chunk_id": chunk.chunk_id,
                "document_id": (chunk.metadata or {}).get("document_id"),
                "text": chunk.text,
                "content_hash": (chunk.metadata or {}).get("content_hash"),
                "score": chunk.score,
            }
            for chunk in chunks
            if chunk.chunk_id
        ],
        latency,
    )


def bm25_search(
    index: BM25Index, query: str, k: int, corpus: dict[str, dict[str, Any]]
) -> tuple[list[dict[str, Any]], float]:
    started = time.perf_counter()
    hits = index.search(query, k=k)
    latency = (time.perf_counter() - started) * 1000
    return (
        [
            {
                "chunk_id": hit.document_id,
                "document_id": corpus[hit.document_id]["document_id"],
                "text": corpus[hit.document_id]["text"],
                "content_hash": corpus[hit.document_id]["content_hash"],
                "score": hit.score,
            }
            for hit in hits
            if hit.document_id in corpus
        ],
        latency,
    )


def hybrid_search(
    dense: list[dict[str, Any]],
    sparse: list[dict[str, Any]],
    corpus: dict[str, dict[str, Any]],
    *,
    rrf_k: int,
    limit: int,
) -> list[dict[str, Any]]:
    fused = reciprocal_rank_fusion(
        [[item["chunk_id"] for item in dense], [item["chunk_id"] for item in sparse]],
        k=rrf_k,
    )
    by_id = {item["chunk_id"]: item for item in dense + sparse}
    result: list[dict[str, Any]] = []
    for chunk_id, score in fused[:limit]:
        item = by_id.get(chunk_id) or {
            "chunk_id": chunk_id,
            **{key: corpus[chunk_id][key] for key in ("document_id", "text", "content_hash")},
        }
        result.append({**item, "score": round(score, 8)})
    return result


async def run(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Experimentos de optimización F3.")
    parser.add_argument("--only", nargs="*", default=None, help="IDs de experimentos a ejecutar.")
    parser.add_argument("--skip-indexing", action="store_true")
    args = parser.parse_args(argv)

    corpus = load_manifest(CORPUS_MANIFEST)
    cases = [case for case in load_cases(DATASET) if case.answerability == "answerable"]
    embedder = OllamaEmbeddings(model=OLLAMA_EMBEDDING_MODEL, base_url=OLLAMA_BASE_URL)
    engine = create_engine(SYNC_URL, future=True)

    selected = [experiment for experiment in EXPERIMENTS if not args.only or experiment.experiment_id in args.only]
    index_records: dict[str, dict[str, Any]] = {}
    chunk_corpus: dict[str, dict[str, dict[str, Any]]] = {}
    bm25_cache: dict[str, BM25Index] = {}
    dense_cache: dict[tuple[str, str], tuple[list[dict[str, Any]], float]] = {}
    retrievers: dict[str, PostgresRetriever] = {}
    derived_cache: dict[tuple[str, str], list[str]] = {}
    derivation_errors: dict[tuple[str, str], str] = {}

    try:
        for index_key in sorted({experiment.index_key for experiment in selected}):
            config = INDEXES[index_key]
            if not args.skip_indexing:
                print(f"[index] {index_key} → {config.collection}", flush=True)
                index_records[index_key] = ensure_index(config, corpus, embedder, engine)
            else:
                index_records[index_key] = {
                    "index": index_key,
                    "collection": config.collection,
                    "reused": True,
                    "duration_s": 0.0,
                    "chunks": collection_storage(engine, config.collection)["chunks"],
                }
            chunk_corpus[index_key] = collection_chunks(engine, config.collection)
            bm25_cache[index_key] = BM25Index(
                {chunk_id: item["text"] for chunk_id, item in chunk_corpus[index_key].items()}
            )
            index_records[index_key]["storage"] = collection_storage(engine, config.collection)

        async def dense_for(index_key: str, case: EvaluationCase) -> tuple[list[dict[str, Any]], float]:
            key = (index_key, case.task_id)
            if key not in dense_cache:
                collection = INDEXES[index_key].collection
                if collection not in retrievers:
                    retrievers[collection] = PostgresRetriever(
                        connection_string=ASYNC_URL,
                        collection_name=collection,
                        ollama_base_url=OLLAMA_BASE_URL,
                        embedding_model=OLLAMA_EMBEDDING_MODEL,
                    )
                dense_cache[key] = await dense_search(
                    retrievers[collection], case.query, CANDIDATE_K
                )
            return dense_cache[key]

        def relevant_for(index_key: str, case: EvaluationCase) -> list[str]:
            key = (index_key, case.task_id)
            if key in derivation_errors:
                raise EvidenceError(derivation_errors[key])
            if key not in derived_cache:
                config = INDEXES[index_key]
                try:
                    derived = derive_relevant_chunk_ids(
                        corpus_manifest=corpus,
                        data_dir=DATA_DIR,
                        spans=case.evidence_spans,
                        chunk_size=config.chunk_size,
                        chunk_overlap=config.chunk_overlap,
                        section_aware=config.section_aware,
                        clean_boilerplate=config.clean_boilerplate,
                    )
                    derived_cache[key] = sorted({cid for ids in derived.values() for cid in ids})
                except Exception as exc:  # noqa: BLE001 - se documenta y se excluye
                    derivation_errors[key] = f"{type(exc).__name__}: {exc}"
                    raise
            return derived_cache[key]

        registry: list[dict[str, Any]] = []
        for experiment in selected:
            print(f"[exp] {experiment.experiment_id}: {experiment.description}", flush=True)
            config = INDEXES[experiment.index_key]
            records: list[dict[str, Any]] = []
            skipped: list[dict[str, Any]] = []

            for case in cases:
                try:
                    relevant = relevant_for(experiment.index_key, case)
                except EvidenceError as exc:
                    skipped.append({"task_id": case.task_id, "reason": str(exc)})
                    continue

                dense_entries: list[dict[str, Any]] = []
                dense_latency = 0.0
                sparse_entries: list[dict[str, Any]] = []
                sparse_latency = 0.0
                postprocess_latency = 0.0
                entries: list[dict[str, Any]] = []

                if experiment.mode != "bm25":
                    dense_entries, dense_latency = await dense_for(experiment.index_key, case)

                if experiment.mode == "dense":
                    entries = dense_entries
                elif experiment.mode == "bm25":
                    sparse_entries, sparse_latency = bm25_search(
                        bm25_cache[experiment.index_key],
                        case.query,
                        CANDIDATE_K,
                        chunk_corpus[experiment.index_key],
                    )
                    entries = sparse_entries
                elif experiment.mode == "hybrid":
                    sparse_entries, sparse_latency = bm25_search(
                        bm25_cache[experiment.index_key],
                        case.query,
                        CANDIDATE_K,
                        chunk_corpus[experiment.index_key],
                    )
                    fusion_started = time.perf_counter()
                    entries = hybrid_search(
                        dense_entries,
                        sparse_entries,
                        chunk_corpus[experiment.index_key],
                        rrf_k=experiment.params.get("rrf_k", 60),
                        limit=CANDIDATE_K,
                    )
                    postprocess_latency = (time.perf_counter() - fusion_started) * 1000
                elif experiment.mode == "dense_filter":
                    entries, _ = filter_entries_by_compiler(
                        dense_entries,
                        query=case.query,
                        documents=corpus.active_documents(),
                    )
                elif experiment.mode == "dense_diversity":
                    started = time.perf_counter()
                    diversified = diversify(
                        [_entry_to_ranked(item) for item in dense_entries[:20]],
                        near_duplicate_threshold=experiment.params.get("near_duplicate_threshold"),
                        max_per_document=experiment.params.get("max_per_document"),
                        max_chars=experiment.params.get("max_chars"),
                    )
                    postprocess_latency = (time.perf_counter() - started) * 1000
                    entries = [_ranked_to_entry(item) for item in diversified]
                else:
                    raise ValueError(f"Modo desconocido: {experiment.mode}")

                if experiment.params.get("compiler_filter"):
                    entries, _ = filter_entries_by_compiler(
                        entries,
                        query=case.query,
                        documents=corpus.active_documents(),
                    )

                if experiment.params.get("diversity"):
                    diversity_options = experiment.params["diversity"]
                    started = time.perf_counter()
                    diversified = diversify(
                        [_entry_to_ranked(item) for item in entries[:20]],
                        near_duplicate_threshold=diversity_options.get("near_duplicate_threshold"),
                        max_per_document=diversity_options.get("max_per_document"),
                        max_chars=diversity_options.get("max_chars"),
                    )
                    postprocess_latency += (time.perf_counter() - started) * 1000
                    entries = [_ranked_to_entry(item) for item in diversified]

                retrieved = entries[:10]
                retrieved_ids = [item["chunk_id"] for item in retrieved]
                retrieved_documents = _dedupe([item.get("document_id") for item in retrieved])
                if experiment.mode == "bm25":
                    latency = sparse_latency
                else:
                    latency = dense_latency + sparse_latency + postprocess_latency
                tokens = sum(math.ceil(len(item.get("text") or "") / 4) for item in retrieved)
                unique_documents = len(retrieved_documents)

                records.append(
                    {
                        "task_id": case.task_id,
                        "category": case.category,
                        "difficulty": case.difficulty,
                        "query": case.query,
                        "relevant_chunk_ids": relevant,
                        "relevant_document_ids": case.relevant_document_ids,
                        "retrieved": [
                            {
                                "chunk_id": item["chunk_id"],
                                "document_id": item.get("document_id"),
                                "score": item.get("score"),
                                "text_preview": (item.get("text") or "")[:160],
                            }
                            for item in retrieved
                        ],
                        "chunk_metrics": evaluate_ranking(retrieved_ids, relevant, K_VALUES),
                        "document_metrics": evaluate_ranking(
                            retrieved_documents, case.relevant_document_ids, K_VALUES
                        ),
                        "latency_ms": round(latency, 3),
                        "dense_latency_ms": round(dense_latency, 3),
                        "sparse_latency_ms": round(sparse_latency, 3),
                        "postprocess_latency_ms": round(postprocess_latency, 3),
                        "tokens_retrieved": tokens,
                        "chunks_retrieved": len(retrieved),
                        "unique_documents": unique_documents,
                        "document_redundancy": (
                            round(1 - unique_documents / len(retrieved), 4) if retrieved else 0.0
                        ),
                        "error": None,
                    }
                )

            metrics = aggregate_records(records, K_VALUES)
            extras = {
                "tokens_retrieved": _mean([r["tokens_retrieved"] for r in records]),
                "chunks_retrieved": _mean([r["chunks_retrieved"] for r in records]),
                "unique_documents": _mean([r["unique_documents"] for r in records]),
                "document_redundancy": _mean([r["document_redundancy"] for r in records]),
                "dense_latency_ms": _mean([r["dense_latency_ms"] for r in records]),
                "sparse_latency_ms": _mean([r["sparse_latency_ms"] for r in records]),
                "postprocess_latency_ms": _mean([r["postprocess_latency_ms"] for r in records]),
            }
            if experiment.mode == "dense_filter":
                extras["triggered_cases"] = sum(
                    1 for case in cases if compiler_from_query(case.query) is not None
                )
            output_dir = OUTPUT_ROOT / experiment.experiment_id
            output_dir.mkdir(parents=True, exist_ok=True)
            config_payload = {
                "experiment_id": experiment.experiment_id,
                "description": experiment.description,
                "mode": experiment.mode,
                "params": experiment.params,
                "index": index_records[experiment.index_key],
                "chunking_configuration": config.chunking(),
                "postgres_url": redact_url(SYNC_URL),
                "ollama_base_url": OLLAMA_BASE_URL,
                "embedding_model": OLLAMA_EMBEDDING_MODEL,
                "embedding_dimension": OLLAMA_EMBEDDING_DIMENSION,
                "k_values": list(K_VALUES),
                "candidate_k": CANDIDATE_K,
            }
            (output_dir / "config.json").write_text(json.dumps(config_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            with (output_dir / "per_query.jsonl").open("w", encoding="utf-8") as handle:
                for record in records:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            (output_dir / "metrics.json").write_text(json.dumps({"groups": metrics, "extras": extras}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            if skipped:
                (output_dir / "skipped.jsonl").write_text("\n".join(json.dumps(item, ensure_ascii=False) for item in skipped) + "\n", encoding="utf-8")

            registry.append(
                {
                    "experiment_id": experiment.experiment_id,
                    "description": experiment.description,
                    "mode": experiment.mode,
                    "index": experiment.index_key,
                    "collection": config.collection,
                    "n": len(records),
                    "skipped": len(skipped),
                    "chunk_recall@5": metrics["all"]["chunk_level"]["recall@5"]["mean"],
                    "chunk_hit@5": metrics["all"]["chunk_level"]["hit@5"]["mean"],
                    "chunk_mrr": metrics["all"]["chunk_level"]["mrr"]["mean"],
                    "chunk_ndcg@5": metrics["all"]["chunk_level"]["ndcg@5"]["mean"],
                    "doc_recall@5": metrics["all"]["document_level"]["recall@5"]["mean"],
                    "doc_mrr": metrics["all"]["document_level"]["mrr"]["mean"],
                    "latency_p95_ms": metrics["all"]["latency_ms"]["p95_ms"],
                    "tokens_retrieved": extras["tokens_retrieved"],
                    "extras": extras,
                }
            )

        baseline = next((item for item in registry if item["experiment_id"] == "E0"), None)
        comparisons: dict[str, Any] = {}
        if baseline is not None:
            baseline_records = _records_by_id(OUTPUT_ROOT / "E0" / "per_query.jsonl")
            for item in registry:
                if item["experiment_id"] == "E0":
                    continue
                current = _records_by_id(OUTPUT_ROOT / item["experiment_id"] / "per_query.jsonl")
                shared = sorted(set(baseline_records) & set(current))
                comparisons[item["experiment_id"]] = {
                    metric: paired_bootstrap(
                        [
                            (current[task_id]["chunk_metrics"].get(metric) or 0.0)
                            - (baseline_records[task_id]["chunk_metrics"].get(metric) or 0.0)
                            for task_id in shared
                        ]
                    )
                    for metric in ("recall@5", "hit@5", "mrr", "ndcg@5")
                }
                comparisons[item["experiment_id"]]["doc_recall@5"] = paired_bootstrap(
                    [
                        (current[task_id]["document_metrics"].get("recall@5") or 0.0)
                        - (baseline_records[task_id]["document_metrics"].get("recall@5") or 0.0)
                        for task_id in shared
                    ]
                )
                comparisons[item["experiment_id"]]["n_paired"] = len(shared)

        metadata = build_run_metadata(
            root=ROOT_DIR,
            dataset_version="1.0.0",
            corpus_version=corpus.corpus_version,
            index_version=None,
            embedding_model=OLLAMA_EMBEDDING_MODEL,
            embedding_base_url=OLLAMA_BASE_URL,
            retrieval_configuration={"k_values": list(K_VALUES), "candidate_k": CANDIDATE_K},
            generation_configuration={"enabled": False},
        )
        (OUTPUT_ROOT / "indexes.json").write_text(json.dumps(index_records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (OUTPUT_ROOT / "registry.json").write_text(json.dumps({"run_metadata": metadata, "experiments": registry}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (OUTPUT_ROOT / "comparisons.json").write_text(json.dumps(comparisons, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        print("\n== Resumen ==")
        for item in registry:
            print(
                f"{item['experiment_id']:14s} n={item['n']:3d} "
                f"R@5={item['chunk_recall@5']:.3f} H@5={item['chunk_hit@5']:.3f} "
                f"MRR={item['chunk_mrr']:.3f} nDCG@5={item['chunk_ndcg@5']:.3f} "
                f"docR@5={item['doc_recall@5']:.3f} p95={item['latency_p95_ms']}ms"
            )
        return 0
    finally:
        for retriever in retrievers.values():
            await retriever.close()
        engine.dispose()


def _mean(values: list[float]) -> Optional[float]:
    return round(statistics.mean(values), 4) if values else None


def _records_by_id(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    return {
        record["task_id"]: record
        for record in (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    }


def main() -> int:
    return asyncio.run(run())


if __name__ == "__main__":
    raise SystemExit(main())
