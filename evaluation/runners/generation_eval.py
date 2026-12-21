"""Runner de evaluación de generación.

Por defecto NO llama a ningún proveedor: recupera contexto con el índice local,
construye los prompts y estima el presupuesto de tokens. El modo ``--execute``
requiere autorización y una clave de Groq; no se ejecutó en esta fase.

Uso:
    uv run python evaluation/runners/generation_eval.py \
        --dataset evaluation/datasets/dev.jsonl \
        --collection eval_baseline_demo_v1 \
        --postgres-url postgresql+psycopg_async://postgres@127.0.0.1:55433/rag_test_real \
        --output reports/experiments/generation_budget_v1
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
for entry in (ROOT_DIR, ROOT_DIR / "backend"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from app.application.chat_service import SYSTEM_PROMPT, ChatService
from app.config.settings import RAG_TOP_K
from app.llm.providers.groq import GroqProvider
from app.rag.retriever import PostgresRetriever
from evaluation.dataset.loader import load_cases
from evaluation.metrics.generation import JUDGE_METRICS
from evaluation.runners.metadata import build_run_metadata, new_run_id

MAX_OUTPUT_TOKENS = 800
JUDGE_OUTPUT_TOKENS = 60


def estimate_tokens(text_value: str) -> int:
    """Aproximación: 4 caracteres por token. No sustituye al tokenizer real."""

    return max(1, math.ceil(len(text_value) / 4))


def build_context(chunks: list[Any]) -> str:
    return "\n\n---\n\n".join(chunk.text for chunk in chunks)


def estimate_case(case: Any, chunks: list[Any]) -> dict[str, Any]:
    context = build_context(chunks)
    input_text = f"{SYSTEM_PROMPT}\nCONTEXTO DOCUMENTAL:\n{context}\n{case.query}"
    input_tokens = estimate_tokens(input_text)
    judge_input = estimate_tokens(case.query + (case.reference_answer or "") + context) + 400
    return {
        "task_id": case.task_id,
        "category": case.category,
        "chunks": len(chunks),
        "input_tokens": input_tokens,
        "output_tokens": MAX_OUTPUT_TOKENS,
        "judge_input_tokens_per_metric": judge_input,
        "judge_output_tokens_per_metric": JUDGE_OUTPUT_TOKENS,
    }


async def run(args: argparse.Namespace) -> int:
    cases = [case for case in load_cases(args.dataset) if case.answerability == "answerable"]
    if args.limit:
        cases = cases[: args.limit]

    retriever = PostgresRetriever(
        connection_string=args.postgres_url,
        collection_name=args.collection,
        ollama_base_url=args.ollama_base_url,
        embedding_model=args.embedding_model,
    )
    estimates: list[dict[str, Any]] = []
    try:
        for case in cases:
            chunks = await retriever.retrieve(case.query, limit=RAG_TOP_K)
            estimates.append(estimate_case(case, chunks))
    finally:
        await retriever.close()

    total_input = sum(item["input_tokens"] for item in estimates)
    total_output = sum(item["output_tokens"] for item in estimates)
    judge_input = sum(item["judge_input_tokens_per_metric"] for item in estimates) * len(JUDGE_METRICS)
    judge_output = (
        sum(item["judge_output_tokens_per_metric"] for item in estimates) * len(JUDGE_METRICS)
    )

    run_id = new_run_id(ROOT_DIR)
    output_dir = args.output or (ROOT_DIR / "reports" / "experiments" / run_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    budget = {
        "run_id": run_id,
        "cases": len(estimates),
        "token_estimator": "ceil(caracteres / 4); aproximación, no tokenizer real",
        "generation": {
            "input_tokens": total_input,
            "output_tokens": total_output,
            "total_tokens": total_input + total_output,
        },
        "judge": {
            "metrics": list(JUDGE_METRICS),
            "input_tokens": judge_input,
            "output_tokens": judge_output,
            "total_tokens": judge_input + judge_output,
        },
        "grand_total_tokens": total_input + total_output + judge_input + judge_output,
        "cost_note": (
            "El coste monetario requiere el precio vigente de Groq; no se inventa. "
            "Multiplicar los tokens por la tarifa actual de entrada/salida."
        ),
        "per_case": estimates,
        "executed": False,
    }
    metadata = build_run_metadata(
        root=ROOT_DIR,
        dataset_version=args.dataset_version,
        corpus_version=args.corpus_version,
        index_version=None,
        embedding_model=args.embedding_model,
        embedding_base_url=args.ollama_base_url,
        retrieval_configuration={"top_k": RAG_TOP_K, "collection": args.collection},
        generation_configuration={
            "provider": "groq",
            "model": "openai/gpt-oss-120b",
            "temperature": 0.2,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "executed": False,
        },
    )
    (output_dir / "run_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_dir / "generation_budget.json").write_text(
        json.dumps(budget, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: budget[k] for k in ("cases", "generation", "judge", "grand_total_tokens")}, indent=2))

    if args.execute:
        if not args.authorized:
            print(
                "ERROR: --execute requiere --authorized y autorización explícita de gasto.",
                file=sys.stderr,
            )
            return 2
        provider = GroqProvider()
        execution_retriever = PostgresRetriever(
            connection_string=args.postgres_url,
            collection_name=args.collection,
            ollama_base_url=args.ollama_base_url,
            embedding_model=args.embedding_model,
        )
        service = ChatService(provider, execution_retriever)
        try:
            for case in cases:
                result = await service.ask(case.query)
                print(f"{case.task_id}: {result.answer[:80]}")
        finally:
            await provider.close()
            await execution_retriever.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Presupuesto/evaluación de generación.")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--dataset-version", default="1.0.0")
    parser.add_argument("--corpus-version", default="demo-2026-12-20.3")
    parser.add_argument("--collection", required=True)
    parser.add_argument("--postgres-url", required=True)
    parser.add_argument("--ollama-base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--embedding-model", default="nomic-embed-text")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Llama realmente al LLM (requiere autorización y presupuesto).",
    )
    parser.add_argument("--authorized", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    return asyncio.run(run(build_parser().parse_args(argv)))


if __name__ == "__main__":
    raise SystemExit(main())
