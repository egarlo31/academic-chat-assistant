# Reranker Selection

- **Fase:** 3.1
- **Fecha:** 2026-12-21
- **Estado:** modelo seleccionado, **no descargado**. E11 requiere autorización de descarga.
- **Metadatos obtenidos de:** Hugging Face API y `config.json` públicos (sin descargar pesos).

---

## 1. Candidatos comparados

| Modelo | Licencia | Parámetros | Pesos | Longitud máx. | Arquitectura | Fuente |
|---|---|---:|---:|---:|---|---|
| `cross-encoder/ms-marco-MiniLM-L6-v2` | **Apache-2.0** | 22.7 M | 90.9 MB (ONNX int8 arm64: 23.2 MB) | 512 | BERT cross-encoder | HF API |
| `BAAI/bge-reranker-base` | MIT | 278 M | 1.11 GB | 514 | XLM-RoBERTa | HF API |
| `BAAI/bge-reranker-v2-m3` | Apache-2.0 | 568 M | 2.27 GB | 8,194 | XLM-RoBERTa | HF API |
| `Qwen/Qwen3-Reranker-0.6B` | Apache-2.0 | 596 M | 1.19 GB | 40,960 | Qwen3 | HF API |

## 2. Comparación técnica

| Criterio | MiniLM-L6-v2 | bge-base | bge-v2-m3 | Qwen3-0.6B |
|---|---|---|---|---|
| Idiomas | Orientado a inglés (model card a revisar) | No verificado | Multilingüe según model card | Multilingüe según model card |
| Memoria de pesos | ~91 MB | ~1.1 GB | ~2.3 GB | ~1.2 GB |
| Runtime | ONNX Runtime o PyTorch | PyTorch | PyTorch | PyTorch |
| macOS / Apple Silicon | ONNX arm64 disponible; PyTorch CPU/MPS | PyTorch CPU/MPS | PyTorch CPU/MPS | PyTorch CPU/MPS |
| MLX | Sin implementación oficial | Sin implementación oficial | Sin implementación oficial | Sin implementación oficial |
| Latencia esperada | La menor por tamaño, **no medida** | Mayor | Mayor | Mayor |
| Facilidad de integración | Alta (ONNX ligero o `CrossEncoder`) | Media | Media | Media |
| Ventaja principal | Coste mínimo | Equilibrio | Multilingüe + contexto largo | Multilingüe moderno |

No se afirma ninguna latencia ni consumo de RAM medido: no se ejecutó ningún modelo.

## 3. Modelo seleccionado

**`cross-encoder/ms-marco-MiniLM-L6-v2`**

Razones:

1. Es el más ligero (22.7 M parámetros, 90.9 MB fp32; 23.2 MB en ONNX int8 arm64), compatible con un portátil Apple Silicon.
2. Licencia Apache-2.0, permisiva.
3. Longitud máxima 512 suficiente para consulta (~50 tokens) + chunk de 1000 caracteres (~250 tokens).
4. Existe variante ONNX que evita instalar PyTorch completo.
5. Es el candidato adecuado para un primer experimento acotado; si no mejora, no se justifica subir a modelos de 1-2 GB.

Riesgo principal: está orientado a inglés y las consultas son en español, aunque el corpus es inglés. Si el resultado es pobre, `bge-reranker-v2-m3` sería el siguiente candidato multilingüe (2.27 GB), previa autorización.

## 4. Requisitos antes de descargar

| Recurso | Tamaño | Nota |
|---|---:|---|
| Pesos MiniLM fp32 | 90.9 MB | `model.safetensors` |
| ONNX int8 arm64 | 23.2 MB | Alternativa ligera |
| Runtime ONNX | No verificado | `onnxruntime` + tokenizer |
| Runtime PyTorch | No verificado (gran tamaño) | `sentence-transformers` instala torch |
| Modelo descargado | 1 modelo | No se descargan varios |

**No se descargó nada.** La descarga requiere autorización explícita; E11 no puede ejecutarse hasta entonces.

## 5. Plan de E11 cuando se autorice

1. Instalar el runtime elegido (preferencia: ONNX Runtime por tamaño).
2. Descargar solo MiniLM y verificar su SHA-256.
3. Medir latencia de reranking en frío y en caliente, y memoria RSS.
4. Evaluar dense, RRF10 y RRF60 con pools 10/20/50 y top-k final 3/5/10.
5. Registrar retrieval, reranking y latencia total por separado.
6. Comparar con las configuraciones sin reranking usando bootstrap pareado.
7. Reportar el techo teórico (0.781 Hit@3) como cota, no como resultado.

## 6. Limitaciones

- Idiomas no verificados en esta fase.
- Latencia y memoria desconocidas hasta la descarga.
- No se evaluó MLX.
- La calidad del reranker en consultas en español sobre documentos en inglés es una incógnita.
