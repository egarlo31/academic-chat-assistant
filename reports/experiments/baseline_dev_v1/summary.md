# Retrieval baseline

- **run_id:** `20261221T061445Z_bb0d8bd0`
- **commit:** `4a83d67af545a8b680e387af818022f37b16bc34` (dirty=True)
- **code_hash:** `bb0d8bd017270235f9fd5deb8ae1a27d449a829d3ced96941b6aab0bdc73f70c`
- **dataset:** `evaluation/datasets/dev.jsonl`
- **corpus_version:** `demo-2026-12-20.3`
- **index_version:** `218ee8da1fdf`
- **embedding_model:** `nomic-embed-text`
- **collection:** `eval_baseline_demo_v1`
- **casos evaluados:** 64 · **omitidos (sin evidencia):** 17

## Métricas globales (media)

| Métrica | Chunk-level | Document-level |
|---|---:|---:|
| mrr | 0.37310887896825395 | 0.8541666666666666 |
| precision@1 | 0.296875 | 0.765625 |
| recall@1 | 0.2890625 | 0.765625 |
| hit@1 | 0.296875 | 0.765625 |
| ndcg@1 | 0.296875 | 0.765625 |
| precision@3 | 0.13020833333333331 | 0.3177083333333333 |
| recall@3 | 0.3828125 | 0.953125 |
| hit@3 | 0.390625 | 0.953125 |
| ndcg@3 | 0.3397512022865143 | 0.8798327739955403 |
| precision@5 | 0.10312500000000001 | 0.19062500000000002 |
| recall@5 | 0.5078125 | 0.953125 |
| hit@5 | 0.515625 | 0.953125 |
| ndcg@5 | 0.39084678761826025 | 0.8798327739955403 |
| precision@10 | 0.06406250000000001 | 0.09531250000000001 |
| recall@10 | 0.6171875 | 0.953125 |
| hit@10 | 0.625 | 0.953125 |
| ndcg@10 | 0.42672177021142077 | 0.8798327739955403 |

## Latencia de retrieval

- n=64 · mean=23.985 ms · p50=19.047 ms · p95=38.824 ms · p99=48.724 ms · max=63.305 ms

## Por categoría (chunk-level recall@10)

| Categoría | n | recall@10 | hit@10 |
|---|---:|---:|---:|
| arrays | 4 | 0.0 | 0.0 |
| code_interpretation | 4 | 0.75 | 0.75 |
| compilation_linking | 5 | 0.7 | 0.8 |
| compiler_extensions | 3 | 1.0 | 1.0 |
| contradictory_documentation | 1 | 1.0 | 1.0 |
| control_flow | 2 | 1.0 | 1.0 |
| data_types | 3 | 1.0 | 1.0 |
| debugging | 3 | 0.3333333333333333 | 0.3333333333333333 |
| dynamic_memory | 4 | 0.75 | 0.75 |
| functions | 3 | 0.6666666666666666 | 0.6666666666666666 |
| operators | 4 | 0.25 | 0.25 |
| pointers | 4 | 0.0 | 0.0 |
| preprocessor | 4 | 0.5 | 0.5 |
| standard_library | 5 | 1.0 | 1.0 |
| standards_compatibility | 6 | 1.0 | 1.0 |
| structs_unions | 4 | 0.25 | 0.25 |
| undefined_behavior | 5 | 0.6 | 0.6 |

## Casos sin acierto en top-3: 39

- `PTR-001` (pointers): recall@10=0.0
- `PTR-002` (pointers): recall@10=0.0
- `PTR-005` (pointers): recall@10=0.0
- `PTR-006` (pointers): recall@10=0.0
- `ARR-001` (arrays): recall@10=0.0
- `ARR-003` (arrays): recall@10=0.0
- `ARR-004` (arrays): recall@10=0.0
- `ARR-005` (arrays): recall@10=0.0
- `STU-001` (structs_unions): recall@10=0.0
- `STU-002` (structs_unions): recall@10=0.0
- `STU-003` (structs_unions): recall@10=0.0
- `OPE-001` (operators): recall@10=0.0
- `OPE-002` (operators): recall@10=0.0
- `OPE-004` (operators): recall@10=0.0
- `FUN-001` (functions): recall@10=0.0
- `FUN-002` (functions): recall@10=1.0
- `MEM-001` (dynamic_memory): recall@10=1.0
- `MEM-002` (dynamic_memory): recall@10=0.0
- `LIB-002` (standard_library): recall@10=1.0
- `LIB-005` (standard_library): recall@10=1.0
- `PRE-002` (preprocessor): recall@10=0.0
- `PRE-004` (preprocessor): recall@10=0.0
- `CMP-001` (compilation_linking): recall@10=0.5
- `CMP-002` (compilation_linking): recall@10=0.0
- `CMP-003` (compilation_linking): recall@10=1.0
- `CMP-004` (compilation_linking): recall@10=1.0
- `UB-002` (undefined_behavior): recall@10=0.0
- `UB-003` (undefined_behavior): recall@10=0.0
- `STD-002` (standards_compatibility): recall@10=1.0
- `STD-004` (standards_compatibility): recall@10=1.0
- `STD-005` (standards_compatibility): recall@10=1.0
- `EXT-001` (compiler_extensions): recall@10=1.0
- `EXT-002` (compiler_extensions): recall@10=1.0
- `CODE-001` (code_interpretation): recall@10=1.0
- `CODE-002` (code_interpretation): recall@10=1.0
- `CODE-005` (code_interpretation): recall@10=0.0
- `DBG-001` (debugging): recall@10=0.0
- `DBG-002` (debugging): recall@10=1.0
- `DBG-004` (debugging): recall@10=0.0
