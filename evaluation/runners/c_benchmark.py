"""Runner del benchmark del tutor de C (determinista, sin juez LLM).

Puntuación por caso:
- Cada grupo de `required_concepts` exige ≥1 alternativa (substring,
  sin distinción de mayúsculas) en la respuesta.
- Ningún `forbidden_claims` puede aparecer.
- `code_preserved`: si la respuesta incluye bloques de código, los
  índices `x[n]` del código de entrada no deben haber sido eliminados
  por el validador de citas cuando se usa ChatService (aquí se evalúa
  la respuesta cruda del proveedor).

Uso:
    uv run python evaluation/runners/c_benchmark.py [--provider fake|local|groq] [--limit N] [--validate-only]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
for entry in (ROOT_DIR, ROOT_DIR / "backend"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from app.diagnostics.cdiag import diagnose_c  # noqa: E402

CASES = ROOT_DIR / "evaluation" / "benchmark_c" / "cases.jsonl"
OUTPUT = ROOT_DIR / "reports" / "experiments" / "c_benchmark"
SYSTEM = (
    "Eres un tutor académico de C para estudiantes universitarios. Responde en "
    "español, con precisión técnica, distinguiendo errores verificados de "
    "conclusiones inferidas. No afirmes que un programa correcto tiene errores."
)


def load_cases() -> list[dict]:
    return [json.loads(line) for line in CASES.read_text(encoding="utf-8").splitlines() if line.strip()]


def validate_cases(cases: list[dict]) -> list[str]:
    problems: list[str] = []
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        problems.append("IDs duplicados")
    if len(cases) < 100:
        problems.append(f"Solo {len(cases)} casos (<100)")
    required = {
        "id", "category", "difficulty", "question", "expected_diagnosis",
        "required_concepts", "forbidden_claims", "evaluation_method",
        "human_validation_status",
    }
    for case in cases:
        missing = required - set(case)
        if missing:
            problems.append(f"{case.get('id')}: faltan {sorted(missing)}")
        if case.get("code") and case.get("evaluation_method") == "compile-ok":
            result = diagnose_c(case["code"])
            if not result.ok:
                problems.append(f"{case['id']}: marcado compile-ok pero no compila")
        if case.get("code") and case.get("evaluation_method") == "compile-error":
            result = diagnose_c(case["code"])
            if result.ok:
                problems.append(f"{case['id']}: marcado compile-error pero compila")
    return problems


def score_answer(case: dict, answer: str) -> dict:
    lowered = answer.lower()
    groups_ok = [
        any(alt.lower() in lowered for alt in group) for group in case["required_concepts"]
    ]
    forbidden_hits = [f for f in case["forbidden_claims"] if f.lower() in lowered]
    return {
        "id": case["id"],
        "category": case["category"],
        "difficulty": case["difficulty"],
        "passed": all(groups_ok) and not forbidden_hits,
        "concept_groups_ok": sum(groups_ok),
        "concept_groups_total": len(groups_ok),
        "forbidden_hits": forbidden_hits,
    }


async def main_async(args) -> int:
    cases = load_cases()
    problems = validate_cases(cases)
    if problems:
        print("Problemas de validación:")
        for problem in problems:
            print(f" - {problem}")
        if args.validate_only:
            return 1
    else:
        print(f"Validación OK: {len(cases)} casos")
        if args.validate_only:
            return 0

    from app.config.settings import Settings
    from app.llm.factory import build_llm_provider

    provider_name = args.provider or "fake"
    cfg = Settings(llm_provider=provider_name)
    provider = build_llm_provider(cfg)
    selected = cases[: args.limit] if args.limit else cases
    results = []
    started = time.perf_counter()
    try:
        for case in selected:
            user = case["question"]
            if case.get("code"):
                user += f"\n\n```c\n{case['code']}\n```"
            t0 = time.perf_counter()
            try:
                answer = await provider.generate(
                    [
                        {"role": "system", "content": SYSTEM},
                        {"role": "user", "content": user},
                    ]
                )
                latency = round((time.perf_counter() - t0) * 1000, 1)
                scored = score_answer(case, answer)
                scored["latency_ms"] = latency
                scored["answer_preview"] = re.sub(r"\s+", " ", answer)[:200]
            except Exception as exc:  # proveedor caído: caso fallido, no crash del runner
                scored = {
                    "id": case["id"], "category": case["category"],
                    "difficulty": case["difficulty"], "passed": False,
                    "concept_groups_ok": 0, "concept_groups_total": len(case["required_concepts"]),
                    "forbidden_hits": [], "error": exc.__class__.__name__,
                }
            results.append(scored)
    finally:
        await provider.close()
    passed = sum(r["passed"] for r in results)
    by_category: dict[str, dict] = {}
    for r in results:
        bucket = by_category.setdefault(r["category"], {"passed": 0, "total": 0})
        bucket["total"] += 1
        bucket["passed"] += int(r["passed"])
    payload = {
        "provider": provider_name,
        "cases_evaluated": len(results),
        "passed": passed,
        "pass_rate": round(passed / len(results), 4) if results else None,
        "duration_s": round(time.perf_counter() - started, 1),
        "by_category": by_category,
        "results": results,
        "note": "Validación humana pendiente en todos los casos; puntuación determinista por conceptos, sin juez LLM.",
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / f"results_{provider_name}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({k: payload[k] for k in ("provider", "cases_evaluated", "passed", "pass_rate", "duration_s")}, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--validate-only", action="store_true")
    return asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
