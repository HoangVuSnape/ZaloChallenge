---
id: "01_inference_model_candidates"
title: "Inference model candidates and parameter budgets"
category: "research"
status: "draft"
last_updated: "2026-11-10"
author: "OpenAI Codex"
model: "openai-codex/gpt-6.1-terra"
role: "Researcher"
tags:
  - research
  - inference
  - models
  - text-to-sql
  - vietnamese
---

# Inference model candidates and parameter budgets

## Objective and rules

Shortlist models for Vietnamese question understanding, planning, DuckDB SQL and helper calls, without choosing a final model. The [competition rules](../00_reviews/Rule_submission.md) require public weights **before 2026-10-26**, a licence permitting use, at most **15,000,000,000 total inference parameters** including every MoE expert and every separately used model, offline execution, and six hours including loading on two 32 GB RTX 5090s. Quantization does not reduce the parameter count. Use greedy decoding and check reproducibility. Non-commercial licences are excluded. See the [normalizer survey](vi_normalization_models.md) for diacritic and spelling candidates.

## Hub inventory

Each model link opens the model card; the adjacent **API** link owns the licence metadata and exact `safetensors.total`. **History** links the commit list used for dates. Full SHAs below are latest `main` when checked, not automatically competition-safe pins. The first-weight date is the earliest commit whose revision tree contains a weight file, not the repository creation date; for sharded models it is the first shard, so availability of the complete checkpoint still needs checking. UTC dates. A licence tag is not a legal review; check upstream terms, derivative provenance and actual deployed files. **OK** means preliminary metadata screen, not a performance recommendation; **check** means do not assume eligibility. Where the latest commit is after the cutoff, pin and verify an earlier eligible weight/config/tokenizer revision instead.

| Model / Hub id | Parameters | Licence | First weight | Latest revision SHA / date | Rule status |
|---|---:|---|---|---|---|
| [Qwen/Qwen3-14B](https://huggingface.co/Qwen/Qwen3-14B) · [API](https://huggingface.co/api/models/Qwen/Qwen3-14B) · [history](https://huggingface.co/api/models/Qwen/Qwen3-14B/commits/main) | 14,768,307,200 | Apache-2.0 | 2025-04-28 | `40c069824f4251a91eefaf281ebe4c544efd3e18` / 2025-07-26 | OK |
| [Qwen/Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) · [API](https://huggingface.co/api/models/Qwen/Qwen3-8B) · [history](https://huggingface.co/api/models/Qwen/Qwen3-8B/commits/main) | 8,190,735,360 | Apache-2.0 | 2025-04-28 | `b968826d9c46dd6066d109eabc6255188de91218` / 2025-07-26 | OK |
| [Qwen/Qwen2.5-Coder-14B-Instruct](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct) · [API](https://huggingface.co/api/models/Qwen/Qwen2.5-Coder-14B-Instruct) · [history](https://huggingface.co/api/models/Qwen/Qwen2.5-Coder-14B-Instruct/commits/main) | 14,770,033,664 | Apache-2.0 | 2024-11-06 | `aedcc2d42b622764e023cf882b6652e646b95671` / 2025-01-12 | OK |
| [Qwen/Qwen2.5-14B-Instruct](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct) · [API](https://huggingface.co/api/models/Qwen/Qwen2.5-14B-Instruct) · [history](https://huggingface.co/api/models/Qwen/Qwen2.5-14B-Instruct/commits/main) | 14,770,033,664 | Apache-2.0 | 2024-09-16 | `cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8` / 2024-09-25 | OK |
| [microsoft/phi-4](https://huggingface.co/microsoft/phi-4) · [API](https://huggingface.co/api/models/microsoft/phi-4) · [history](https://huggingface.co/api/models/microsoft/phi-4/commits/main) | 14,659,507,200 | MIT | 2024-12-11 | `2db69c1c3e91a05d2c64a3185acfbaf36f744e25` / 2026-07-14 | OK |
| [google/gemma-3-12b-it](https://huggingface.co/google/gemma-3-12b-it) · [API](https://huggingface.co/api/models/google/gemma-3-12b-it) · [history](https://huggingface.co/api/models/google/gemma-3-12b-it/commits/main) | 12,187,325,040 | Gemma | not reported; gated history inaccessible | `96b6f1eccf38110c56df3a15bffe176da04bfd80` / 2025-03-21 | check: gated history and [Gemma terms](https://ai.google.dev/gemma/terms) |
| [mistralai/Mistral-Nemo-Instruct-2407](https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407) · [API](https://huggingface.co/api/models/mistralai/Mistral-Nemo-Instruct-2407) · [history](https://huggingface.co/api/models/mistralai/Mistral-Nemo-Instruct-2407/commits/main) | 12,247,782,400 | Apache-2.0 | 2024-07-17 | `04d8a90549d23fc6bd7f642064003592df51e9b3` / 2025-07-28 | OK |
| [deepseek-ai/DeepSeek-R1-Distill-Qwen-14B](https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B) · [API](https://huggingface.co/api/models/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B) · [history](https://huggingface.co/api/models/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B/commits/main) | 14,770,033,664 | MIT | 2025-01-20 | `1df8507178afcc1bef68cd8c393f61a886323761` / 2025-02-24 | OK; check base-model terms |
| [Qwen/Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) · [API](https://huggingface.co/api/models/Qwen/Qwen3-4B-Instruct-2507) · [history](https://huggingface.co/api/models/Qwen/Qwen3-4B-Instruct-2507/commits/main) | 4,022,468,096 | Apache-2.0 | 2025-08-05 | `cdbee75f17c01a7cc42f958dc650907174af0554` / 2025-09-17 | OK |
| [Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) · [API](https://huggingface.co/api/models/Qwen/Qwen3.5-9B) · [history](https://huggingface.co/api/models/Qwen/Qwen3.5-9B/commits/main) | 9,653,104,368 | Apache-2.0 | 2026-02-27 | `c202236235762e1c871ad0ccb60c8ee5ba337b9a` / 2026-03-02 | OK; multimodal checkpoint counted in full |
| [Qwen/Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) · [API](https://huggingface.co/api/models/Qwen/Qwen3.5-4B) · [history](https://huggingface.co/api/models/Qwen/Qwen3.5-4B/commits/main) | 4,659,865,088 | Apache-2.0 | 2026-02-27 | `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` / 2026-03-02 | OK; full checkpoint |
| [google/gemma-4-12B-it](https://huggingface.co/google/gemma-4-12B-it) · [API](https://huggingface.co/api/models/google/gemma-4-12B-it) · [history](https://huggingface.co/api/models/google/gemma-4-12B-it/commits/main) | 11,959,730,224 | Apache-2.0 | 2026-06-03 | `43c9d014b231474fa7212dbb48a762566c2b255d` / 2026-10-30 | check: latest post-cutoff; inspect earlier `707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7` / 2026-07-20 and [licence](https://ai.google.dev/gemma/docs/gemma_4_license) |
| [mistralai/Ministral-3-14B-Instruct-2512-BF16](https://huggingface.co/mistralai/Ministral-3-14B-Instruct-2512-BF16) · [API](https://huggingface.co/api/models/mistralai/Ministral-3-14B-Instruct-2512-BF16) · [history](https://huggingface.co/api/models/mistralai/Ministral-3-14B-Instruct-2512-BF16/commits/main) | 13,945,031,680 | Apache-2.0 | 2025-12-04 | `3cea74c1ebaf5ce5f5a2553de470e2ceab825142` / 2026-07-15 | OK; verify all formats and vision components counted |
| [mistralai/Ministral-3-8B-Instruct-2512](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512) · [API](https://huggingface.co/api/models/mistralai/Ministral-3-8B-Instruct-2512) · [history](https://huggingface.co/api/models/mistralai/Ministral-3-8B-Instruct-2512/commits/main) | 8,918,026,240 | Apache-2.0 | 2025-12-02 | `5b26027e7b19eeb4b7352e1fed3926375dd2cb4d` / 2026-07-15 | OK; verify vision components counted |
| [prism-ml/Ternary-Bonsai-2-9B-gguf](https://huggingface.co/prism-ml/Ternary-Bonsai-2-9B-gguf) · [API](https://huggingface.co/api/models/prism-ml/Ternary-Bonsai-2-9B-gguf) · [history](https://huggingface.co/api/models/prism-ml/Ternary-Bonsai-2-9B-gguf/commits/main) | not reported; ≈8.95B language + ≈0.46B vision, card's architecture estimates, not exact | Apache-2.0 | 2026-10-15 | `82265ccc78ddaac4700286a35e9badcc32376dd9` / 2026-11-04 | check: latest post-cutoff, count and kernel; pre-cutoff `5b2abb02362efbed46bbe204014b02837778b2c2` includes GGUF files |

The hosted name `prism-ml/ternary-bonsai-2-9b` did not resolve as a public Hub model; the separate GGUF repository above did. Hub searches for Qwen 3.6 and 3.8 did not establish a qualifying official ≤15B release; catalogue labels alone are not weight evidence. [Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B), [Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B), and [gpt-oss-20b](https://huggingface.co/api/models/openai/gpt-oss-20b) exceed the cap including all experts; 3.6/3.8 hosted names are not proof of a distinct downloadable checkpoint.

### SQL specialists

These are alternative mains or specialist components, not free additions to a main model's budget.

| Model / Hub id | Parameters | Licence | First weight | Latest revision SHA / date | Rule status |
|---|---:|---|---|---|---|
| [XGenerationLab/XiYanSQL-QwenCoder-14B-2504](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-14B-2504) · [API](https://huggingface.co/api/models/XGenerationLab/XiYanSQL-QwenCoder-14B-2504) · [history](https://huggingface.co/api/models/XGenerationLab/XiYanSQL-QwenCoder-14B-2504/commits/main) | 14,770,033,664 | Apache-2.0 | 2025-05-08 | `ddf72719ac2e705b08472eb87df05a65b70f2935` / 2026-10-13 | OK |
| [XGenerationLab/XiYanSQL-QwenCoder-7B-2504](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-7B-2504) · [API](https://huggingface.co/api/models/XGenerationLab/XiYanSQL-QwenCoder-7B-2504) · [history](https://huggingface.co/api/models/XGenerationLab/XiYanSQL-QwenCoder-7B-2504/commits/main) | 7,615,616,512 | Apache-2.0 | 2025-04-28 | `afe320fcaf18bee342174b4e35e5a481ae93719f` / 2026-10-13 | OK |
| [seeklhy/OmniSQL-7B](https://huggingface.co/seeklhy/OmniSQL-7B) · [API](https://huggingface.co/api/models/seeklhy/OmniSQL-7B) · [history](https://huggingface.co/api/models/seeklhy/OmniSQL-7B/commits/main) | 7,615,616,512 | Apache-2.0 | 2025-03-06 | `af4eed67f561bbeea555c017dae4b38b93bac2eb` / 2025-03-06 | OK; card says English/SQLite, not DuckDB |
| [Snowflake/Arctic-Text2SQL-R1-7B](https://huggingface.co/Snowflake/Arctic-Text2SQL-R1-7B) · [API](https://huggingface.co/api/models/Snowflake/Arctic-Text2SQL-R1-7B) · [history](https://huggingface.co/api/models/Snowflake/Arctic-Text2SQL-R1-7B/commits/main) | 7,615,616,512 | Apache-2.0 | 2025-05-22 | `2d73facaf7e15831d0b918d219e0d565f113f592` / 2025-05-29 | OK; card disclaims general text tasks |

### Embedders, rerankers and budgeted helpers

| Model / Hub id | Parameters | Licence | First weight | Latest revision SHA / date | Rule status |
|---|---:|---|---|---|---|
| [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) · [API](https://huggingface.co/api/models/BAAI/bge-m3) · [history](https://huggingface.co/api/models/BAAI/bge-m3/commits/main) | not reported; ≈568M, 2,271,145,830-byte fp32 `.bin` / 4, plus small heads; serialization overhead makes this approximate ([files](https://huggingface.co/api/models/BAAI/bge-m3/tree/main?recursive=true)) | MIT | 2024-01-28 (first head file; full encoder date not verified) | `5617a9f61b028005a4858fdac845db406aefb181` / 2024-07-03 | check full encoder release and exact count |
| [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) · [API](https://huggingface.co/api/models/intfloat/multilingual-e5-small) · [history](https://huggingface.co/api/models/intfloat/multilingual-e5-small/commits/main) | 117,654,272 | MIT | 2023-06-30 | `614241f622f53c4eeff9890bdc4f31cfecc418b3` / 2026-04-02 | OK |
| [intfloat/multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base) · [API](https://huggingface.co/api/models/intfloat/multilingual-e5-base) · [history](https://huggingface.co/api/models/intfloat/multilingual-e5-base/commits/main) | 278,044,162 | MIT | 2023-05-19 | `d128750597153bb5987e10b1c3493a34e5a4502a` / 2026-04-02 | OK |
| [Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) · [API](https://huggingface.co/api/models/Qwen/Qwen3-Embedding-0.6B) · [history](https://huggingface.co/api/models/Qwen/Qwen3-Embedding-0.6B/commits/main) | 595,776,512 | Apache-2.0 | 2025-06-03 | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` / 2026-04-20 | OK |
| [AITeamVN/Vietnamese_Embedding](https://huggingface.co/AITeamVN/Vietnamese_Embedding) · [API](https://huggingface.co/api/models/AITeamVN/Vietnamese_Embedding) · [history](https://huggingface.co/api/models/AITeamVN/Vietnamese_Embedding/commits/main) | 567,754,752 | Apache-2.0 | 2025-03-17 | `dea33aa1ab339f38d66ae0a40e6c40e0a9249568` / 2025-08-25 | OK; verify derivative provenance |
| [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) · [API](https://huggingface.co/api/models/BAAI/bge-reranker-v2-m3) · [history](https://huggingface.co/api/models/BAAI/bge-reranker-v2-m3/commits/main) | 567,755,777 | Apache-2.0 | 2024-03-16 | `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e` / 2024-06-24 | OK |
| [Qwen/Qwen3-Reranker-0.6B](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) · [API](https://huggingface.co/api/models/Qwen/Qwen3-Reranker-0.6B) · [history](https://huggingface.co/api/models/Qwen/Qwen3-Reranker-0.6B/commits/main) | 595,776,512 | Apache-2.0 | 2025-05-29 | `e61197ed45024b0ed8a2d74b80b4d909f1255473` / 2026-04-16 | OK |
| [nrl-ai/vn-spell-correction-base](https://huggingface.co/nrl-ai/vn-spell-correction-base) · [API](https://huggingface.co/api/models/nrl-ai/vn-spell-correction-base) · [history](https://huggingface.co/api/models/nrl-ai/vn-spell-correction-base/commits/main) | 225,950,976 | Apache-2.0 | 2026-04-30 | `ba1e57fc3bacdfb22bfa20b19db7182a6d1b0b6b` / 2026-08-16 | OK; see normalizer survey |
| [Qwen/Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) · [API](https://huggingface.co/api/models/Qwen/Qwen3-0.6B) · [history](https://huggingface.co/api/models/Qwen/Qwen3-0.6B/commits/main) | 751,632,384 | Apache-2.0 | 2025-04-28 | `c1899de289a04d12100db370d81485cdf75e47ca` / 2025-07-26 | OK; potential decision model, not validated |

## Task-matched published evidence

Each row is a distinct model and benchmark/setup. Scores are not reproduced and are **self-reported** when from the model provider. Dates are publication or release dates where stated, otherwise source access date; they are not implied run dates. No score is transferred between model variants. “No data found” means not found in consulted sources, not zero.

| Model | Benchmark and metric | Setup / date | Score | Source / self-reported? |
|---|---|---|---:|---|
| XiYanSQL-QwenCoder-14B-2504 | BIRD dev, accuracy; metric definition not specified in card | SQLite, M-Schema / release 2025 | 65.32% | [card](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-14B-2504), yes |
| XiYanSQL-QwenCoder-14B-2504 | BIRD dev, accuracy; metric definition not specified | SQLite, DDL / release 2025 | 60.17% | [card](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-14B-2504), yes |
| XiYanSQL-QwenCoder-7B-2504 | BIRD dev, accuracy; metric definition not specified | SQLite, M-Schema / release 2025 | 62.13% | [card](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-7B-2504), yes |
| XiYanSQL-QwenCoder-7B-2504 | BIRD dev, accuracy; metric definition not specified | SQLite, DDL / release 2025 | 57.43% | [card](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-7B-2504), yes |
| Arctic-Text2SQL-R1-7B | BIRD dev, execution accuracy | card does not specify decoding / 2025 | 68.9% | [card](https://huggingface.co/Snowflake/Arctic-Text2SQL-R1-7B), yes |
| Arctic-Text2SQL-R1-7B | BIRD test, execution accuracy | card does not specify decoding / 2025 | 68.5% | [card](https://huggingface.co/Snowflake/Arctic-Text2SQL-R1-7B), yes |
| Qwen3.5-9B | BFCL v4, aggregate score | card does not state decoding / accessed 2026-11-10 | 66.1 | [card](https://huggingface.co/Qwen/Qwen3.5-9B), yes |
| Qwen3.5-4B | BFCL v4, aggregate score | card does not state decoding / accessed 2026-11-10 | 50.3 | [9B card, separate 4B column](https://huggingface.co/Qwen/Qwen3.5-9B), yes |

Coverage by candidate, in the order SQL / Vietnamese VMLU or SEA-HELM / tool calling: Qwen3-14B, Qwen3-8B, Qwen2.5-Coder-14B-Instruct, Qwen2.5-14B-Instruct, phi-4, gemma-3-12b-it, Mistral-Nemo-Instruct-2407, DeepSeek-R1-Distill-Qwen-14B, Qwen3-4B-Instruct-2507, gemma-4-12B-it, both Ministral-3 candidates and Bonsai: **no data found / no data found / no data found**. Qwen3.5-9B and 4B: **no data found / no data found / BFCL above**. XiYanSQL 14B and 7B and Arctic: **BIRD above / no data found / no data found**. OmniSQL-7B: **no numeric data found / no data found / no data found** in its machine-readable [card](https://huggingface.co/seeklhy/OmniSQL-7B); its chart is not transcribed. The authors say it trains on BIRD and Spider training sets; dev results may not measure fully out-of-domain transfer.

BIRD execution accuracy measures agreement on benchmark database executions, not correct Vietnamese interpretation, DuckDB dialect, business rules, or answer formatting. [VMLU](https://aclanthology.org/2025.acl-long.563/) probes Vietnamese understanding, not this SQL workflow. BFCL measures function-call behavior on its harness, not reliable business decisions or end-to-end answers. Prompting, decoding, test versions, training overlap and schemas differ; these rows are not a merged ranking.

## Parameter budgets

All terms are the exact API counts above. Normalizer is 225,950,976, not rounded 226M. A distinct decision model counts even when loaded at a different time. No shared weights are assumed.

| Combination | Arithmetic and sum | Remaining under 15,000,000,000 | Status |
|---|---|---:|---|
| Qwen3-14B + normalizer | 14,768,307,200 + 225,950,976 = **14,994,258,176** | 5,741,824 | within cap |
| Qwen3-8B + normalizer + multilingual-e5-base + Qwen3-0.6B decision | 8,190,735,360 + 225,950,976 + 278,044,162 + 751,632,384 = **9,446,362,882** | 5,553,637,118 | within cap |
| Qwen3.5-9B + normalizer + Vietnamese_Embedding + Qwen3-0.6B decision | 9,653,104,368 + 225,950,976 + 567,754,752 + 751,632,384 = **11,198,442,480** | 3,801,557,520 | within cap |
| Qwen3-14B + multilingual-e5-base | 14,768,307,200 + 278,044,162 = **15,046,351,362** | −46,351,362 | **exceeds cap** |

## Runtime and deployment

- BF16/FP16 weights alone need two bytes per parameter: Qwen3-14B is 29,536,614,400 bytes, about 27.51 GiB, below 32 GiB on paper. This is a lower bound, not a fit claim: KV cache, context, activations, CUDA and allocator overhead also consume VRAM. The source of the parameter count is its [Hub API](https://huggingface.co/api/models/Qwen/Qwen3-14B); two GPUs do not combine into a single 64 GB address space without supported parallelism.
- Organizers specify [`vllm/vllm-openai:v0.10.1.1`](../00_reviews/Docker_guideline.md). The [Qwen3 card](https://huggingface.co/Qwen/Qwen3-14B) states vLLM ≥0.8.5 and documents tool calling; [XiYanSQL](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-14B-2504) states ≥0.7.2. Those minimum versions do **not** verify the image, 5090 kernels, parser, or complete pipeline. The Qwen3.5, Gemma 4, Ministral 3 and Bonsai architectures' support in that old image is **unverified**; do not infer it from general framework compatibility. Bonsai's [card](https://huggingface.co/prism-ml/Ternary-Bonsai-2-9B-gguf) requires special or sufficiently recent llama.cpp kernels.
- Qwen3's card explicitly warns that greedy decoding in thinking mode can repeat indefinitely. The assignment requires greedy regardless; compare thinking and non-thinking with hard output limits. Tool calling and structured JSON are not interchangeable; exact parser and constrained-output behavior in the organizer image is unverified. The card's example server must be local and its dependencies and weights bundled offline.

## Unknowns and minimum local evaluation

For the current diagram, the reproducible baseline is Qwen3-8B revision `b968826d9c46dd6066d109eabc6255188de91218`, optionally with `nrl-ai/vn-spell-correction-base` revision `ba1e57fc3bacdfb22bfa20b19db7182a6d1b0b6b`. Together they use 8,190,735,360 + 225,950,976 = **8,416,686,336** parameters, leaving **6,583,313,664**. This is an evaluation baseline, not a final selection: Vietnamese and SQL benchmark evidence above is missing, and normalization can alter names, amounts or meaning; assess protected spans and end-to-end benefit.

1. On the **training split only**, split by business before any prompt tuning or fine-tuning; hold out whole businesses. Evaluate the same held-out questions for each candidate using fixed prompts, schema representation, context limits, greedy decoding and answer checker. No competition public-test data.
2. Record paired end-to-end answer correctness and competition PA, with per-business paired differences and business-level bootstrap intervals; also SQL execution correctness, syntax/dialect errors, tool-call validity, abstention and formatting errors. Report sample counts and ambiguity.
3. Slice by unaccented text, teencode/typos, names/SKUs/numbers, dates/currency, joins and aggregations; compare raw vs guarded normalization and retrieval on/off. Keep all else fixed.
4. Measure load time, peak per-GPU VRAM, token counts, end-to-end latency and full-run wall time on the reference image/hardware, including all helpers. Repeat identical runs for reproducibility. Verify all checkpoint shards, earlier revision provenance, licences, count and offline dependencies before committing to a model.

> [!INFO] **Agent Attribution**
> Researched and written by **OpenAI Codex (openai-codex/gpt-6.1-terra)** on 2026-11-10 from the linked Hub APIs, model cards, benchmark papers and competition rules. No model was run and reported scores were not independently reproduced.
