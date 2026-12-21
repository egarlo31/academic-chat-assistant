"""Runner de evaluación de retrieval sobre un índice PostgreSQL/pgvector real.

Uso:
    uv run python evaluation/runners/retrieval_eval.py \
        --dataset evaluation/datasets/dev.jsonl \
        --collection eval_baseline_demo_v1 \
        --postgres-url postgresql+psycopg_async://postgres@127.0.0.1:55433/rag_test_real \
        --index-manifest data/indexes/eval_baseline_demo_v1.json \
        --output reports/experiments/<run_id>

Genera metadatos de ejecución, configuración, resultados por consulta y agregados.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
for entry in (ROOT_DIR, ROOT_DIR / "backend"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from app.ingestion.chunking import chunking_configuration
from app.ingestion.manifest import load_manifest
from app.rag.retriever import PostgresRetriever
from evaluation.dataset.evidence import derive_relevant_chunk_ids
from evaluation.dataset.loader import load_cases
from evaluation.metrics.retrieval import aggregate, evaluate_ranking
from evaluation.runners.metadata import build_run_metadata, new_run_id

DEFAULT_K_VALUES = (1, 3, 5, 10)


def redact_url(url: str) -> str:
    return re.sub(r"(://[^:/@]+):[^@]+@", r"\1:***@", url)


def percentile(values: list[float], fraction: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def latency_summary(values: list[float]) -> dict[str, Optional[float]]:
    if not values:
        return {"n": 0, "mean_ms": None, "p50_ms": None, "p95_ms": None, "p99_ms": None, "max_ms": None}
    return {
        "n": len(values),
        "mean_ms": round(statistics.mean(values), 3),
        "p50_ms": round(percentile(values, 0.50) or 0.0, 3),
        "p95_ms": round(percentile(values, 0.95) or 0.0, 3),
        "p99_ms": round(percentile(values, 0.99) or 0.0, 3),
        "max_ms": round(max(values), 3),
    }


def _dedupe_documents(chunks: list[Any]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for chunk in chunks:
        document_id = (chunk.metadata or {}).get("document_id")
        if document_id and document_id not in seen:
            seen.add(document_id)
            ordered.append(document_id)
    return ordered


def _metric_keys(k_values: tuple[int, ...]) -> list[str]:
    keys = ["mrr"]
    for k in k_values:
        keys.extend([f"precision@{k}", f"recall@{k}", f"hit@{k}", f"ndcg@{k}"])
    return keys


def aggregate_records(records: list[dict[str, Any]], k_values: tuple[int, ...]) -> dict[str, Any]:
    keys = _metric_keys(k_values)

    def summarize(items: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "n": len(items),
            "chunk_level": {
                key: aggregate([item["chunk_metrics"].get(key) for item in items]) for key in keys
            },
            "document_level": {
                key: aggregate([item["document_metrics"].get(key) for item in items])
                for key in keys
            },
            "latency_ms": latency_summary([item["latency_ms"] for item in items]),
        }

    groups: dict[str, list[dict[str, Any]]] = {"all": records}
    for field_name in ("category", "difficulty"):
        for value in sorted({item[field_name] for item in records}):
            groups[f"{field_name}:{value}"] = [
                item for item in records if item[field_name] == value
            ]
    return {name: summarize(items) for name, items in groups.items()}


def _summary_markdown(
    metadata: dict[str, Any],
    config: dict[str, Any],
    metrics: dict[str, Any],
    records: list[dict[str, Any]],
    skipped: list[dict[str, Any]],
    k_values: tuple[int, ...],
) -> str:
    lines = [
        "# Retrieval baseline",
        "",
        f"- **run_id:** `{metadata['run_id']}`",
        f"- **commit:** `{metadata['git']['commit']}` (dirty={metadata['git']['dirty']})",
        f"- **code_hash:** `{metadata['code_hash']}`",
        f"- **dataset:** `{config['dataset']}`",
        f"- **corpus_version:** `{metadata['corpus_version']}`",
        f"- **index_version:** `{metadata['index_version']}`",
        f"- **embedding_model:** `{metadata['embedding_model']}`",
        f"- **collection:** `{config['collection']}`",
        f"- **casos evaluados:** {len(records)} · **omitidos (sin evidencia):** {len(skipped)}",
        "",
        "## Métricas globales (media)",
        "",
        "| Métrica | Chunk-level | Document-level |",
        "|---|---:|---:|",
    ]
    for key in _metric_keys(k_values):
        chunk = metrics["all"]["chunk_level"][key]
        document = metrics["all"]["document_level"][key]
        lines.append(
            f"| {key} | {chunk['mean'] if chunk['mean'] is not None else 'n/a'} "
            f"| {document['mean'] if document['mean'] is not None else 'n/a'} |"
        )
    latency = metrics["all"]["latency_ms"]
    lines.extend(
        [
            "",
            "## Latencia de retrieval",
            "",
            f"- n={latency['n']} · mean={latency['mean_ms']} ms · p50={latency['p50_ms']} ms "
            f"· p95={latency['p95_ms']} ms · p99={latency['p99_ms']} ms · max={latency['max_ms']} ms",
            "",
            "## Por categoría (chunk-level recall@10)",
            "",
            "| Categoría | n | recall@10 | hit@10 |",
            "|---|---:|---:|---:|",
        ]
    )
    for group, values in sorted(metrics.items()):
        if not group.startswith("category:"):
            continue
        recall = values["chunk_level"][f"recall@{max(k_values)}"]["mean"]
        hit = values["chunk_level"][f"hit@{max(k_values)}"]["mean"]
        lines.append(f"| {group.split(':', 1)[1]} | {values['n']} | {recall} | {hit} |")

    failures = [item for item in records if (item["chunk_metrics"].get("hit@3") or 0) == 0]
    lines.extend(["", f"## Casos sin acierto en top-3: {len(failures)}", ""])
    for item in failures[:40]:
        lines.append(
            f"- `{item['task_id']}` ({item['category']}): "
            f"recall@10={item['chunk_metrics'].get('recall@10')}"
        )
    return "\n".join(lines) + "\n"


async def run(args: argparse.Namespace) -> int:
    k_values = tuple(sorted(set(args.k)))
    max_k = max(k_values)
    cases = load_cases(args.dataset)
    corpus_manifest = load_manifest(args.corpus_manifest)

    index_manifest: dict[str, Any] = {}
    if args.index_manifest and args.index_manifest.exists():
        index_manifest = json.loads(args.index_manifest.read_text(encoding="utf-8"))
    expected_chunking = chunking_configuration()
    indexed_chunking = index_manifest.get("chunking_configuration")
    if indexed_chunking and indexed_chunking != expected_chunking:
        print(
            f"ERROR: el índice usa chunking {indexed_chunking!r} y el runner espera "
            f"{expected_chunking!r}.",
            file=sys.stderr,
        )
        return 2

    retriever = PostgresRetriever(
        connection_string=args.postgres_url,
        collection_name=args.collection,
        ollama_base_url=args.ollama_base_url,
        embedding_model=args.embedding_model,
    )

    records: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    try:
        for case in cases:
            if case.answerability != "answerable":
                skipped.append(
                    {
                        "task_id": case.task_id,
                        "reason": f"answerability={case.answerability} (no evaluable en retrieval)",
                    }
                )
                continue
            relevant = derive_relevant_chunk_ids(
                corpus_manifest=corpus_manifest,
                data_dir=args.data_dir,
                spans=case.evidence_spans,
                chunk_size=1000,
                chunk_overlap=200,
                section_aware=False,
            )
            relevant_chunk_ids = sorted({chunk for chunks in relevant.values() for chunk in chunks})

            started = time.perf_counter()
            try:
                chunks = await retriever.retrieve(case.query, limit=max_k)
                error: Optional[str] = None
            except Exception as exc:  # noqa: BLE001 - se registra el fallo real
                chunks = []
                error = f"{type(exc).__name__}: {exc}"
            latency_ms = (time.perf_counter() - started) * 1000

            retrieved_ids = [chunk.chunk_id for chunk in chunks if chunk.chunk_id]
            retrieved_documents = _dedupe_documents(chunks)
            relevant_set = set(relevant_chunk_ids)
            records.append(
                {
                    "task_id": case.task_id,
                    "category": case.category,
                    "difficulty": case.difficulty,
                    "query": case.query,
                    "relevant_document_ids": case.relevant_document_ids,
                    "relevant_chunk_ids": relevant_chunk_ids,
                    "rank_first_relevant": next(
                        (rank for rank, chunk_id in enumerate(retrieved_ids, start=1) if chunk_id in relevant_set),
                        None,
                    ),
                    "retrieved": [
                        {
                            "chunk_id": chunk.chunk_id,
                            "document_id": (chunk.metadata or {}).get("document_id"),
                            "score": chunk.score,
                            "title": chunk.title,
                            "text_preview": chunk.text[:160],
                        }
                        for chunk in chunks
                    ],
                    "chunk_metrics": evaluate_ranking(retrieved_ids, relevant_chunk_ids, k_values),
                    "document_metrics": evaluate_ranking(
                        retrieved_documents, case.relevant_document_ids, k_values
                    ),
                    "latency_ms": round(latency_ms, 3),
                    "error": error,
                }
            )
    finally:
        await retriever.close()

    run_id = new_run_id(ROOT_DIR)
    output_dir = args.output or (ROOT_DIR / "reports" / "experiments" / run_id)
    output_dir.mkdir(parents=True, exist_ok=True)

    metadata = build_run_metadata(
        root=ROOT_DIR,
        dataset_version=args.dataset_version,
        corpus_version=corpus_manifest.corpus_version,
        index_version=index_manifest.get("index_version"),
        embedding_model=args.embedding_model,
        embedding_base_url=args.ollama_base_url,
        retrieval_configuration={
            "collection": args.collection,
            "k_values": list(k_values),
            "max_k": max_k,
            "min_score": None,
            "filters": None,
            "chunking_configuration": expected_chunking,
            "section_aware": False,
            "distance": "cosine",
        },
        generation_configuration={"enabled": False, "reason": "evaluación de retrieval"},
    )
    config = {
        "dataset": str(args.dataset.resolve().relative_to(ROOT_DIR)),
        "dataset_version": args.dataset_version,
        "corpus_manifest": str(args.corpus_manifest.resolve().relative_to(ROOT_DIR)),
        "collection": args.collection,
        "index_manifest": str(args.index_manifest) if args.index_manifest else None,
        "postgres_url": redact_url(args.postgres_url),
        "ollama_base_url": args.ollama_base_url,
        "embedding_model": args.embedding_model,
        "k_values": list(k_values),
    }
    metrics = aggregate_records(records, k_values)

    (output_dir / "run_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_dir / "config.json").write_text(
        json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (output_dir / "per_query.jsonl").open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    (output_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_dir / "skipped.jsonl").write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in skipped) + ("\n" if skipped else ""),
        encoding="utf-8",
    )
    (output_dir / "summary.md").write_text(
        _summary_markdown(metadata, config, metrics, records, skipped, k_values),
        encoding="utf-8",
    )

    print(f"run_id={metadata['run_id']}")
    print(f"artefactos={output_dir}")
    print(f"casos evaluados={len(records)} omitidos={len(skipped)}")
    print(
        "recall@5="
        f"{metrics['all']['chunk_level']['recall@5']['mean']} "
        "mrr="
        f"{metrics['all']['chunk_level']['mrr']['mean']} "
        "latencia_p95_ms="
        f"{metrics['all']['latency_ms']['p95_ms']}"
    )
    errors = [record for record in records if record["error"]]
    return 1 if errors else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evalúa retrieval sobre pgvector.")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--dataset-version", default="1.0.0")
    parser.add_argument("--corpus-manifest", type=Path, default=ROOT_DIR / "data/manifests/corpus.demo.json")
    parser.add_argument("--data-dir", type=Path, default=ROOT_DIR / "data")
    parser.add_argument("--collection", required=True)
    parser.add_argument("--postgres-url", required=True)
    parser.add_argument("--index-manifest", type=Path, default=None)
    parser.add_argument("--ollama-base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--embedding-model", default="nomic-embed-text")
    parser.add_argument("--k", type=int, nargs="+", default=list(DEFAULT_K_VALUES))
    parser.add_argument("--output", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
