"""Runner E11 de la Fase 3.2 (preparación offline, sin modelo descargado).

_desacopla_ el reranking del retrieval: reutiliza los rankings top-50 ya
producidos por la Fase 3.1 (``candidate_recall``) y reconstruye los textos de
cada chunk desde el corpus congelado, sin PostgreSQL, sin Ollama y sin red.
Los ``per_query.jsonl`` de 3.1 solo guardan IDs; la reconstrucción re-aplica
el chunking baseline (1000/200) de ``app.ingestion`` y falla si algún ID del
pool no se reconstruye, para no puntuar sobre evidencia inventada.

Solo admite el split ``dev``: cualquier otra ruta (p. ej. held-out) se
rechaza. Los rerankers disponibles sin descarga son ``noop`` (control de
reproducción: debe igualar las métricas 3.1) y ``lexical`` (control de bajo
coste). El cross-encoder real queda fuera del CLI hasta su autorización.

Uso:
    uv run python evaluation/runners/reranking_eval.py --reranker lexical
    uv run python evaluation/runners/reranking_eval.py --reranker noop
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
for entry in (ROOT_DIR, ROOT_DIR / "backend"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from app.ingestion.chunking import build_chunk_drafts, chunk_id_for  # noqa: E402
from app.ingestion.hashing import sha256_file  # noqa: E402
from app.ingestion.loader import load_document  # noqa: E402
from app.ingestion.manifest import load_manifest, resolve_document_path  # noqa: E402
from evaluation.dataset.loader import load_cases  # noqa: E402
from evaluation.metrics.bootstrap import paired_bootstrap  # noqa: E402
from evaluation.metrics.retrieval import (  # noqa: E402
    hit_rate_at_k,
    ndcg_at_k,
    recall_at_k,
    reciprocal_rank,
)
from evaluation.retrieval.diversity import RankedChunk  # noqa: E402
from evaluation.retrieval.reranking import (  # noqa: E402
    LexicalOverlapReranker,
    NoOpReranker,
    OnnxCrossEncoderReranker,
    Reranker,
)

DATASET_DEV = ROOT_DIR / "evaluation" / "datasets" / "dev.jsonl"
MANIFEST = ROOT_DIR / "data" / "manifests" / "corpus.demo.json"
DATA_DIR = ROOT_DIR / "data"
POOL_ROOT = ROOT_DIR / "reports" / "experiments" / "phase3_1" / "candidate_recall"
OUTPUT_ROOT = ROOT_DIR / "reports" / "experiments" / "phase3_2"
POOL_CONFIGS = ("E0-dense", "RRF10", "RRF60")
POOL = 50
TOP_K = 10
PRIMARY_K = 3


class RerankingEvalError(ValueError):
    """Pool, dataset o reconstrucción incompatibles con este experimento."""


def assert_dev_dataset(path: Path) -> None:
    """El held-out no es un insumo válido para experimentos de desarrollo."""
    if path.name != "dev.jsonl":
        raise RerankingEvalError(
            f"Solo se admite el split dev; recibido: {path.name!r}. "
            "El held-out permanece intacto y sin evaluar."
        )


def reconstruct_chunk_texts(
    manifest_path: Path = MANIFEST, data_dir: Path = DATA_DIR
) -> dict[str, RankedChunk]:
    """Reconstruye chunk_id → texto con el chunking baseline congelado."""
    manifest = load_manifest(manifest_path)
    texts: dict[str, RankedChunk] = {}
    for entry in manifest.active_documents():
        loaded = load_document(resolve_document_path(entry, data_dir))
        for draft in build_chunk_drafts(loaded, chunk_size=1000, chunk_overlap=200):
            chunk_id = chunk_id_for(entry.document_id, draft.chunk_index)
            texts[chunk_id] = RankedChunk(
                chunk_id=chunk_id,
                document_id=entry.document_id,
                text=draft.text,
                content_hash=draft.content_hash,
            )
    return texts


def load_pool(config: str) -> list[dict]:
    path = POOL_ROOT / config / "per_query.jsonl"
    if not path.exists():
        raise RerankingEvalError(f"Falta el pool de la Fase 3.1: {path}")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


DEFAULT_MODEL_PATH = ROOT_DIR / "models" / "minilm-onnx" / "model_qint8_arm64.onnx"


def make_reranker(name: str, *, model_path: Path | None = None) -> Reranker:
    if name == "noop":
        return NoOpReranker()
    if name == "lexical":
        return LexicalOverlapReranker()
    if name == "onnx-minilm":
        return OnnxCrossEncoderReranker(model_path=model_path or DEFAULT_MODEL_PATH)
    raise RerankingEvalError(
        f"Reranker {name!r} no admitido por este runner. "
        "Opciones: noop, lexical, onnx-minilm."
    )


def evaluate_pool(
    rows: list[dict],
    queries: dict[str, str],
    texts: dict[str, RankedChunk],
    reranker: Reranker,
) -> list[dict]:
    results: list[dict] = []
    for row in rows:
        task_id = row["task_id"]
        ranking: list[str] = row["ranking"]
        if len(ranking) > POOL:
            raise RerankingEvalError(f"{task_id}: pool mayor que {POOL}.")
        missing = [chunk_id for chunk_id in ranking if chunk_id not in texts]
        if missing:
            raise RerankingEvalError(
                f"{task_id}: {len(missing)} chunk(s) no reconstruibles: {missing[:3]}"
            )
        candidates = [texts[chunk_id] for chunk_id in ranking]
        started = time.perf_counter()
        reranked = reranker.rerank(queries[task_id], candidates, top_k=TOP_K)
        latency_ms = (time.perf_counter() - started) * 1000
        reranked_ids = [item.chunk_id for item in reranked]
        relevant = set(row["relevant_chunk_ids"])
        recall: dict[str, Optional[float]] = {}
        hit: dict[str, Optional[float]] = {}
        for k in (1, 3, 5, 10):
            recall[str(k)] = recall_at_k(reranked_ids, relevant, k)
            hit[str(k)] = hit_rate_at_k(reranked_ids, relevant, k)
        results.append(
            {
                "task_id": task_id,
                "query": queries[task_id],
                "relevant_chunk_ids": sorted(relevant),
                "reranked_chunk_ids": reranked_ids,
                "recall": recall,
                "hit": hit,
                "mrr@10": reciprocal_rank(reranked_ids, relevant),
                "ndcg@5": ndcg_at_k(reranked_ids, relevant, 5),
                "rerank_latency_ms": latency_ms,
            }
        )
    return results


def _mean(values: list[Optional[float]]) -> Optional[float]:
    present = [value for value in values if value is not None]
    return sum(present) / len(present) if present else None


def summarize(rows: list[dict]) -> dict:
    return {
        "n": len(rows),
        "hit@1": _mean([r["hit"]["1"] for r in rows]),
        "hit@3": _mean([r["hit"]["3"] for r in rows]),
        "hit@5": _mean([r["hit"]["5"] for r in rows]),
        "hit@10": _mean([r["hit"]["10"] for r in rows]),
        "recall@3": _mean([r["recall"]["3"] for r in rows]),
        "recall@5": _mean([r["recall"]["5"] for r in rows]),
        "recall@10": _mean([r["recall"]["10"] for r in rows]),
        "mrr@10": _mean([r["mrr@10"] for r in rows]),
        "ndcg@5": _mean([r["ndcg@5"] for r in rows]),
        "rerank_latency_ms_mean": _mean([r["rerank_latency_ms"] for r in rows]),
    }


def paired_deltas(
    baseline: list[dict], candidate: list[dict], *, seed: int = 42
) -> dict:
    """IC95 bootstrap pareado por consulta (mismo orden: task_id)."""
    base = {row["task_id"]: row for row in baseline}
    deltas_hit3 = [
        (row["hit"]["3"] or 0.0) - (base[row["task_id"]]["hit"]["3"] or 0.0)
        for row in candidate
    ]
    deltas_recall5 = [
        (row["recall"]["5"] or 0.0) - (base[row["task_id"]]["recall"]["5"] or 0.0)
        for row in candidate
    ]
    return {
        "hit@3": paired_bootstrap(deltas_hit3, n_resamples=10000, seed=seed),
        "recall@5": paired_bootstrap(deltas_recall5, n_resamples=10000, seed=seed),
    }


def run(
    reranker_name: str,
    *,
    dataset_path: Path = DATASET_DEV,
    output_root: Path = OUTPUT_ROOT,
    model_path: Path | None = None,
) -> dict:
    assert_dev_dataset(dataset_path)
    cases = load_cases(dataset_path)
    wrong_split = [case.task_id for case in cases if str(case.split) != "development"]
    if wrong_split:
        raise RerankingEvalError(f"Casos fuera del split dev en el dataset: {wrong_split[:5]}")
    answerable = [case for case in cases if str(case.answerability) == "answerable"]
    queries = {case.task_id: case.query for case in answerable}
    texts = reconstruct_chunk_texts()
    reranker = make_reranker(reranker_name, model_path=model_path)

    out_dir = output_root / reranker_name
    out_dir.mkdir(parents=True, exist_ok=True)
    report: dict = {
        "experiment": "phase3_2-e11-preparation",
        "reranker": reranker.name,
        "dataset": str(dataset_path.relative_to(ROOT_DIR)),
        "dataset_sha256": sha256_file(dataset_path),
        "heldout_sha256_observed_only": sha256_file(
            ROOT_DIR / "evaluation" / "datasets" / "heldout.jsonl"
        ),
        "pool_source": "reports/experiments/phase3_1/candidate_recall (top-50)",
        "pool": POOL,
        "top_k": TOP_K,
        "reconstructed_chunks": len(texts),
        "model_downloaded": reranker_name == "onnx-minilm",
        "model_sha256": (
            sha256_file(model_path or DEFAULT_MODEL_PATH)
            if reranker_name == "onnx-minilm"
            else None
        ),
        "configs": {},
    }
    by_config: dict[str, list[dict]] = {}
    for config in POOL_CONFIGS:
        rows = load_pool(config)
        pool_tasks = {row["task_id"] for row in rows}
        if pool_tasks != set(queries):
            raise RerankingEvalError(
                f"{config}: task_ids del pool no coinciden con los answerable dev."
            )
        results = evaluate_pool(rows, queries, texts, reranker)
        by_config[config] = results
        report["configs"][config] = summarize(results)
        (out_dir / f"{config}_per_query.jsonl").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n",
            encoding="utf-8",
        )
    # El control pareado siempre es noop sobre el mismo pool/configuración.
    if reranker_name != "noop":
        noop = make_reranker("noop")
        report["paired_vs_noop"] = {
            config: paired_deltas(
                evaluate_pool(load_pool(config), queries, texts, noop), results
            )
            for config, results in by_config.items()
        }
    (out_dir / "metrics.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reranker", choices=["noop", "lexical", "onnx-minilm"], required=True)
    parser.add_argument("--dataset", type=Path, default=DATASET_DEV)
    parser.add_argument("--model-path", type=Path, default=DEFAULT_MODEL_PATH)
    args = parser.parse_args(argv)
    report = run(args.reranker, dataset_path=args.dataset, model_path=args.model_path)
    print(json.dumps(report["configs"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
