---
id: "01_model_decision"
title: "Lựa chọn model cho DataMate: kết luận, bằng chứng, danh mục và kế hoạch thực nghiệm"
category: "research"
status: "active"
last_updated: "2026-11-14"
author: "Claude Code"
model: "anthropic/claude-sonnet-5-5"
role: "Researcher"
source_ref: "Gộp 5 tài liệu cũ: 01_inference_model_candidates (Codex, 11-10), 02_system_one_decision_models (Claude Fable 5.2, 11-10), 04_model_selection_log (Antigravity, 11-11), 05_model_benchmark_context_conclusion (Claude Code, 11-11), 06_hf_skills_deep_research_update (omp, 11-11)"
tags: [research, models, model-selection, benchmark, context-window, vllm, decision-model, selection-log]
---

# Lựa chọn model cho DataMate

Tài liệu duy nhất về chọn model. Thay thế năm tài liệu cũ (xem `source_ref`; bản gốc có trong lịch sử git, mốc trước commit gộp). Phần chọn **phương pháp** (bỏ phiếu theo kết quả thực thi, cắt Phase 1) nằm ở [07_paper_research.md](07_paper_research.md); khi hai tài liệu khác nhau thì 07 mới hơn (ngày 2026-11-14).

Mọi con số benchmark là của nguồn trích dẫn (tự báo cáo hoặc độc lập, có ghi rõ). **Chưa chạy inference end-to-end trên RTX 5090; chưa có model nào ở trạng thái `ACCEPTED`.**

## 1. Kết luận

> [!WARNING] **Cập nhật 2026-11-14: thay các mục 1, 2, 5, 6, 7 dưới đây.** Lý do đầy đủ và dẫn chứng ở [07 mục 10](07_paper_research.md#10-chiến-lược-chốt-và-lý-do-thay-đổi-để-báo-cáo-team).
>
> - **Chỉ dùng một LLM lúc suy luận.** Đường trả lời của team (ADR 0004: metric query có ràng buộc + compiler tất định trên gold) không còn chỗ cho model phụ. Mọi lượt gọi (sinh query, k lượt bỏ phiếu, lượt sửa) dùng cùng model, nên không tốn thêm tham số.
> - **Model chính: `Qwen/Qwen3-14B`** trên base image BTC `vllm/vllm-openai:v0.10.1.1`; **`Qwen/Qwen3-8B` là mốc an toàn**. Chọn giữa hai model bằng PA và giây/câu đo ở ticket answer-path 17. Phải kiểm số tham số chính xác của 14B trong `config` (khoảng 14,77B, suy từ §6).
> - **Qwen3.5-9B không còn là đích nộp:** cần tự nâng base image lên vLLM ≥ 0.17 và chặn token CJK. Lợi thế SEA-HELM đo tiếng Việt chung, chưa chứng minh chuyển thành PA khi LLM chỉ chọn trong `enum`. Chỉ xét lại nếu team đã có image vLLM mới chạy ổn trên RTX 5090.
> - **Lý do loại Qwen3-8B ở mục 2 không còn đúng:** ADR 0004 giữ context dưới ~4k token và không đưa bảng thô vào prompt, nên không chạm trần 32K.
> - **Bỏ decision gate (d3-mini và mọi gate 4B):** việc này do hard abstain tất định và calibrator logistic đảm nhận (`runtime/calibrator.py`, ticket answer-path 13). E3 sẽ không chạy trước 16/11.
> - **Bỏ normalizer ML và embedder/reranker** khỏi image (mục 6, 7 vẫn đúng hướng; nay chốt là không dùng).
>
> Các mục 3–9 bên dưới giữ làm hồ sơ khảo sát. Bảng tổ hợp ở §6 chỉ còn giá trị tham khảo.

1. **Model chính đích: `Qwen/Qwen3.5-9B`** (Apache-2.0, 9.653.104.368 tham số, phát hành 2026-03-02, rev `c202236235762e1c871ad0ccb60c8ee5ba337b9a`).
   - #1 trong nhóm ≤ 15B trên SEA-HELM tiếng Việt: 71,93 (cao hơn Qwen3-32B 70,73 và Llama-3.3-70B 68,35).
   - Context native 262.144; KV cache chỉ 32 KiB/token (1–2 GiB ở 32K–64K, BF16).
   - BFCL v4 66,1; TAU2-Bench 79,1. Trọng số BF16 17,98 GiB, chạy trên 1 GPU; còn dư 5,347B tham số.
   - **Điều kiện:** nâng image Docker lên vLLM ≥ v0.17.0 hỗ trợ `sm_120` (đã xác nhận đến v0.32.0) và chặn token CJK (22,30% vocab).
2. **Mốc 0 dựng pipeline: `Qwen/Qwen3-8B`** (8.190.735.360, rev `b968826d9c46dd6066d109eabc6255188de91218`) chạy ngay trên `vllm/vllm-openai:v0.10.1.1`. Không nên nộp cuối: kém Qwen3.5-9B 3,76 điểm SEA-HELM VI (7,50 ở Instruction Following), context 32.768/40.960 đã chạm trần ở business rộng nhất (18.693 token tĩnh ở `biz_119` chưa tính vòng sửa lỗi).
3. **Đối chứng độc lập:** `google/gemma-4-12B-it` ghim rev `707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7` (2026-07-20, 11,96B). #2 SEA-HELM VI (69,90), ít CJK nhất (7,84%), nhưng NLU tiếng Việt kém 5,44 điểm, 22,28 GiB BF16 (cần TP=2), còn dư 3,04B, bản trước cutoff còn 210 glitch tokens, cần vLLM ≥ v0.23.0.
4. **Fine-tune Text-to-SQL cộng đồng tiếng Việt: loại toàn bộ** (thiếu benchmark, card rỗng, lệch sang ViText2SQL, hoặc vi phạm cutoff/trần). Ngoại lệ duy nhất để thử ở E2: `feyninc/sqrl-9b` (BIRD-dev 66,6% pass@1 / 69,8% vote@8), nhưng phải kiểm nguy cơ mất tiếng Việt.
5. **Decision gate (System One) là tùy chọn, mặc định không dùng.** 07 đề xuất policy = tỷ lệ đồng thuận giữa N ứng viên (+ log-prob), có thể bỏ d3-mini và trả lại ~4,5B. Chỉ giữ model 4B nếu thắng PA trên holdout train (E3).
6. **Normalizer ML: không dùng mặc định.** Rules + từ điển + entity linking (0B) giữ nghĩa 12/12 câu review, trong khi hai seq2seq nhỏ làm hỏng nghĩa 4–7/12.
7. **Retrieval:** lexical/BM25/RapidFuzz (0B) trước; embedder chỉ khi catalog + rule cards vượt 80% context.

> [!NOTE]
> **Điểm lệch cần thống nhất với 07.** Bản 05 cũ khuyên không bật self-consistency nhiều mẫu mặc định (theo Beskorovainyi, 5 mẫu không tăng EX, tốn 5× token). 07 đề xuất sinh N ứng viên và bỏ phiếu theo **kết quả thực thi** (Samsung, DeepEye-SQL, ReFoRCE, Query and Conquer). Hai kết luận chưa được đo trên DataMate; quyết định theo holdout train, đo cả giây/câu.

## 2. Ràng buộc cứng (vi phạm = loại ngay)

Theo [Official_competition_rules.md](../00_reviews/Official_competition_rules.md), [Official_competition_rules.md](../00_reviews/Official_competition_rules.md), [Official_competition_rules.md](../00_reviews/Official_competition_rules.md):

1. **Cutoff:** weights công khai trước 2026-10-26 UTC. Nếu `main` có commit sau mốc, ghim SHA trước mốc và kiểm đủ shard.
2. **Licence:** loại `CC-BY-NC-*`, custom NC, copyleft, licence thiếu hoặc `other` chưa xác minh.
3. **15B tham số:** tổng trên **mọi** model dùng lúc suy luận (LLM, decision, normalizer, embedder, reranker), kể cả không nạp đồng thời; gồm mọi MoE expert, vision encoder, readout rời. Quantization không giảm số tham số.
4. **Offline, phần cứng:** không mạng; image ≤ 100 GB; ~500 câu ≤ 6 giờ gồm nạp model (~40 s/câu); 2 × RTX 5090 32 GB (Blackwell `sm_120`, CUDA ≥ 12,8).
5. **Tái lập:** greedy, seed và batch cố định; |ΔPA| ≤ 0,03 giữa hai lần chạy.

Trạng thái dùng trong tài liệu (khớp `models/manifest.toml`, [ADR 0002](../adr/0002_model_registry_and_selection.md)): `ACCEPTED` (`selected`: qua hard gate và thắng bài đấu đôi trên holdout train), `BASELINE_CANDIDATE`, `CANDIDATE`, `REJECTED` (giữ bản ghi để khỏi thử lại).

## 3. Runtime và hạ tầng

**Tương thích vLLM** (đọc `registry.py` các release, 2026-11-11):

| Kiến trúc | Model | v0.10.1.1 (image BTC) | v0.32.0 (2026-10-18) |
|---|---|:---:|:---:|
| `Qwen3ForCausalLM` | Qwen3-8B/14B/4B/0.6B | Có | Có |
| `Qwen2ForCausalLM` | XiYanSQL, Qwen2.5-Coder, DeepSeek-R1-Distill | Có | Có |
| `Mistral3ForConditionalGeneration` | Ministral-3-8B/14B | Có | Có |
| `Gemma3ForConditionalGeneration`, `Phi3ForCausalLM` | gemma-3-12b-it, phi-4 | Có | Có |
| `Qwen3_5ForConditionalGeneration` | Qwen3.5-9B/4B, d3-mini, Quyet-Medium, OneJev, KnowLine | **Không** | Có |
| `Gemma4UnifiedForConditionalGeneration` | gemma-4-12B-it | **Không** | Có |

Dùng Qwen3.5 hoặc Gemma 4 qua vLLM thì bắt buộc nâng base image (hoặc chạy `transformers==5.17.0` + `trust_remote_code` riêng, `batch_size = 1`, vendor code). Qwen3.5-9B có xác nhận thực tế trên RTX 5090 với `vllm-openai:nightly` (v0.17+), lỗi `causal_conv1d_update` ([vllm#34571](https://github.com/vllm-project/vllm/issues/34571)): giảm `--max-cudagraph-capture-size`. Cần smoke test `xgrammar`, `--language-model-only`, `NCCL_P2P_DISABLE=1` trên image mới.

**VRAM và KV cache** (đọc `config.json`, BF16):

| | Qwen3-8B | Qwen3.5-9B | gemma-4-12B-it | Qwen3-14B |
|---|---|---|---|---|
| Trọng số | 15,26 GiB | 17,98 GiB | 22,28 GiB | 27,51 GiB |
| Attention | 36 lớp full GQA | 24 Gated DeltaNet + 8 full (`kvH=4, d=256`) | 40 sliding (1024) + 8 full | 40 full GQA |
| KV/token | 144 KiB | 32 KiB + state cố định | 64 KiB + sliding | 160 KiB |
| KV ở 32K / 64K | 4,50 / 9,00 GiB | **1,00 / 2,00 GiB** (FP8: 0,5 / 1,0) | 2,00 / 4,00 GiB | 5,00 / 10,00 GiB |
| Vừa 1 GPU 32 GB | Có | Có (dư ~12 GiB) | Chật, nên TP=2 hoặc FP8 KV | Rủi ro OOM, bắt buộc TP=2 |

Qwen3.5-9B tách theo header safetensors: 8,954B LLM + 0,456B visual + 0,243B MTP drafter; quy chế vẫn tính đủ 9,653B. Qwen3.5-4B: 4,660B (4,206B LLM, 0,334B visual, 0,121B MTP).

## 4. Bằng chứng định lượng

Không gộp điểm khác harness thành một bảng xếp hạng.

### 4.1 Tiếng Việt: SEA-HELM VI (snapshot 2026-09-18, maintainer-run độc lập, 58 model)

| Hạng | Model | Size | VI Overall | Inst. Follow | Knowledge | NLR | NLU | Cultural |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | *gemma-4-31B-it (>15B)* | 31B | 77,09 | 96,21 | 84,11 | 77,20 | 68,11 | 75,32 |
| 4 | *Qwen3.6-27B (>15B)* | 27B | 76,12 | 94,40 | 83,69 | 79,22 | 71,71 | 75,69 |
| 11 (#1 ≤15B) | **Qwen3.5-9B** | 9B | **71,93** | 92,18 | 76,64 | 73,13 | **69,28** | 66,52 |
| 14 | *Qwen3-32B (>15B)* | 32B | 70,73 | 84,62 | 74,30 | 71,01 | 65,32 | 72,34 |
| 17 (#2 ≤15B) | gemma-4-12B-it | 12B | 69,90 | 93,42 | 77,63 | 74,54 | 63,84 | 59,49 |
| 19 | Qwen3-14B | 14B | 69,07 | 87,64 | 70,83 | 70,66 | 68,52 | 67,24 |
| 20 | Qwen3.5-4B | 4B | 68,97 | 90,90 | 70,37 | 69,58 | 66,81 | 66,03 |
| 22 | *Llama-3.3-70B (>15B)* | 70B | 68,35 | — | — | — | — | — |
| 23 | Qwen3-8B | 8B | 68,17 | 84,68 | 67,65 | 69,16 | 68,20 | 71,87 |
| 28 | gemma-3-12b-it | 12B | 66,40 | 84,20 | 55,07 | 73,83 | 64,76 | 69,65 |
| 29 | Qwen-SEA-LION-v4-8B-VL | 8B | 65,87 | 89,63 | 55,57 | 64,84 | 70,38 | 71,11 |
| 35 | Gemma-SEA-LION-v3-9B-IT | 9B | 63,82 | 81,65 | 49,16 | 64,39 | 70,69 | 64,76 |
| 42 / 45 / 51 | Llama-SEA-LION-v3.5-8B-R / v3-8B-IT / Llama-3.1-8B | 8B | 60,66 / 57,20 / 44,63 | | | | | |

`Qwen3.5-9B` là model ≤ 15B duy nhất > 71 điểm (CI 95% [70,42; 73,42]). So Qwen3-8B: +3,76 overall, +7,50 Inst. Follow, +8,99 Knowledge, +3,97 NLR. So gemma-4-12B: +2,03 overall, +5,44 NLU, +7,03 Cultural; gemma nhỉnh hơn ở NLR (+1,41) và Inst. Follow (+1,24). Không có trên SEA-HELM: Ministral-3, phi-4, Qwen3-4B-Instruct-2507, XiYanSQL, Arctic-Text2SQL. Các model SEA fine-tune đời 2024–2025 đều bị vượt; Gemma-SEA-LION-v3 có `max_position_embeddings` 8.192, Sailor2 4.096 (không chứa nổi `rulebook.md`).

Qwen3 Technical Report (arXiv 2505.09388, Table 33, tự báo cáo, tiếng Việt: MLogiQA, INCLUDE, MT-AIME24, PolyMath): thinking trung bình 14B 66,1 / 8B 63,5 / 4B 58,6; non-thinking 43,2 / 38,4 / 38,3. Thinking hơn non-thinking khoảng 25 điểm nhưng chậm hơn.

### 4.2 Text-to-SQL (tiếng Anh, SQLite)

| Nguồn | Model | Thiết lập | BIRD dev EX | Ghi chú |
|---|---|---|---:|---|
| Độc lập, Beskorovainyi [2606.29733](https://www.alphaxiv.org/abs/2606.29733) | Qwen2.5-Coder-7B | Zero-shot greedy, schema tối giản; base → +self-correction | 42,63 → **46,54** | Self-correction +1,3 đến +3,9 (p < 0,015); schema linking không giúp (thậm chí −4,2); self-consistency 5 mẫu −0,07 và tốn 5× token |
| Cùng nguồn | Qwen2.5-Coder-14B | Như trên | 52,02 → **53,52** | 7B → 14B: +9,39 |
| Tự báo cáo ([OmniSQL](https://arxiv.org/pdf/2503.02240), [Arctic-R1](https://arxiv.org/pdf/2505.20315)) | OmniSQL-7B / 14B | DDL + sample rows, greedy | 63,9 / 64,2 | Chuyên Anh/SQLite |
| Tự báo cáo | Arctic-Text2SQL-R1-7B / 14B | Greedy | 68,9 / 70,1 (test 68,5 / 70,0) | Card từ chối tác vụ văn bản chung |
| Tự báo cáo | XiYanSQL-QwenCoder 14B / 7B-2504 | M-Schema / DDL | 65,32 / 60,17; 62,13 / 57,43 | Anh + SQLite |
| Tự báo cáo | `Qwen3.5-9B` base → `feyninc/sqrl-9b` | Agentic `<sql>` probe, temp 0,7 | ~56 → **66,6** (vote@8 **69,8**) | Chaoqi31 báo Qwen3.5-9B base greedy agentic 44,98% BIRD-dev |
| Tự báo cáo, HarnessSQL [2610.12274](https://arxiv.org/abs/2610.12274) | Qwen3-8B | One-shot vs harness 4 công cụ (`list_tables`, `schema`, `exec`, `submit`); Spider2.0-SQLite | 2,2% → 15,5% | Context 8K → 32K: 27,4% → 45,2%; bỏ lượt tự sửa: −2,2% |
| Tự báo cáo | gemma-4-12B-it, Ministral-3-8B, phi-4 | — | không có số | |

BIRD EX đo khớp kết quả thực thi trên benchmark, không đo hiểu tiếng Việt, dialect DuckDB, luật nghiệp vụ hay format đáp án.

### 4.3 Context dài, agent, coding (model card / technical report, tự báo cáo)

| Model | Context native | Long-context | BFCL | TAU2 | LiveCodeBench | Ghi chú thinking |
|---|---|---|---:|---:|---:|---|
| Qwen3.5-9B | 262.144 (YaRN 1,01M) | AA-LCR 63,0; LongBench v2 55,2 | 66,1 (v4) | 79,1 | 65,6 (v6) | Mặc định `<think>`, tắt bằng `enable_thinking=False`; không cấm greedy như Qwen3 |
| gemma-4-12B-it | 256K (recipe vLLM ghim 128K) | MRCR v2 8-needle 128k: 43,4% | — | 69,0 | 72,0 | Tắt thinking vẫn xuất cặp tag rỗng `<\|channel>thought…` |
| Qwen3-14B | 32.768 (`max_pos` 40.960; YaRN 131K) | RULER 94,6 (no-think); 128K: 85,1 | 70,4 / 61,5 (v3) | — | 62,6 / 29,8 | **Cấm greedy ở thinking** (lặp vô hạn) |
| Qwen3-8B | 32.768 (40.960) | RULER 89,1; 128K: 77,4 | 68,1 / 60,2 | — | 57,5 / 22,8 | Như trên |
| Qwen3-4B-Instruct-2507 | 262.144 | — | 61,9 (v3) | ~25,9 | — | Chỉ non-thinking |
| Ministral-3-8B-Instruct-2512 | 262.144 | — | — | — | 61,6 (bản Reasoning) | Cần vLLM ≥ 0.12.0 |
| phi-4 | 16.384 | — | — | — | — | Loại vì context ngắn |

Qwen3.5-4B BFCL v4: 50,3. Test coding đa seed bằng Go test (Miguel Filipe, 04/2026) cho thấy Gemma 4 ổn định hơn Qwen3.5 khi lượng tử 4-bit; không áp dụng vì DataMate chạy Qwen3.5-9B ở BF16 nguyên bản.

### 4.4 Đo trên dữ liệu DataMate (tokenizer chính thức, 30 business train + `rulebook.md` public test)

| Chỉ số | Qwen3-8B | Qwen3.5-9B | gemma-4-12B-it |
|---|---:|---:|---:|
| Vocab | 151.669 | 248.070 | 262.144 |
| Token CJK | 25.665 (16,92%) | **55.328 (22,30%)** | 20.549 (7,84%) |
| `rulebook.md` train / public test (token) | 4.745 / 6.022 | **4.464 / 5.665** | 4.579 / 5.827 |
| README (trung vị / max) | 781 / 3.869 | 739 / 3.672 | 779 / 3.769 |
| Schema + 3 dòng mẫu (trung vị / p90 / max) | 2.121 / 8.345 / 9.015 | 2.035 / 8.073 / 8.726 | 2.098 / 8.235 / 8.868 |
| **Tổng tĩnh rulebook + README + schema (trung vị / max)** | 8.612 / **18.693** | 8.194 / 17.871 | 8.387 / 18.259 |

Câu hỏi train (3.000): trung vị 21–23 token, max 80–89. Business nặng nhất: `biz_119` (28 bảng, 281 cột), `biz_120` (27/284), `biz_128` (25/263). Tổng tĩnh **chưa gồm** system prompt (~1,2k), entity links (~1k), kết quả DuckDB và ba lượt sửa lỗi + thinking (~6–12k). Qwen3.5 dùng ít token tiếng Việt hơn Qwen3-8B ~5,9% nhưng nhiều token CJK gấp 2,1×, nên bắt buộc chặn ở decoder và validator. Cùng với bằng chứng Beskorovainyi (cắt schema không giúp), context 262K của Qwen3.5-9B cho phép đưa toàn bộ schema + rulebook + vòng sửa lỗi mà không cần YaRN (YaRN làm giảm chất lượng ở prompt ngắn).

## 5. Danh mục model và trạng thái

SHA là bản ghim trước cutoff khi `main` có commit sau 2026-10-26. Số tham số tính đủ mọi thành phần (xem §2).

### 5.1 LLM chính

| Model | Tham số | Ctx | Licence | Rev ghim (ngày) | Trạng thái | Ghi chú |
|---|---:|---:|---|---|---|---|
| Qwen3.5-9B | 9.653.104.368 | 262.144 | Apache-2.0 | `c2022362…` (2026-03-02) | **CANDIDATE #1 (đích)** | Cần nâng vLLM; dư 5,35B |
| Qwen3-8B | 8.190.735.360 | 40.960 | Apache-2.0 | `b968826d…` (2025-07-26) | **BASELINE_CANDIDATE** | Chạy sẵn trên image BTC; dư 6,81B; chặn 31.079 token CJK; Table 33: 63,5 thinking |
| feyninc/sqrl-9b | 9.653.104.368 | 262.144 | Apache-2.0 | `654a17a8a7` (2026-07-07) | CANDIDATE (nhánh SQL, E2) | SFT 10,2k trajectory + CISPO RL; `language: en`, phải kiểm tiếng Việt |
| gemma-4-12B-it | 11.959.730.224 | 262.144 (sliding 1024) | Apache-2.0 | `707f0a3b…` (2026-07-20; `main` `43c9d014` 2026-10-30 **sau cutoff**) | CANDIDATE (đối chứng) | Dư 3,04B ⇒ không ghép gate 4B; 99,56% tham số là LM |
| Qwen3-14B | 14.768.307.200 | 40.960 | Apache-2.0 | `40c06982…` (2025-07-26) | CANDIDATE (đơn lẻ) | Dư 231,7M; 27,51 GiB; Table 33: 66,1 / 43,2 |
| Apriel-1.6-15b-Thinker | 14.863.859.712 | 262.400 | MIT | `5810d5f172` (2025-12-22) | CANDIDATE (dự phòng) | CJK 2,87%; dư 136M; 29,73 GB BF16; chưa có số tiếng Việt |
| Ministral-3-8B-Instruct-2512 | 8.918.026.240 | 262.144 | Apache-2.0 | `5b26027e…` (2026-07-15) | CANDIDATE (ưu tiên thấp) | Chạy trên v0.10.1.1; chưa có bằng chứng Việt/SQL; loại bản `consolidated.safetensors` trùng |
| Ministral-3-14B-Instruct-2512-BF16 | 13.945.031.680 | 262.144 | Apache-2.0 | `3cea74c1…` (2026-07-15) | CANDIDATE (ưu tiên thấp) | Dư 1,05B |
| XiYanSQL-QwenCoder-7B / 14B-2504 | 7.615.616.512 / 14.770.033.664 | 32.768 | Apache-2.0 | `afe320fc…` / `ddf72719…` (2026-10-13) | CANDIDATE (dự phòng SQL) | 7B + Qwen3-8B = 15,81B ⇒ không ghép được; 14B dư 230M |
| Qwen3-4B-Instruct-2507 | 4.022.468.096 | 262.144 | Apache-2.0 | `cdbee75f…` (2025-09-17) | CANDIDATE (dự phòng tốc độ) | Table 33 (Qwen3-4B): 58,6 / 38,3 |
| Arctic-Text2SQL-R1-7B, OmniSQL-7B | 7.615.616.512 | — | Apache-2.0 | `2d73faca…`, `af4eed67…` | REJECTED | Card chỉ Anh/SQLite, từ chối tác vụ văn bản chung |
| phi-4 | 14.659.507.200 | 16.384 | MIT | `2db69c1c…` | REJECTED | Context quá ngắn (80% = 13,1k) |
| gemma-3-12b-it; Qwen2.5-14B / Coder-14B; DeepSeek-R1-Distill-Qwen-14B; Mistral-Nemo-2407 | 12,19B–14,77B | | Gemma terms / Apache / MIT | trước 2025-08 | REJECTED | Thế hệ cũ; gemma-3 gated; đã có kế nhiệm |
| Ternary-Bonsai-2-9B-gguf | ~9,41B (ước lượng card) | | Apache-2.0 | `82265ccc` (2026-11-04) | REJECTED | `main` sau cutoff; GGUF ternary cần kernel llama.cpp, không hợp vLLM/`xgrammar` |
| Hati-Glint-SQL-9B-v1; flash-sqlite (2B) | 9,65B; 2,21B | | Apache-2.0 | 2026-10-24; 2026-10-18 | REJECTED | Lệch ngôn ngữ (tr+en) / 2B tiếng Anh; chỉ lấy công thức (Hati: 47,26 → 55,35% BIRDTurk) và Self-Judge `P(Yes)` (flash-sqlite: 73,73% BIRD hidden test) |
| flash-sqlite-4b | 4,54B | | Apache-2.0 | 2026-10-27 | REJECTED | Sau cutoff (BIRD test 75,68%, SC@32 + repair + self-judge) |
| BIRD-Talon-14b/7b, Zeno-7b | 7,62B–14,77B | | **không có** | 2026-03 | REJECTED | Không có licence |
| Nemotron-Nano-9B-v2; GLM-4.6V-Flash | 8,89B; 10,29B | | NVIDIA OML; MIT | 2026-03-05; 2025-12-09 | REJECTED | Không hỗ trợ `vi` / VLM Trung–Anh |
| Qwen3.6-35B-A3B, Qwen3.8-27B, gpt-oss-20b | 20B–35B | | Apache-2.0 | | REJECTED | Vượt 15B (MoE tính đủ) |

**Fine-tune tiếng Việt trên Hugging Face: REJECTED hết.** `zhenlong54/qwen-vitext2sql-3b-GGUF` (3B, không card), `ducdzyb/qwen7b-vitext2sql-lora` (card rỗng), `ducdzyb/qwen32b-vietnamese-sql` (33,25B), `ViFortune-AI/Qwen3-4B-text2sql` (hard-code schema ngân hàng), `Biscottezi/mT5…` / `vit5-base-finetuned-vitext2sql` (seq2seq 0,22–0,30B), `vilm/VinaLlama2-14B` (đời 2024), dataset `VinAIResearch/ViText2SQL` (tên bảng/cột dịch lệch, giấy phép nghiên cứu). Fine-tune SEA (SEA-LION, Sailor2, Vistral) đều bị foundation 2026 vượt ở §4.1.

### 5.2 Decision gate (System One), tùy chọn

Mặc định thay bằng Code Gate (đủ ngữ cảnh, SQL chạy, đúng shape/type, kỳ ≤ `as_of_date`) + log-prob (ProbGate [2404.16659](https://huggingface.co/papers/2404.16659)) + đồng thuận ứng viên (07) + Self-Judge `P(Yes)`: 0 tham số ngoài.

Nguồn: Jev Decision Index (cộng đồng, snapshot `52da94d9` 2026-10-14, 165 hệ thống; Full = 20% benchmark công khai + 50% bài kín cùng kỹ năng + 30% bài kín miền mới) và parquet `multimodalart/decision-index-leaderboard` (2026-11-11). Toàn bộ benchmark là tiếng Anh; không có SQL, bảng dữ liệu hay tiếng Việt.

| Model | Tham số (gồm readout) | Rev ghim | Full | New domains | RAGTruth F1 | HoVer | When2Call | Trễ (ms) | Trạng thái |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| baselabs/elephant-1 (MIT) | 9,41B | `b3f8a934` | 60,26 | 57,49 | 0,853 | 0,899 | 0,915 | 113,7 | CANDIDATE, chỉ khi LLM ≤ 5B |
| PelaAI/KnowLine-9B-Gen1 | 9,65B | `4083a79a` | 58,44 | 55,38 | — | — | — | 128,1 | như trên |
| PelaAI/KnowLine-4B-Gen5.5 | 4.659.865.088 | `779944d2` | **55,99** | 48,69 | 0,809 | 0,881 | 0,905 | 35,2 | CANDIDATE (#1 4B); card: `en, zh`, lặp prompt 2 lần |
| perplexity-ai/pplx-decider-flash-v1.2 | 4.539.265.536 + readout | `9ff7cf98` | 54,29 | **52,07** | 0,825 | 0,862 | 0,897 | 74,8 | CANDIDATE (#1 OOD 4B); cần package `pplx_decider` |
| tattrongvu/Jeffan-4B-2010 | 4.205.751.296 | `937a008f` | 52,21 | 44,04 | — | — | — | 50,4 | CANDIDATE; `Qwen3_5ForCausalLM` thuần; card cảnh báo ngôn ngữ ngoài Anh |
| vllm-sr/d3-mini | 4.539.918.336 (4.539.265.536 + 652.800) | `bd0090dd` | 49,97 (bản cũ 52,61) | 47,75 | 0,716 | 0,815 | 0,845 | 50,4 | BASELINE_CANDIDATE; ECE 0,056; cần `transformers==5.17.0`; batching đổi 0,136% quyết định ⇒ `batch_size=1` |
| chinhnc/Quyet-1.0-Medium | 4.659.865.088 | `bd509d64` | — | — | — | — | — | — | CANDIDATE (ưu tiên thử tiếng Việt: "tuned for Vietnamese"); điểm JevBench do tác giả báo, không so được với Decision Index |
| OmniJev/OneJev1.6-4B (1.5: Full 49,17; 5,17B) | 4.539.265.536 | `bb248003` | 48,88 | 39,15 | 0,834 | 0,869 | 0,884 | **27,2** | CANDIDATE; huấn luyện có dùng train split công khai |
| vllm-sr/Decision-2.0-Nox-4B | 4.208.383.488 | `ae269ecf` | 43,80 | — | 0,680 | 0,802 | 0,615 | 12,9 | CANDIDATE (ưu tiên thấp) |
| chinhnc/Quyet-1.0-Small | 327.609.601 | `f007dfeb` | — | — | — | — | — | — | CANDIDATE (dự phòng nhẹ, 8.192 token; ghép được với Gemma 4 / Ministral-14B) |
| Qwen3-0.6B | 751.632.384 | `c1899de2` | — | — | — | — | — | — | CANDIDATE (đọc logit, chạy trên v0.10.1.1) |

Mốc tham chiếu: Jev 1.13.0 (đóng, API) Full 60,11. Trong 29 hệ thống 3,5–5,5B: thấp nhất 28,18, trung vị 40,17, cao nhất 52,61. Gemma-4-12B gốc đọc logit: 47,47; Qwen3.5-4B gốc: 36,99. CRUXEval/GSM8K của lớp 4B chỉ 0,49–0,70, nên số học và kiểm số vẫn phải bằng code hoặc hai đường tính.

**REJECTED:**
- Sau cutoff: `GLiDE-9B` (còn licence `other`), `cerno-9b/4b-v1.2`, `Piccolo-9B/4B`, `adjudex-9b-v2`, `Dexy-Decision-9B-V2`, `Senova-4B-v4`, `BaseDecision-Dyno` (commit 2026-10-30 đến 11-05).
- Licence NC hoặc không rõ: `StartLux-Decision-v1.1-4B/9B-Instant`, `Verdin-4B-v1.1`, `Bespoke-Nimble-9B-v3`, `CoCo-Decision-4B` (CC-BY-NC-4.0), `ezjev-4b-s2` (`other`); `decisio-0.4.0` không công khai weights.
- Vượt trần: `Quyet-1.0-Large` (31,27B), `d3-flash` (8,39B; cộng Qwen3-8B vượt trần).
- Chất lượng: `d3-nano` (2,21B, RAGTruth 0,295), `d3-lite` (0,85B, 0,297), `Kai-0.6B` (0,010), `Laya` (0,42B, 0,488; thấp hơn ngẫu nhiên 0,518, đảo 30% đáp án khi đổi thứ tự lựa chọn, rev mới sau cutoff). Không tìm thấy model tên "Lyra"; gần nhất là Laya.

**Đánh giá độc lập về lớp model này:** Deußer et al. ([2609.37647](https://arxiv.org/abs/2609.37647)): Jev thắng Qwen3.8-27B đọc logit ở 27/37 bộ; xác suất Noul xếp hạng tốt nhưng ngưỡng 0,5 sai chỗ (chỉnh ngưỡng nâng micro-F1 UNFAIR-ToS 0,50 → 0,75); giảm mạnh ở ngôn ngữ ít tài nguyên. Vals AI: ngang frontier ở kiểm chứng SEC nhưng cuối bảng 12 hệ thống ở LegalBench; ECE 0,011 vs 0,108 (calibration không chuyển giữa tác vụ). Li ([2610.02267](https://arxiv.org/abs/2610.02267v1)): ngưỡng chọn trong mẫu đặt mục tiêu sai 5% nhưng sai 17% ngoài mẫu. DSC2025 ViHallu ([2601.04711](https://arxiv.org/abs/2601.04711)): PhoBERT 0,33 macro-F1; top-7 đội đạt 84,0–84,8% đều dùng Qwen3-4B-Instruct + structured prompt, nên verifier tiếng Việt nên là dòng Qwen chứ không phải encoder nhỏ hay model decision tiếng Anh.

### 5.3 Normalizer câu hỏi tiếng Việt (tùy chọn)

Danh sách khảo sát đầy đủ: [vi_normalization_models.md](vi_normalization_models.md).

| Model / phương pháp | Tham số | Trạng thái | Bằng chứng trên train |
|---|---:|---|---|
| **Rules + từ điển + entity linking** | 0 | **BASELINE_CANDIDATE** | 0/60 đổi chuỗi số; review 12 câu: giữ nghĩa 12/12, giữ protected span 12/12; 2 câu mơ hồ 2/2 |
| nrl-ai/vn-spell-correction-base (`ba1e57fc`, 2026-08-16) | 225.950.976 | CANDIDATE, chỉ khi có source-aware guard + giữ câu raw | Card tự đo OOD real-error 80,21% (forum 65,84%, `telex_real_25` 19,15%); chưa chạy pilot |
| peterhung/vietnamese-accent-marker-xlm-roberta (`3c8f1900`) | ~560M | CANDIDATE (dự phòng, token classification) | Không sửa được teencode/chính tả; 512 token |
| hao0256/vit5-vietnamese-diacritics (`6eb5cfe2`) | 225.950.976 | CANDIDATE (chưa test) | Có thể hỏng span như `vn-diacritic-vit5-base` |
| nrl-ai/vn-diacritic-vit5-base | 225.950.976 | **REJECTED** | Review: hỏng nghĩa 7/12 và 2/2 câu mơ hồ, hỏng span 3/12; mất 10/52 bề mặt khớp nguồn (9/60 câu) |
| nrl-ai/vn-spell-correction-small | 131.603.038 | **REJECTED** | Tự thêm/sửa chữ số (1/60, 2/60, 1/60); hỏng nghĩa 4/12, span 2/12 |
| bmd1905/vietnamese-correction(-v2); nrl-ai/vn-diacritic-small; nmcuong/ByT5-Vi-Normalization (đọc số thành chữ: TTS); visolex/visobert-normalizer-mix100 (không licence); duckling2211/bartpho-teencode-vilexnorm, protonx-legal-tc, saeliddp/distilbert-viet-diacritic (NC) | | **REJECTED** | Chất lượng thấp (52,04% OOD), dưới ngưỡng tác giả (94,44% < 96%), sai tác vụ, licence |

Các pilot ([00](../04_experiments/00_normalization_pilot.md), [02](../04_experiments/02_pilot_holdout_results.md), [06](../04_experiments/06_source_rule_development.md), [07](../04_experiments/07_human_review_pilot.md)) dùng 60–120 câu train. Phục hồi dấu nhân tạo (6/46 vs 13/46) không đại diện cho bảo toàn thực thể. Batch QA ([04](../04_experiments/04_qa_batch_results.md)): PA âm ở cả 4 nhánh (−0,27 đến −0,12) do prototype SQLite yếu và provider ngoài không ổn định, **không dùng làm bằng chứng chọn model**.

### 5.4 Retrieval (embedder / reranker), chỉ khi lexical không đủ

Mặc định: lexical/BM25/RapidFuzz (0B). Ứng viên: Qwen3-Embedding-0.6B (595.776.512, `97b0c614`), SEA-LION-ModernBERT-Embedding-600M (611.640.320, MIT, 8.192 ctx, hỗ trợ `vi`, `e2a3ec22`), SEA-LION-E5-Embedding-600M (559.890.432, MIT, ctx 514), multilingual-e5-base (278.044.162, MIT), AITeamVN/Vietnamese_Embedding (567.754.752, kiểm nguồn dẫn xuất), Qwen3-Reranker-0.6B (595.776.512), bge-reranker-v2-m3 (567.755.777), bge-m3 (≈568M, không có `.safetensors` trên Hub API; ưu tiên thấp).

### 5.5 Dev-only (không bao giờ vào `manifest.toml`)

Chỉ dùng qua OpenRouter để sinh dữ liệu tham chiếu hoặc smoke test, vi phạm offline hoặc 15B: `nemotron-3-ultra-550b-a55b:free`, `nemotron-3-nano-omni-30b-a3b-reasoning:free`, `nemotron-3.5-lightning:free`, `nemotron-3.5-super-vl:free`, `lfm-3-1.7b:free`, `lfm-2.5-2.6b:free`.

## 6. Tổ hợp trong trần 15B

Quy chế cộng mọi model, kể cả nạp khác thời điểm. Normalizer = 225.950.976.

| Phương án | LLM chính + phụ | Tổng | Dư | Image vLLM |
|---|---|---:|---:|---|
| **P1 (Mốc 0)** | Qwen3-8B + Code Gate | 8,19B | +6,81B | v0.10.1.1 |
| P2 | Qwen3-8B + d3-mini (+ normalizer) | 12,73B (12,96B) | +2,27B (+2,04B) | mới |
| P3 | P2 + Qwen3-Embedding-0.6B + Qwen3-Reranker-0.6B | 14,15B | +0,85B | mới |
| P4 / P5 | Qwen3-8B + Quyet-1.0-Medium / OneJev1.5-4B (+ normalizer) | 13,08B / 13,59B | +1,92B / +1,41B | mới |
| **P6 / P7** | **Qwen3.5-9B** + d3-mini / Quyet-Medium (+ normalizer) | 14,42B / 14,54B | +0,58B / +0,46B | ≥ 0.32.0 |
| Qwen3.5-9B + Code Gate + gate 4B (KnowLine / pplx / Jeffan) | | 13,86–14,31B | | ≥ 0.32.0 |
| Qwen3.5-9B + normalizer + Vietnamese_Embedding + Qwen3-0.6B | | 11,20B | +3,80B | ≥ 0.32.0 |
| P8 / P9 | gemma-4-12B + Code Gate (hoặc Quyet-Small) + normalizer + embedder tùy chọn | 12,51–12,78B | +2,22–2,49B | ≥ 0.32.0 |
| P11 | Qwen3-14B + normalizer (hoặc OFF) | 14,99B | +5,74M | v0.10.1.1 |
| P13 / P14 | Ministral-3-8B + d3-mini / Ministral-3-14B + Code Gate (+ embedder) | 13,68B / 14,77B | +1,32B / +0,23B | v0.10.1.1 |
| Qwen3-8B + normalizer + mE5-base + Qwen3-0.6B | | 9,45B | +5,55B | v0.10.1.1 |
| **Vượt trần** | gemma4 + d3-mini 16,50B; Qwen3-14B + mE5-base 15,05B; Qwen3-8B + XiYanSQL-7B 15,81B; Qwen3-8B + d3-flash 16,81B | | **âm** | REJECTED |

Nếu bỏ d3-mini theo 07, Qwen3.5-9B còn dư 5,35B (hoặc 5,12B kèm normalizer), đủ cho embedder + reranker.

## 7. Rủi ro kỹ thuật và cách xử lý

1. **Rò rỉ CJK ở họ Qwen:** `tokenizer.json` Qwen3-8B có 31.079/151.669 token (20,5%) chứa CJK, dữ liệu train không có CJK. Thử `logit_bias` âm / `bad_words` / `logits_processors` + `guided_json` (xgrammar), xác nhận không làm lỗi token tiếng Việt dùng chung byte UTF-8, và thêm validator chặn mọi output có CJK trước formatter.
2. **Thinking + greedy + 6 giờ:** card Qwen3 cảnh báo greedy ở thinking lặp vô hạn (Qwen3.5 không). Đặt trần token thinking (07 cũng khuyên), so thinking vs non-thinking trên DataMate. Vòng lặp tối đa 3 lần planner + 1 retrieval + 2 formatter với trần ~40 s/câu, nên tổng token sinh mỗi câu phải bị chặn; N ứng viên (07) nhân thêm chi phí này.
3. **Nâng image vLLM** cho Qwen3.5 / Gemma 4 / d3: build trước image đối chứng ≥ v0.32.0 trên RTX 5090, kiểm `xgrammar`/`guided_json`, cold-start, tar ≤ 100 GB.
4. **Gate 4B:** batching phải bằng 1; ngưỡng và nhiệt độ đi kèm không chuyển giữa miền, phải fit trên train theo business; benchmark tiếng Anh, giảm mạnh ở ngôn ngữ ít tài nguyên.
5. **Context:** cảnh báo 80% của Qwen3-8B/14B là 32.768 token; phần tĩnh tối đa đo được 18.693. Nếu rulebook private dài hơn hoặc cần nhiều vòng, dùng Qwen3.5-9B.
6. **Quy tắc pipeline đi kèm model:** không dùng fine-tune ViText2SQL cộng đồng; không dùng `flash-sqlite-4b`; không dùng seq2seq tự do sửa câu hỏi; có sửa lỗi theo kết quả thực thi (≤ 3 vòng) và một bước thăm dò giá trị thật trong DB (`sqrl-9b`, HarnessSQL); không cắt schema khi còn vừa ngân sách token. Pattern-based table grouping (ReFoRCE: gom bảng cùng cấu trúc, ví dụ 16 file `BanHang_T1..T12` của `dev_002`) cho shop tách file theo tháng; ca mơ hồ chuyển về `abstain` (0 điểm thay vì −1); tách `unanswerable` (dữ liệu thiếu, rulebook §7) khỏi `abstain` (model không chắc) theo taxonomy ABISS/PRACTIQ, đặc biệt bắt `Nonexistent Filter Value`.

## 8. Kế hoạch thực nghiệm và nhật ký

**Tập đánh giá:** chia 30 business train theo `business_id`: Dev 20–24 (chỉnh prompt/rules/ngưỡng), Holdout 6–10 (phủ CSV/XLSX nhiều sheet/SQLite, đóng băng sau khi chỉnh). Tuyệt đối không dùng public test. Mọi kết quả phải cùng phiên bản pipeline, calendar resolver, rulebook, greedy.

| Đợt | So sánh | Ghi | Quy tắc quyết định |
|---|---|---|---|
| **E1 — Mốc P1, chống CJK, thinking** | Qwen3-8B (v0.10.1.1): non-thinking vs thinking có trần; có/không `logit_bias` CJK + `guided_json` | PA, %Correct/Wrong/Abstain, %SQL_err, %JSON_fail, %CJK_leak, s/câu, VRAM đỉnh, ΔPA 2 lần | Chốt decoder tối ưu làm Mốc chuẩn |
| **E2 — LLM chính** (image ≥ 0.32.0) | Qwen3-8B vs Qwen3.5-9B vs sqrl-9b vs gemma-4-12B vs Qwen3-14B (+ Apriel / Ministral nếu Qwen trục trặc); thinking vs non-thinking của nhánh thắng | Như E1 + lát cắt không dấu/teencode, nhiều sheet, quy đổi 500 câu | Loại nhánh thua PA rõ, > 35–40 s/câu hoặc OOM. Smoke test T1: Qwen3.5-9B chạy offline ổn định, `structured_outputs` pass, ΔPA ≤ 0,03 |
| **E2b — Bỏ phiếu thực thi (07)** | Nhánh thắng E2 với 1 ứng viên vs N ứng viên + ngưỡng đồng thuận | PA, tỷ lệ abstain, s/câu | Chọn ngưỡng tối đa PA trên Dev, báo trên Holdout |
| **E3 — Gate** | Code Gate + log-prob + đồng thuận (0B) vs KnowLine-4B vs pplx-decider-flash vs Quyet-Medium vs d3-mini vs Jeffan-4B vs OneJev1.6-4B (LLM ≤ 10B; nếu 12–14B thì Quyet-Small) | PA sau calibration (fit trên Dev, chấm Holdout), AUC đúng/sai, %Abstain, FPR `unanswerable`, độ trễ thêm | Chỉ `ACCEPTED` nếu tăng PA so với gate 0B và tổng thời gian ≪ 6 giờ; không thì REJECTED |
| **E4 — Normalizer** | Rules + từ điển + entity linking vs + vn-spell-correction-base (guard, giữ raw) vs + XLM-R | ΔPA trên nhóm ~26% không dấu và toàn Holdout, số ca hỏng SKU/tên/số | Giữ nếu tăng PA ở cả hai và 0 ca hỏng thực thể |
| **E5 — Retrieval và rà soát cuối** | BM25 vs Qwen3-Embedding-0.6B vs SEA-LION-ModernBERT-600M (+ reranker nếu còn ngân sách), chỉ khi context > 80% | Độ phủ context < 80%, wall-clock load + 500 câu ≪ 6 h, ΔPA ≤ 0,03, checksum `manifest.toml`, image < 100 GB | Khóa cấu hình, ghi `ACCEPTED` vào `models/manifest.toml` |

Đo lặp lại hai lần liên tiếp không mạng. Mỗi lần chạy ghi một mốc mới theo mẫu (môi trường: vLLM, GPU, image SHA, offline=true; tập test; các nhánh kèm rev SHA; bảng Correct/Wrong/Abstain/PA/%JSON lỗi/%CJK/s/câu/VRAM/ΔPA; phân tích lỗi; quyết định đổi trạng thái) **trước khi** đổi trạng thái ở §5.

**Mốc đã ghi:**

| Mốc | Ngày | Phạm vi | Kết quả chính | Quyết định |
|---|---|---|---|---|
| M0 | 2026-11-08 | Pilot normalizer 60–120 câu train | Xem §5.3 | REJECTED vn-diacritic-vit5-base và vn-spell-correction-small; Rules + từ điển + entity linking là baseline |
| M1 | 2026-11-11 | Quy chế, Hub API, vLLM, ngân sách | Qwen3.5/Gemma4/d3 cần vLLM ≥ 0.32.0; d3-mini thật 4.539.918.336; gemma4 + d3-mini 16,50B | P1 và P2 là baseline; loại model NC, thiếu licence, vượt trần, sai tác vụ, gate dưới ngẫu nhiên |
| M2 | 2026-11-11 | Rà soát bằng hf-cli/datasets/papers/community-evals | Tách tham số Qwen3.5-9B; 4 gate 4B vượt hoặc nhanh hơn d3-mini; GLiDE/Cerno/Piccolo sau cutoff, StartLux/Verdin NC; HarnessSQL, ReFoRCE, ProbGate, ViHallu | Thêm sqrl-9b, Apriel, KnowLine, pplx, Jeffan, OneJev1.6, SEA-LION embedder vào CANDIDATE; loại Hati-Glint, BIRD-Talon, Nemotron-9B-v2, GLiDE, StartLux, Verdin |

Harness phụ để đo nhanh Qwen3.5-9B trên VMLU trước khi pipeline xong: `.agents/skills/huggingface-community-evals/scripts/inspect_vllm_uv.py` (`inspect-ai` + vLLM local, dataset `tridm/VMLU`).

**Checklist nghiệm thu trước khi `ACCEPTED`:**

- [ ] Mọi model có mặt ở đúng SHA công khai trước 2026-10-26 (đủ shard, tokenizer, config, readout trong `models/`).
- [ ] Tổng tham số đếm từ header weights thực tế (MoE, vision, readout) ≤ 15.000.000.000.
- [ ] Licence kiểm ở file `LICENSE`/terms gốc, không có điều khoản NC hay hạn chế thi đấu.
- [ ] Docker offline hoàn toàn (`--network none`), `predict.sh` không đối số, log đủ `thinking`, `code`, `output`, `elapsed_ms`.
- [ ] PA trên holdout train thắng mọi phương án REJECTED và lặp lại với |ΔPA| ≤ 0,03.

## 9. Nguồn chính

- SEA-HELM VI: [leaderboard.sea-lion.ai/detailed/VI](https://leaderboard.sea-lion.ai/detailed/VI); VMLU ([ACL 2025](https://aclanthology.org/2025.acl-long.563/), [vmlu.ai](https://vmlu.ai/leaderboard)).
- Text-to-SQL: [2606.29733](https://www.alphaxiv.org/abs/2606.29733), [OmniSQL 2503.02240](https://arxiv.org/pdf/2503.02240), [Arctic-R1 2505.20315](https://arxiv.org/pdf/2505.20315), [HarnessSQL 2610.12274](https://arxiv.org/abs/2610.12274), [BIRD](https://bird-bench.github.io/).
- Model card: [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B), [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B), [Qwen3-14B](https://huggingface.co/Qwen/Qwen3-14B), [gemma-4-12B-it](https://huggingface.co/google/gemma-4-12B-it) ([licence](https://ai.google.dev/gemma/docs/gemma_4_license)), [sqrl-9b](https://huggingface.co/feyninc/sqrl-9b), [XiYanSQL-14B](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-14B-2504), [Qwen3 Technical Report 2505.09388](https://arxiv.org/abs/2505.09388).
- vLLM: [structured outputs](https://docs.vllm.ai/en/latest/features/structured_outputs/), [recipe Qwen3.5](https://recipes.vllm.ai/Qwen/Qwen3.5-9B.md), [recipe Gemma 4](https://recipes.vllm.ai/google/gemma-4-12B-it.md).
- Decision: [Decision Index Space](https://huggingface.co/spaces/assix-research/jev-decision-index/tree/52da94d98167623ca8be3e06404eca468f63df07), [Deußer 2609.37647](https://arxiv.org/abs/2609.37647), [Vals AI](https://www.vals.ai/blogs/independent-evaluation-of-jev), [Li 2610.02267](https://arxiv.org/abs/2610.02267v1).
- Nội bộ: [Official_competition_rules.md](../00_reviews/Official_competition_rules.md), [Official_competition_rules.md](../00_reviews/Official_competition_rules.md), [03_architecture_v2_calendar_context_formatter.md](03_architecture_v2_calendar_context_formatter.md), [07_paper_research.md](07_paper_research.md).

> [!INFO] **Agent Attribution**
> Gộp bởi **Claude Code (anthropic/claude-sonnet-5-5)** ngày 2026-11-14 từ năm tài liệu của **OpenAI Codex (gpt-6.1-terra)** (01), **Claude Code (Claude Fable 5.2)** (02), **Antigravity (gemini-3.8-flash)** (04), **Claude Code** (05) và **omp (gemini-3.8-flash)** (06). Số liệu giữ nguyên theo nguồn gốc, không kiểm lại với Hugging Face Hub; bảng Hub inventory chi tiết (liên kết API/history từng model) và bảng paper của 06 đã bỏ, xem lịch sử git. Chưa chạy inference trên RTX 5090.
