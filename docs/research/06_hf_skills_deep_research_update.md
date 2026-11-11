---
id: "06_hf_skills_deep_research_update"
title: "Nghiên cứu Bổ sung qua Hugging Face Skills: Leaderboard Parquet, Safetensors Breakdown và Academic Papers"
category: "research"
status: "active"
last_updated: "2026-11-11"
author: "omp"
model: "google-antigravity/gemini-3.8-flash"
role: "Deep Research & Architecture Analyst"
source_ref: "Rà soát lại toàn diện bằng 4 Hugging Face skills mới cài đặt (hf-cli, huggingface-datasets, huggingface-papers, huggingface-community-evals)"
tags:
  - research
  - huggingface
  - decision-index
  - safetensors
  - papers
  - architecture
---

# Nghiên cứu Bổ sung qua Hugging Face Skills: Leaderboard Parquet, Safetensors Breakdown và Academic Papers

Tài liệu này ghi nhận toàn bộ phát hiện **mới và được kiểm chứng trực tiếp** sau khi cài đặt và vận hành bộ 4 kỹ năng Hugging Face (`hf-cli`, `huggingface-datasets`, `huggingface-papers`, `huggingface-community-evals`), bổ sung cho [`04_model_selection_log.md`](04_model_selection_log.md) và [`05_model_benchmark_context_conclusion.md`](05_model_benchmark_context_conclusion.md).

> [!IMPORTANT] **Tác động cốt lõi lên quyết định của Team DataMate**
> 1. **Kết luận LLM chính không đổi — càng được củng cố vững hơn:** `Qwen/Qwen3.5-9B` (`c2022362`, `9,653B` gồm `8,954B` LLM + `0,456B` visual + `0,243B` MTP head) vẫn là lựa chọn tối ưu số 1 dưới 15B; không có model 2026 mới nào ≤ 15B trên HF Hub (kể cả `Apriel-1.6-15B-Thinker`, `Nemotron-Nano-9B-v2`, `GLM-4.6V-Flash`, `BIRD-Talon`) thay thế được `Qwen3.5-9B` về đồng thời tiếng Việt, context 262K và dư địa ngân sách 15B.
> 2. **Bảng xếp hạng Decision Gate 4B bị đảo chiều:** Truy vấn trực tiếp Parquet của `multimodalart/decision-index-leaderboard` cho thấy 4 model 4B hợp lệ (cùng Apache-2.0, commit trước `2026-10-26`) **đứng cao hơn hoặc nhanh hơn `vllm-sr/d3-mini` (`49,97`)**: `PelaAI/KnowLine-4B-Gen5.5` (**55,99**, `35,2 ms`), `perplexity-ai/pplx-decider-flash-v1.2` (**54,29**, **OOD `new_domains` #1 ở mức `52,07`**), `tattrongvu/Jeffan-4B-2010` (**52,21**, pure text không cần head ngoài), và `OmniJev/OneJev1.6-4B` (**48,88**, RAGTruth `0,8338`, `27,2 ms`).
> 3. **Cảnh báo rủi ro OOD cho Decision Gate rời & hướng thay thế từ Paper:** Các bài báo `ProbGate` (`2404.16659`), `ViHallu` (`2601.04711`), `HarnessSQL` (`2610.12274`), `ReFoRCE` (`2502.00675`) và `ABISS` (`2607.23340`) chứng minh: trên phân phối mới (private test có ngành kinh doanh mới) và câu tiếng Việt nhiễu/xóa dấu, **Single-Model Logprob Gate (`ProbGate` trên non-keyword tokens) + Single-Model Self-Judge `P(Yes)` + Value Probing trên DuckDB** vượt trội và an toàn hơn việc tin vào classifier System One huấn luyện chủ yếu trên tiếng Anh.
> 4. **Bổ sung ứng viên Retrieval SEA/Việt mới:** Phát hiện `aisingapore/SEA-LION-ModernBERT-Embedding-600M` (`611,6M`, MIT, 8.192 context, hỗ trợ tiếng Việt) và `SEA-LION-E5-Embedding-600M` cho chặng E5 nếu BM25/Lexical cần tăng cường.

---

## 1. Phân tách Tham số Thực tế từ `.safetensors` Header & Quét Hệ sinh thái HF Hub ≤ 15B

### 1.1. Phân tách `language_model` vs `visual` vs `mtp`

Đọc trực tiếp header từng shard `.safetensors` tại revision pre-cutoff bằng `Range` HTTP request:

| Model (Revision pre-cutoff) | Tổng kiểm tra | LLM + Head | Vision / Audio Module | MTP Drafter | Ghi chú quy chế & VRAM |
|---|---:|---:|---:|---:|---|
| **`Qwen/Qwen3.5-9B`** (`c2022362`) | **`9.653.104.368`** (`9,653B`) | `7,937B` + `1,017B` = **`8,954B`** | `0,456B` (`4,72%`) | `0,243B` (`2,52%`) | Theo quy chế vẫn tính đủ `9,653B` (còn dư **`5,347B`** dưới trần 15B). Có sẵn lớp MTP hỗ trợ speculative decoding nội tại. |
| **`Qwen/Qwen3.5-4B`** (`851bf6e8`) | **`4.659.865.088`** (`4,660B`) | `4,206B` (tied head) | `0,334B` (`7,16%`) | `0,121B` (`2,59%`) | Nền chung của hầu hết Decision model 4B (`KnowLine-4B`, `d3-mini`, `Quyet-Medium`, `OneJev1.6-4B`). |
| **`google/gemma-4-12B-it`** (`707f0a3b`) | **`11.959.730.224`** (`11,960B`) | **`11,907B`** (`99,56%`) | `35,18M` vision emb + `14,75M` proj + `2,46M` audio proj | (không kèm ở IT weights) | Đúng với paper `2607.02770`: kiến trúc **unified encoder-free** nên 99,56% là LM. Vẫn còn glitch tokens tại SHA `707f0a3b`. |
| **`ServiceNow-AI/Apriel-1.6-15b-Thinker`** (`5810d5f1`) | **`14.863.859.712`** (`14,864B`) | `13,758B` + `0,671B` = **`14,429B`** | `0,403B` (`2,71%`) + `0,031B` proj | — | Licence MIT, context 262K, AA Index 57; nhưng chiếm **29,73 GB BF16** (sát 32 GB 1 GPU) và chỉ dư **136M** dưới 15B. |
| **`vllm-sr/Decision-2.0-Nox-4B`** (`ae269ecf`) | **`4.208.383.488`** (`4,208B`) | `3,570B` layers + `0,636B` embed | — | — | Bỏ vision tower; thêm `2,6M` head `candidate_mlp`/`query_mlp`/`scalar`. |

### 1.2. Thẩm định các Model Mới Phát hiện qua `hf models list` (≤ 15B)

| Repo Hugging Face | Tham số | Ngày commit hợp lệ (SHA) | Licence | Kiến trúc & Ngôn ngữ | Quyết định sàng lọc |
|---|---:|---|---|---|---|
| **`feyninc/sqrl-9b`** | `9,653B` | `2026-07-07` (`654a17a8a7`) | Apache-2.0 | `Qwen3.5-9B` SFT (`10.2k` từ `Qwen3.6-35B-A3B`) + CISPO RL (`en`, SQLite) | **`CANDIDATE` (nhánh thử E2)**: BIRD-dev **66,6% pass@1 / 69,8% vote@8**; giao thức `<sql>` probe DB read-only + `<answer>`. Bắt buộc test rớt tiếng Việt. |
| **`ServiceNow-AI/Apriel-1.6-15b-Thinker`** | `14,864B` | `2025-12-22` (`5810d5f172`) | MIT | `Llava`/`Mistral` 262K ctx; CJK vocab đo thực tế chỉ **`2,87%`** (`3.765/131.072`), `rb_pub=6.023` tok | **`CANDIDATE` (Backup Tier 2)**: chỉ xét nếu cả Qwen lẫn Gemma 4 lỗi CJK/reasoning không cứu được (vì không có số đo tiếng Việt, VRAM 29,7 GB BF16). |
| **`runelab-ai/Hati-Glint-SQL-9B-v1`** | `9,653B` | `2026-10-24` (`5fa96483e5`) | Apache-2.0 | `Qwen3.5-9B` fine-tune cho **tiếng Thổ Nhĩ Kỳ + Anh (`tr, en`)** | **`REJECTED` làm model nộp** (lệch ngôn ngữ `tr`); giữ làm **bằng chứng công thức**: SFT+feedback trên `Qwen3.5-9B` ngoài tiếng Anh tăng mạnh EX (`47,26% -> 55,35%` trên BIRDTurk). |
| **`AlioLeuchtmann/flash-sqlite`** | `2,213B` | `2026-10-18` (`1d4e636366`) | Apache-2.0 | `Qwen3.5-2B` SFT (`en`, SQLite) | **`REJECTED` làm LLM chính** (2B tiếng Anh không đọc nổi rulebook Việt phức tạp); học lấy **kiến trúc Single-Model Self-Judge `P(Yes)`** (đạt **73,73% EX BIRD hidden test** mà không cần RL). |
| **`birdsql/BIRD-Talon-14b` / `7b` / `Zeno-7b`** | `7,62B–14,77B` | `2026-03-02` / `03-12` | **Không có (`[]`)** | `Qwen2ForCausalLM` (32K, không README, không `LICENSE`) | **`REJECTED`** — Vi phạm Hard Gate giấy phép. |
| **`nvidia/NVIDIA-Nemotron-Nano-9B-v2`** | `8,888B` | `2026-03-05` (`6533e8de2c`) | `nvidia-open-model-license` | `NemotronH` (Mamba-2 + 4 Attn, 131K), chỉ hỗ trợ `en, es, fr, de, it, ja` | **`REJECTED`** — Không hỗ trợ tiếng Việt (`vi`). |
| **`zai-org/GLM-4.6V-Flash`** | `10,293B` | `2025-12-09` (`411bb4d771`) | MIT | `Glm4v` 128K, `language: zh, en` | **`REJECTED`** — Thiết kế VLM Trung–Anh. |
| **`aisingapore/SEA-LION-ModernBERT-Embedding-600M`** | `0,612B` | `2026-08-25` (`e2a3ec223f`) | **MIT** | `ModernBERT` 8.192 ctx, Gemma 3 tokenizer, khai báo rõ `vi` (paper `2606.03027`) | **`CANDIDATE` (E5 Retrieval)** — Bổ sung đối trọng trực tiếp cho `Qwen3-Embedding-0.6B` nếu lexical/BM25 chưa đủ. |
| **`aisingapore/SEA-LION-E5-Embedding-600M`** | `0,560B` | `2026-08-25` (`6a97cedd22`) | **MIT** | `XLMRoberta` 514 ctx, khai báo rõ `vi` | **`CANDIDATE` (E5 Retrieval, ưu tiên sau ModernBERT-600M vì context 514 ngắn)**. |

---

## 2. Truy vấn Trực tiếp Parquet `multimodalart/decision-index-leaderboard` (Toàn bộ ≤ 15B)

Dùng DuckDB truy vấn trực tiếp file `leaderboard/test/0000.parquet` và `benchmarks/test/0000.parquet` trên HF Datasets (`2026-11-11`), sau đó đối chiếu commit pre-cutoff `<= 2026-10-26` và `LICENSE` của từng repo:

### 2.1. Các Ứng viên Decision Gate Hợp lệ (Pre-Cutoff + Apache-2.0/MIT)

| Hạng bảng | Model / Repo HF | Tham số | Commit Pre-Cutoff (SHA) | Full Score | Same Skills | New Domains (OOD) | RAGTruth F1 | HoVer Acc | When2Call Acc | Median (ms) | Tương thích ghép 15B |
|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 54 | **`baselabs/elephant-1`** *(MIT)* | `9,41B` | `2026-10-22` (`b3f8a934`) | **60,26** | 62,11 | **57,49** | **0,8526** | **0,8992** | **0,9146** | 113,7 | **Chỉ ghép LLM ≤ 5B** (`+9,65B > 15B`) |
| 72 | **`PelaAI/KnowLine-9B-Gen1`** *(Apache-2.0)* | `9,65B` | `2026-10-25` (`4083a79a`) | **58,44** | 60,48 | 55,38 | — | — | — | 128,1 | **Chỉ ghép LLM ≤ 5B** (`+9,65B > 15B`) |
| **84 (#1 4B)** | **`PelaAI/KnowLine-4B-Gen5.5`** *(Apache-2.0)* | **`4,66B`** | `2026-10-22` (`779944d2`) | **55,99** | **60,85** | 48,69 | 0,8091 | **0,8808** | **0,9047** | **35,2** | **Ghép được `Qwen3.5-9B` (`14,31B`)** |
| **93 (#2 4B)** | **`perplexity-ai/pplx-decider-flash-v1.2`** *(Apache-2.0)* | **`4,54B`** | `2026-10-19` (`9ff7cf98`) | **54,29** | 55,76 | **52,07** | **0,8248** | 0,8620 | 0,8965 | 74,8 | **Ghép được `Qwen3.5-9B` (`14,19B`)** |
| **103 (#3 4B)** | **`tattrongvu/Jeffan-4B-2010`** *(Apache-2.0)* | **`4,21B`** | `2026-10-22` (`937a008f`) | **52,21** | 57,65 | 44,04 | — | — | — | 50,4 | **Ghép được `Qwen3.5-9B` (`13,86B`)**; pure text (`Qwen3_5ForCausalLM`) |
| **109 (#4 4B)** | **`vllm-sr/d3-mini`** *(Apache-2.0)* | `4,54B` | `2026-10-17` (`bd0090dd`) | 49,97 | 51,45 | 47,75 | 0,7155 | 0,8153 | 0,8453 | 50,4 | Ghép được `Qwen3.5-9B` (`14,19B`) |
| **113 (#5 4B)** | **`OmniJev/OneJev1.6-4B`** *(Apache-2.0)* | `4,54B` | `2026-10-24` (`bb248003`) | 48,88 | 55,37 | 39,15 | **0,8338** | 0,8690 | 0,8836 | **27,2** | Ghép được `Qwen3.5-9B` (`14,19B`) |
| — | **`vllm-sr/Decision-2.0-Nox-4B`** *(Apache-2.0)* | `4,21B` | `2026-10-10` (`ae269ecf`) | 43,80 | — | — | 0,6803 | 0,8017 | 0,6153 | 12,9 | Kém `d3-mini` ở When2Call & RAGTruth |

*Ghi chú rủi ro thực tế từ Card các ứng viên 4B mới:*
- `KnowLine-4B-Gen5.5`: Card ghi rõ ngôn ngữ huấn luyện là `English, Simplified/Traditional Chinese`, và dùng thủ thuật front-end lặp input <3.000 token hai lần.
- `tattrongvu/Jeffan-4B-2010`: Card tự cảnh báo ở mục Limitations: *"Quality on non-English..."*.
- `pplx-decider-flash-v1.2`: Distill từ bản 27B; `new_domains_eq = 52,07` cao nhất nhóm 4B, nhưng dùng `pplx_decider` + `readout.safetensors` riêng (không chạy trực tiếp trong vLLM server tiêu chuẩn).
- **Vì vậy mọi model System One 4B chỉ vào diện thử nghiệm đối chiếu E3**, và **phải thắng được `Code Gate + ProbGate` trên tập Holdout tiếng Việt `train`** mới được chọn.

### 2.2. Các Model Top BXH Bị Loại Ngay (`REJECTED`) Do Vi Phạm Hard Gate

| Model / Repo | Full Score | Lý do loại |
|---|---:|---|
| `fastino/GLiDE-9B` | 62,48 | **Post-cutoff** (`2026-11-05`) + Licence `other` |
| `apertixai/cerno-9b-v1.2` / `4b-v1.2` | 58,98 / 53,88 | **Post-cutoff** (`2026-10-30`) |
| `agentscope-ai/Piccolo-9B` / `4B` | 57,34 / 50,00 | **Post-cutoff** (`2026-11-03`) |
| `newsbang/adjudex-9b-v2` | 57,18 | **Post-cutoff** (`2026-11-03`) |
| `Patrick-18/Dexy-Decision-9B-V2` | 55,39 | **Post-cutoff** (`2026-11-02`) |
| `WangSenQWQ/Senova-4B-v4` | 52,79 | **Post-cutoff** (`2026-11-03`) |
| `onlyaady/BaseDecision-Dyno` | 48,52 | **Post-cutoff** (`2026-11-05`) |
| `startlux-models/StartLux-Decision-v1.1-9B/4B-Instant` | 58,07 / 54,80 | **Vi phạm Licence** (`cc-by-nc-4.0`) |
| `victorbennett/Verdin-4B-v1.1` | 51,99 | **Vi phạm Licence** (`cc-by-nc-4.0`) |
| `bespokelabs/Bespoke-Nimble-9B-v3` | 51,06 | **Vi phạm Licence** (`cc-by-nc-4.0`) |
| `plantwaterer/decisio-0.4.0` | 48,75 | **Không công khai weights** |

---

## 3. Khuyến nghị Kiến trúc Trực tiếp từ 5 Paper trên Hugging Face Papers

| Paper (arXiv ID) | Bằng chứng định lượng rút ra | Áp dụng trực tiếp cho kiến trúc DataMate (`src/datamate/`) |
|---|---|---|
| **HarnessSQL** (`2610.12274`, 15/10/2026) | • Chuyển từ 1-shot sang **4-tool SQL harness** (`list_tables`, `schema`, `exec`, `submit`) tăng `Qwen3-8B` trên Spider 2.0-SQLite từ **2,2% $\rightarrow$ 15,5%**. • Tăng context từ 8K lên **32K** tăng **27,4% $\rightarrow$ 45,2%**. • Bỏ lượt tự sửa lỗi khỏi dữ liệu làm giảm **-2,2%** EX. | • Chuẩn hóa giao diện Agent quanh **4–5 thao tác DB read-only gọn nhẹ**, có **truncated row cap + guard lặp lệnh**. • Không cắt ngắn chuỗi tự sửa lỗi khi huấn luyện/nhắc lại trong ngữ cảnh; đảm bảo ngưỡng context $\ge 32\text{K}$ (nên `Qwen3.5-9B` 262K). |
| **ReFoRCE** (`2502.00675`) | • **DB Info Compression** (gom bảng cùng cấu trúc theo prefix/suffix) là thành phần đóng góp lớn nhất (`-3,65%` EX nếu bỏ). • **Selective Column Exploration** chỉ bật cho ca khó giảm cost xuống 1,69–3,52 call/câu mà vẫn tăng EX@8 `+4,93%`. | • Áp dụng ngay **Pattern-based Table Grouping** cho các shop tách nhiều file theo tháng (như `dev_002` có 16 file `BanHang_T1..T12` cùng schema): gửi 1 schema đại diện + danh sách bảng hoặc tạo SQL `UNION ALL` View sẵn! • Chỉ gọi `SELECT DISTINCT` thăm dò cột khi gặp rỗng/lỗi/không chắc chắn. |
| **ProbGate** (`2404.16659`) | • Trên bài toán chấm điểm thưởng/phạt (`+1 / 0 / -c`) có câu `unanswerable` và miền mới (OOD): **log-probability trung bình của `bottom-t` token phi-từ-khóa SQL + Execution Error Filtering** ổn định vượt trội so với binary classifier rời (`RS(N)`: `-1.014` vs `-6.911`). | • Khai thác thẳng **`logprobs` của `Qwen3.5-9B` từ vLLM** trên các token thực thể/tên cột/giá trị trong SQL + **Cross-check DuckDB** làm baseline cho **Code Gate + ProbGate (0B)**, rồi cho đấu trực tiếp với Decision 4B (`KnowLine-4B`, `pplx-decider-flash`, `d3-mini`) ở E3! |
| **DSC2025 ViHallu** (`2601.04711`) | • Trên 10.000 mẫu kiểm chứng mâu thuẫn tiếng Việt (có prompt xóa dấu/nhiễu): encoder nhỏ `PhoBERT` chỉ đạt **0,33** macro-F1; top-7 đội đạt **84,0–84,8%** đều dùng **`Qwen3-4B-Instruct` + structured prompt** (đội #1 chỉ dùng duy nhất 1 model). | • Củng cố niềm tin vào dòng **Qwen3/Qwen3.5 (4B–9B)** làm bộ kiểm chứng ngữ nghĩa tiếng Việt cuối cùng (Self-Judge / Verifier) thay vì encoder nhỏ hay model decision tiếng Anh. |
| **ABISS** (`2607.23340`) & **PRACTIQ** (`2410.11076`) | • Chuẩn hóa **8 loại câu hỏi không trả lời được / mơ hồ**; chứng minh điểm yếu lớn nhất của LLM là đoán bừa ở `Nonexistent Filter Value` (giá trị lọc không tồn tại trong cột) và trộn lẫn giữa "câu khó" với "câu thiếu dữ liệu". | • Đưa taxonomy này vào **Unanswerable Detector + Value Probing**: bắt buộc kiểm tra tồn tại thực thể/cột/liên kết join trong DuckDB và rulebook trước khi phát nhãn `unanswerable` (theo rulebook §7), tách biệt rạch ròi giữa **`unanswerable` (dữ liệu thiếu)** và **`abstain` (mô hình không chắc chắn)**. |

---

## 4. Tác động lên Kế hoạch Thực nghiệm (Cập nhật E2–E5)

1. **Giữ `Qwen/Qwen3.5-9B` (`c2022362`) làm Đích chính, `Qwen/Qwen3-8B` (`b968826d`) làm Mốc 0 dựng pipeline.** Nếu chạy SFT/RL theo `HarnessSQL` (tùy chọn về sau trên dữ liệu `train` + synthetic DuckDB), cần Teacher mạnh hơn 9B (như `HarnessSQL` Table 7 chứng minh không dùng chính model 9B làm teacher) và giữ nguyên lượt lỗi tự sửa trong trajectory.
2. **Nâng cấp danh sách đấu vòng E3 (Decision & Abstain Gate):**
   $$\text{Code Gate + ProbGate (logprob + Self-Judge, 0B)} \quad \text{vs} \quad \text{KnowLine-4B-Gen5.5} \quad \text{vs} \quad \text{pplx-decider-flash-v1.2} \quad \text{vs} \quad \text{Jeffan-4B-2010} \quad \text{vs} \quad \text{d3-mini} \quad \text{vs} \quad \text{Quyet-1.0-Medium}$$
   Đặt mục tiêu ưu tiên: **hệ 1 model (`Qwen3.5-9B` + Self-Judge `P(Yes)` + ProbGate)** vừa tiết kiệm 9 GiB VRAM, vừa tăng throughput (chạy 2 worker song song trên 2× RTX 5090), vừa không dính lỗi sập miền OOD tiếng Việt. Chỉ giữ thêm Decision 4B nếu thắng ròng trên tập Holdout `train`!
3. **Sẵn sàng harness đánh giá phụ trợ với `huggingface-community-evals`:** Đã có sẵn `.agents/skills/huggingface-community-evals/scripts/inspect_vllm_uv.py` (cho `inspect-ai` + `vllm` local) để team kiểm tra nhanh `Qwen3.5-9B` trên tập tiếng Việt (`tridm/VMLU`) nếu cần đo định lượng trước khi lắp xong toàn bộ pipeline DuckDB.

---

> [!INFO] **Agent Attribution**
> Nghiên cứu bổ sung thực hiện bằng `hf` CLI (`v2.4.0`), truy vấn Parquet trực tiếp trên Hugging Face Datasets (`multimodalart/decision-index-leaderboard`), đọc Markdown từ Hugging Face Papers API, bóc header `.safetensors` và đo tokenizer cục bộ bởi **omp (`google-antigravity/gemini-3.8-flash`)** ngày 2026-11-11.
