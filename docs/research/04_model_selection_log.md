---
id: "04_model_selection_log"
title: "Báo cáo so sánh và nhật ký lựa chọn model cho DataMate"
category: "research"
status: "active"
last_updated: "2026-11-11"
author: "Antigravity"
model: "google-antigravity/gemini-3.8-flash"
role: "System Architect / Model Evaluator"
source_ref: "Yêu cầu lập tài liệu so sánh, lựa chọn và ghi lịch sử kiểm thử/loại bỏ model cho DataMate"
tags:
  - research
  - models
  - benchmark
  - selection-log
  - decision-record
---

# Báo cáo so sánh và nhật ký lựa chọn model cho DataMate

Tài liệu này tổng hợp bằng chứng hiện có để chọn các model cho pipeline suy luận offline của DataMate, ghi rõ **trạng thái hiện tại** và **nguyên nhân chấp nhận hoặc loại bỏ** của từng model, đồng thời đóng vai trò **nhật ký lịch sử chính thức** cho mọi vòng kiểm thử thực nghiệm tiếp theo trên tập `train` (tuyệt đối không đánh giá/tinh chỉnh trên `public_test` hoặc `private_test`).

> [!IMPORTANT] **Kết luận tại thời điểm 2026-11-11**
> **Chưa có model LLM chính hay Decision model nào ở trạng thái `ACCEPTED`** để đóng gói nộp bài vì pipeline end-to-end (`src/datamate/`) chưa hoàn thiện để chạy benchmark PA trên `train`.
> - **Cấu hình chạy thử đầu tiên (`BASELINE_CANDIDATE`):** **P1** (`Qwen/Qwen3-8B` đơn lẻ + Rules/Code Gate, **8,19B**) để làm mốc dựng pipeline trên `vLLM v0.10.1.1`; **mục tiêu chính dự kiến ở E2 (`CANDIDATE` #1):** **`Qwen/Qwen3.5-9B`** (**9,653B**, #1 SEA-HELM VI ≤15B `71,93`, 262K ctx) ghép với `Code Gate + ProbGate` (0B) hoặc Decision 4B (`KnowLine-4B-Gen5.5` / `pplx-decider-flash-v1.2` / `d3-mini`, tổng **13,86–14,31B**).
> - **Đã chuyển sang `REJECTED` 40+ checkpoint ở các vai trò inference** (cộng 6 model API dev-only) do vi phạm quy chế (cutoff 26/10/2026, licence `NC`/`other`/thiếu licence, vượt trần 15B, thiếu hỗ trợ `vi`), sai tác vụ (TTS), chất lượng kiểm chứng bằng chứng thấp hơn đoán ngẫu nhiên, hoặc kết quả pilot làm hỏng nghĩa/tên sản phẩm.
> - **Rào cản hạ tầng quan trọng mới xác minh:** Base image khuyến nghị `vllm/vllm-openai:v0.10.1.1` **chỉ hỗ trợ** `Qwen3`, `Qwen2` (XiYanSQL/Qwen2.5), `Mistral3`, `Gemma3`, `Phi3`; **chưa hỗ trợ** `Qwen3.5` (`Qwen3.5-9B`, `d3-mini`, `Quyet-1.0-Medium`, `OneJev1.5/1.6-4B`, `KnowLine-4B`) và `Gemma4` (`gemma-4-12B-it`). Để thử nhóm này trong vLLM, cần nâng base image (đã kiểm `vllm v0.32.0` có đủ cả hai kiến trúc). Xem thêm báo cáo bổ sung [`06_hf_skills_deep_research_update.md`](06_hf_skills_deep_research_update.md).

---

## 1. Quy ước trạng thái và tiêu chuẩn sàng lọc

Trạng thái trong tài liệu này ánh xạ trực tiếp sang trường `status` của `models/manifest.toml` ([ADR 0002](../adr/0002_model_registry_and_selection.md)):

| Trạng thái trong log | Giá trị `manifest.toml` | Ý nghĩa và điều kiện chuyển trạng thái |
|---|---|---|
| **`ACCEPTED`** | `selected` | Đã vượt qua toàn bộ **Hard Gates** và thắng bài benchmark có đôi end-to-end trên các business giữ riêng trong `train` (PA cao nhất trong nhóm, xác minh lặp lại $|\Delta \text{PA}| \le 0.03$, đo đạt VRAM và $\le 40\text{ s/câu}$ trên RTX 5090). |
| **`BASELINE_CANDIDATE`** | `candidate` | Đạt Hard Gates sơ bộ và tương thích sẵn (hoặc gần với baseline kiến trúc v2). Dùng làm mốc 0 để so sánh mọi phương án khác. |
| **`CANDIDATE`** | `candidate` | Đủ điều kiện quy chế nhưng còn rào cản kỹ thuật (ví dụ cần nâng vLLM image, kiểm tra pháp lý bổ sung, hoặc chưa có số đo DataMate). Chờ kiểm thử ở giai đoạn E1–E5. |
| **`REJECTED`** | `rejected` | Loại khỏi đường đua nộp bài. **Không đưa vào image inference**; giữ lại bản ghi trong log này để tránh team khảo sát hoặc thử lại sai lầm cũ. |

### 1.1. Các Hard Gates bắt buộc (vi phạm = `REJECTED` ngay)

Theo [`Rule_submission.md`](../00_reviews/Rule_submission.md) §2–3, [`Evaluation.md`](../00_reviews/Evaluation.md) và [`Docker_guideline.md`](../00_reviews/Docker_guideline.md):

1. **Cutoff công bố:** Trọng số công khai trên Hugging Face **trước `2026-10-26` (UTC)**. Nếu nhánh `main` có commit sau mốc này, bắt buộc phải ghim commit SHA trước ngày 26/10/2026 và xác minh đầy đủ file weights tại SHA đó.
2. **Giấy phép (Licence):** Cho phép sử dụng trong cuộc thi/thương mại; loại `CC-BY-NC-*`, custom `NC`, GPL copyleft hoặc licence không rõ (`None` / `other` chưa xác minh).
3. **Ngân sách 15B tham số:** $\sum \text{params} \le 15.000.000.000$ tính trên **tất cả** model dùng lúc suy luận (LLM, decision, normalizer, embedder, reranker), **kể cả khi không nạp đồng thời**, tính toàn bộ MoE experts, vision encoder chưa tách bỏ và các file readout rời (như `readout.safetensors`). Quantization không làm giảm số tham số.
4. **Offline & Phần cứng:** Không truy cập mạng, không tải code/tokenizer lúc chạy; image giải nén $\le 100\text{ GB}$; chạy trong $\le 6\text{ giờ}$ cho ~500 câu hỏi (tính cả thời gian load model, còn lại ~40–42 s/câu) trên `2 × RTX 5090` (32 GB VRAM/GPU, Blackwell `sm_120`, CUDA $\ge 12.8$, 512 GB RAM).
5. **Tính lặp lại:** Greedy decoding, cố định seed và batch; chênh lệch giữa hai lần chạy $|\Delta \text{PA}| \le 0.03$.

### 1.2. Tương thích runtime đã kiểm chứng trên mã nguồn vLLM

Kiểm tra trực tiếp file `vllm/model_executor/models/registry.py` của các release vLLM trên GitHub (ngày 2026-11-11):

| Kiến trúc (`config.json` → `architectures`) | Model đại diện | `vLLM v0.10.1.1` (Image BTC gợi ý) | `vLLM v0.32.0` (2026-10-18) | Hệ quả triển khai |
|---|---|---|---|---|
| `Qwen3ForCausalLM` | `Qwen3-8B`, `Qwen3-14B`, `Qwen3-4B`, `Qwen3-0.6B` | **Có** | **Có** | Chạy thẳng trên image khuyến nghị của BTC. |
| `Qwen2ForCausalLM` | `XiYanSQL-7B/14B`, `Qwen2.5-Coder`, `DeepSeek-R1-Distill` | **Có** | **Có** | Chạy thẳng trên image khuyến nghị. |
| `Mistral3ForConditionalGeneration` | `Ministral-3-8B/14B` | **Có** | **Có** | Chạy thẳng trên image khuyến nghị. |
| `Gemma3ForConditionalGeneration` | `gemma-3-12b-it` | **Có** | **Có** | Chạy thẳng, nhưng repo bị gated + licence riêng. |
| `Phi3ForCausalLM` | `microsoft/phi-4` | **Có** | **Có** | Chạy thẳng trên image khuyến nghị. |
| `Qwen3_5ForConditionalGeneration` / `Qwen3_5Model` | `Qwen3.5-9B`, `Qwen3.5-4B`, `d3-mini`, `Quyet-1.0-Medium`, `OneJev1.5-4B` | **KHÔNG** | **Có** | Nếu dùng Qwen3.5 hoặc `d3-mini`/`Quyet-1.0-Medium` qua vLLM, **bắt buộc nâng base image** (hoặc chạy `transformers==5.17.0` + `trust_remote_code` tách riêng với rủi ro tốc độ). |
| `Gemma4UnifiedForConditionalGeneration` | `gemma-4-12B-it` | **KHÔNG** | **Có** | Bắt buộc nâng base image nếu chạy bằng vLLM. |

---

## 2. Bảng tổng hợp trạng thái toàn bộ model đã khảo sát

> [!NOTE] **Ghi chú đếm tham số `d3-*`**
> Hub API `safetensors.total` của Hugging Face chỉ đọc các file nằm trong `model.safetensors.index.json`, **bỏ sót `readout.safetensors`** (lớp phân loại System One). Header thực tế tại revision ghim:
> - `vllm-sr/d3-mini`: `4.539.265.536` (2 shards) + `652.800` (`readout.safetensors`) = **`4.539.918.336`**
> - `vllm-sr/d3-nano`: `2.213.241.664` (`model.safetensors`) + `522.240` (`readout.safetensors`) = **`2.213.763.904`**
> - `vllm-sr/d3-flash`: `8.392.695.024` (4 shards) + `1.044.480` (`readout.safetensors`) = **`8.393.739.504`**

### 2.1. Vai trò 1 — LLM chính (`planner` / `semantic_extractor` / `formatter`)

| Model (Hugging Face ID) | Tham số (chính xác) | Trọng số BF16 | Context (`max_pos`) | Licence | Revision ghim (ngày UTC) | Trạng thái | Nguyên nhân chính / Điều kiện xét tiếp |
|---|---:|---:|---:|---|---|---|---|
| [`Qwen/Qwen3-8B`](https://huggingface.co/Qwen/Qwen3-8B) | 8.190.735.360 | 15,26 GiB | 40.960 | Apache-2.0 | `b968826d9c46dd6066d109eabc6255188de91218` (2025-07-26) | **`BASELINE_CANDIDATE`** | Chạy sẵn trên `vLLM v0.10.1.1`; có số đo tiếng Việt (63,5 thinking); còn dư **6,81B** cho Decision/Helper. Cần chặn 31.079 token CJK và đo tốc độ ở greedy thinking. |
| [`Qwen/Qwen3.5-9B`](https://huggingface.co/Qwen/Qwen3.5-9B) | 9.653.104.368 | 17,98 GiB | 262.144 | Apache-2.0 | `c202236235762e1c871ad0ccb60c8ee5ba337b9a` (2026-03-02) | **`CANDIDATE`** | Context 262k, BFCL v4 tự báo cáo 66,1, còn dư **5,35B** (vừa `d3-mini`/`Quyet-1.0-Medium`). **Chờ nâng vLLM image** (không chạy trên `v0.10.1.1`) và cần đo tiếng Việt/CJK. |
| [`feyninc/sqrl-9b`](https://huggingface.co/feyninc/sqrl-9b) | 9.653.104.368 | 17,98 GiB | 262.144 | Apache-2.0 | `654a17a8a7` (2026-07-07) | **`CANDIDATE`** *(nhánh thử SQL E2)* | Fine-tune từ `Qwen3.5-9B` (10,2k trajectory `Qwen3.6-35B-A3B` + CISPO RL), BIRD-dev **66,6% pass@1 / 69,8% vote@8** với `<sql>` probe DB. Ghi `language: en` $\rightarrow$ bắt buộc kiểm nguy cơ mất tiếng Việt ở E2. |
| [`ServiceNow-AI/Apriel-1.6-15b-Thinker`](https://huggingface.co/ServiceNow-AI/Apriel-1.6-15b-Thinker) | 14.863.859.712 | 27,69 GiB *(29,73 GB)* | 262.400 | MIT | `5810d5f172` (2025-12-22) | **`CANDIDATE`** *(dự phòng Tier 2)* | CJK vocab chỉ **2,87%** (`3.765/131.072`), AA Index 57, Tau2 Telecom 69, IFBench 69. Còn dư chỉ **136M**, sát trần 32 GB 1 GPU và chưa có số đo tiếng Việt. |
| [`google/gemma-4-12B-it`](https://huggingface.co/google/gemma-4-12B-it) | 11.959.730.224 | 22,28 GiB (`23,92 GB`) | 262.144 *(sliding 1024)* | Apache-2.0 *(link điều khoản Gemma 4)* | **`707f0a3b8a3c7ad586ed01e27eafbad8a27dd0f7`** (2026-07-20) | **`CANDIDATE`** *(hẹp ngân sách)* | Phải ghim SHA cũ (SHA `main` `43c9d014` ngày 2026-10-30 **sau cutoff**). Chỉ còn **3,04B** ⇒ **loại bỏ `d3-mini`/`Quyet-Medium`** khi dùng Gemma 4. Không có trong `vLLM v0.10.1.1`. |
| [`Qwen/Qwen3-14B`](https://huggingface.co/Qwen/Qwen3-14B) | 14.768.307.200 | 27,51 GiB | 40.960 | Apache-2.0 | `40c069824f4251a91eefaf281ebe4c544efd3e18` (2025-07-26) | **`CANDIDATE`** *(single-model)* | Chạy sẵn trên `vLLM v0.10.1.1`; tiếng Việt 66,1 (thinking) / 43,2 (non-thinking). Chỉ còn dư **231,7M** ⇒ không thêm được embedder/decision model; VRAM 27,51 GiB sát 32 GiB 1 GPU. |
| [`mistralai/Ministral-3-8B-Instruct-2512`](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512) | 8.918.026.240 | 9,70 GiB *(chỉ tính 1 bộ shard)* | 262.144 | Apache-2.0 | `5b26027e7b19eeb4b7352e1fed3926375dd2cb4d` (2026-07-15) | **`CANDIDATE`** *(ưu tiên thấp)* | Chạy được trên `vLLM v0.10.1.1`, context 262k, còn dư **6,08B**. Chưa có bằng chứng tiếng Việt và Text-to-SQL; đóng gói cần loại bản `consolidated.safetensors` trùng lặp. |
| [`mistralai/Ministral-3-14B-Instruct-2512-BF16`](https://huggingface.co/mistralai/Ministral-3-14B-Instruct-2512-BF16) | 13.945.031.680 | 25,97 GiB *(1 bộ shard)* | 262.144 | Apache-2.0 | `3cea74c1ebaf5ce5f5a2553de470e2ceab825142` (2026-07-15) | **`CANDIDATE`** *(ưu tiên thấp)* | Chạy trên `vLLM v0.10.1.1`, còn dư **1,05B** (đủ embedder + normalizer, không đủ 4B decision). Chưa có bằng chứng tiếng Việt/SQL. |
| [`XGenerationLab/XiYanSQL-QwenCoder-7B-2504`](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-7B-2504) | 7.615.616.512 | 14,19 GiB | 32.768 | Apache-2.0 | `afe320fcaf18bee342174b4e35e5a481ae93719f` (2026-10-13) | **`CANDIDATE`** *(dự phòng chuyên SQL)* | BIRD dev 62,13% (SQLite, M-Schema). **Không đủ ngân sách để ghép đôi với LLM 8B** (`8,19B + 7,62B = 15,81B > 15B`); nếu dùng làm LLM chính, khả năng đọc tiếng Việt/rulebook kém hơn dòng chung. |
| [`XGenerationLab/XiYanSQL-QwenCoder-14B-2504`](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-14B-2504) | 14.770.033.664 | ~27,5 GiB | 32.768 | Apache-2.0 | `ddf72719ac2e705b08472eb87df05a65b70f2935` (2026-10-13) | **`CANDIDATE`** *(ưu tiên thấp)* | BIRD dev 65,32% (SQLite, M-Schema). Chỉ còn 230M dư; chỉ đánh giá nếu `Qwen3-8B`/`14B` yếu ở cú pháp SQL phức tạp. |
| [`Qwen/Qwen3-4B-Instruct-2507`](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | 4.022.468.096 | ~7,5 GiB | 262.144 | Apache-2.0 | `cdbee75f17c01a7cc42f958dc650907174af0554` (2025-09-17) | **`CANDIDATE`** *(dự phòng tốc độ)* | Chỉ dùng nếu hệ thống cần ghép cùng `d3-flash` (`8,39B`) hoặc gặp áp lực timeout 6 giờ; tiếng Việt 58,6 (thinking) / 38,3 (non-thinking) trên Qwen3-4B report. |
| [`Snowflake/Arctic-Text2SQL-R1-7B`](https://huggingface.co/Snowflake/Arctic-Text2SQL-R1-7B) | 7.615.616.512 | ~14,2 GiB | — | Apache-2.0 | `2d73facaf7e15831d0b918d219e0d565f113f592` (2025-05-29) | **`REJECTED`** *(tác vụ hẹp)* | Card **tuyên bố không hỗ trợ tác vụ văn bản chung** (chỉ sinh SQLite execution-accuracy trên benchmark tiếng Anh); không đáp ứng đọc README/rulebook tiếng Việt và formatter hội thoại. |
| [`seeklhy/OmniSQL-7B`](https://huggingface.co/seeklhy/OmniSQL-7B) | 7.615.616.512 | ~14,2 GiB | — | Apache-2.0 | `af4eed67f561bbeea555c017dae4b38b93bac2eb` (2025-03-06) | **`REJECTED`** *(tác vụ hẹp)* | Card nêu rõ chuyên **tiếng Anh / SQLite**, không phải DuckDB & tiếng Việt; không có lý do thử khi `XiYanSQL-7B` và `Qwen3-8B` có cùng ngân sách. |
| [`microsoft/phi-4`](https://huggingface.co/microsoft/phi-4) | 14.659.507.200 | ~27,3 GiB | **16.384** | MIT | `2db69c1c3e91a05d2c64a3185acfbaf36f744e25` (2026-07-14) | **`REJECTED`** *(context ngắn)* | Context tối đa chỉ **16.384 token** (ngưỡng an toàn 80% = 13,1k), quá sát với phần tĩnh tối đa ~9,9k + catalog + vòng lặp sửa SQL 3 bước; chiếm gần hết 15B nhưng thiếu chứng cứ tiếng Việt. |
| [`google/gemma-3-12b-it`](https://huggingface.co/google/gemma-3-12b-it) | 12.187.325.040 | ~22,7 GiB | — | Gemma terms | `96b6f1eccf38110c56df3a15bffe176da04bfd80` (2025-03-21) | **`REJECTED`** *(thế hệ cũ + gated)* | Repo gated không kiểm được lịch sử commit, ràng buộc Gemma terms cũ, và bị thay thế trực tiếp bởi `gemma-4-12B-it` (Apache-2.0, nhẹ tham số hơn). |
| [`Qwen/Qwen2.5-14B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct) / [`Coder-14B`](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct) / [`DeepSeek-R1-Distill-Qwen-14B`](https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-14B) / [`Mistral-Nemo-Instruct-2407`](https://huggingface.co/mistralai/Mistral-Nemo-Instruct-2407) | 12,25B–14,77B | ~22,8–27,5 GiB | 32k–131k | Apache-2.0 / MIT | trước 2025-08 | **`REJECTED`** *(thế hệ cũ)* | Cùng ngân sách 12–14,8B nhưng đã có thế hệ kế nhiệm (`Qwen3-14B`, `Qwen3.5-9B`, `Gemma 4 12B`, `XiYanSQL-14B-2504`) vượt trội về suy luận/tool-calling; không chia ngân sách thử nghiệm cho nhánh cũ trừ khi thế hệ mới lỗi. |
| [`prism-ml/Ternary-Bonsai-2-9B-gguf`](https://huggingface.co/prism-ml/Ternary-Bonsai-2-9B-gguf) | ~9,41B *(ước lượng card)* | — | — | Apache-2.0 | `5b2abb02` (pre-cutoff) / `82265ccc` (2026-11-04) | **`REJECTED`** *(hạ tầng & cutoff)* | Bản `main` sau cutoff; định dạng GGUF ternary đòi hỏi kernel `llama.cpp` đặc biệt không tương thích vLLM / `xgrammar` structured output; số tham số chính xác không có trong Hub API. |
| [`runelab-ai/Hati-Glint-SQL-9B-v1`](https://huggingface.co/runelab-ai/Hati-Glint-SQL-9B-v1) | 9.653.104.368 | 17,98 GiB | 262.144 | Apache-2.0 | `5fa96483e5` (2026-10-24) | **`REJECTED`** *(lệch ngôn ngữ)* | Fine-tune từ `Qwen3.5-9B` cho tiếng Thổ Nhĩ Kỳ + Anh (`tr, en`); dùng làm bằng chứng công thức SFT+feedback cho `Qwen3.5-9B`, không dùng trực tiếp cho tiếng Việt. |
| [`AlioLeuchtmann/flash-sqlite`](https://huggingface.co/AlioLeuchtmann/flash-sqlite) | 2.213.241.664 | ~4,12 GiB | 262.144 | Apache-2.0 | `1d4e636366` (2026-10-18) | **`REJECTED`** *(2B tiếng Anh)* | BIRD hidden test **73,73% EX** nhờ Single-Model Self-Judge `P(Yes)`; quá nhỏ & thuần EN SQLite để đọc `rulebook.md` tiếng Việt, chỉ học cơ chế Self-Judge. |
| [`birdsql/BIRD-Talon-14b`](https://huggingface.co/birdsql/BIRD-Talon-14b) / `7b` / `Zeno-7b` | 7,62B–14,77B | ~14–27,5 GiB | 32.768 | **Không có** | `4169094cd3` (2026-03-02) | **`REJECTED`** *(thiếu licence)* | Không có file `LICENSE`, `README.md` hay tag giấy phép trên HF Hub $\rightarrow$ vi phạm Hard Gate pháp lý. |
| [`nvidia/NVIDIA-Nemotron-Nano-9B-v2`](https://huggingface.co/nvidia/NVIDIA-Nemotron-Nano-9B-v2) / [`zai-org/GLM-4.6V-Flash`](https://huggingface.co/zai-org/GLM-4.6V-Flash) | 8,89B / 10,29B | ~16,6–19,2 GiB | 131.072 | NVIDIA OML / MIT | `6533e8de` / `411bb4d7` | **`REJECTED`** *(thiếu `vi`)* | Model card Nemotron chỉ hỗ trợ 6 ngôn ngữ `en, es, fr, de, it, ja`; GLM-4.6V-Flash chuyên `zh, en` VLM. |
| `Qwen/Qwen3.6-35B-A3B` (~35B MoE), `Qwen/Qwen3.8-27B` (~27B), `openai/gpt-oss-20b` (~20B MoE) | 20B–35B | — | — | Apache-2.0 | — | **`REJECTED`** *(vượt 15B)* | Vi phạm cứng điều kiện **$\le 15\text{B}$ tổng tham số** (MoE tính toàn bộ tham số, không tính active parameters). |

### 2.2. Vai trò 2 — Decision / Judge (`decision_gate` — System One, tùy chọn)

> Lưu ý: Trọng số `Qwen3.5-*` đòi hỏi `vLLM >= v0.32.0` hoặc nạp bằng `transformers==5.17.0` + `trust_remote_code` tách riêng (phải vendor code và bắt buộc `batch_size = 1` để đảm bảo tính lặp lại).

| Model (Hugging Face ID) | Tham số (gồm readout) | Licence | Revision ghim (ngày UTC) | Nền | Trạng thái | Nguyên nhân chính / Điều kiện xét tiếp |
|---|---|---|---|---|---|---|
| **Code Gate + ProbGate + Self-Judge** *(0 tham số ngoài)* | **0** | N/A | N/A | Logic + Logprob LLM chính | **`BASELINE_CANDIDATE`** | Kiểm đủ ngữ cảnh, SQL chạy được trên DuckDB, đúng shape/type, kỳ $\le$ `as_of_date`, lọc logprob `bottom-t` token phi-từ-khóa ([ProbGate `2404.16659`](https://huggingface.co/papers/2404.16659)) và Self-Judge `P(Yes)`. Là mốc bắt buộc: **chỉ giữ Decision model rời nếu chứng minh PA cao hơn trên Holdout OOD**. |
| [`PelaAI/KnowLine-4B-Gen5.5`](https://huggingface.co/PelaAI/KnowLine-4B-Gen5.5) | **4.659.865.088** | Apache-2.0 | **`779944d2`** (2026-10-22) | Qwen3.5-4B | **`CANDIDATE`** *(#1 bảng 4B hợp lệ)* | **Full 55,99** trên Decision Index parquet (vượt `d3-mini` +6,02đ), RAGTruth 0,8091, HoVer 0,8808, When2Call 0,9047, **35,2 ms**. Lưu ý card ghi hỗ trợ chính `en, zh` và lặp prompt ngắn 2 lần. |
| [`perplexity-ai/pplx-decider-flash-v1.2`](https://huggingface.co/perplexity-ai/pplx-decider-flash-v1.2) | **4.539.265.536** *(+ readout)* | Apache-2.0 | **`9ff7cf98`** (2026-10-19) | Qwen3.5-4B *(distill 27B)* | **`CANDIDATE`** *(#1 OOD nhóm 4B)* | **Full 54,29**, **`new_domains_eq = 52,07` cao nhất nhóm 4B**, RAGTruth 0,8248, HoVer 0,8620, 74,8 ms. Dùng package `pplx_decider` + `readout.safetensors`. |
| [`tattrongvu/Jeffan-4B-2010`](https://huggingface.co/tattrongvu/Jeffan-4B-2010) | **4.205.751.296** | Apache-2.0 | **`937a008f`** (2026-10-22) | Qwen3.5-4B *(pure text)* | **`CANDIDATE`** | **Full 52,21**, `Qwen3_5ForCausalLM` thuần (có `jeffan_vllm` plugin, 35–50 ms), không cần head rời; card tự cảnh báo chất lượng trên ngôn ngữ khác tiếng Anh. |
| [`vllm-sr/d3-mini`](https://huggingface.co/vllm-sr/d3-mini) | **4.539.918.336** *(4.539.265.536 + 652.800)* | Apache-2.0 | **`bd0090dd758d32ba59ef5c749910a8e87fc4391f`** (2026-10-17) | Qwen3.5-4B | **`BASELINE_CANDIDATE`** | **Full 49,97** trên parquet hiện tại (edition cũ 52,61), When2Call 0,845, RAGTruth 0,716, HoVer 0,815, 50,4 ms. **Phải ghim rev** (`main` có commit `2026-10-30` sau cutoff); ghép với `Qwen3-8B`/`Qwen3.5-9B` vừa dưới 15B. |
| [`OmniJev/OneJev1.6-4B`](https://huggingface.co/OmniJev/OneJev1.6-4B) | **4.539.265.536** | Apache-2.0 | **`bb248003b6`** (2026-10-24) | Qwen3.5-4B | **`CANDIDATE`** *(nhanh nhất 27,2 ms)* | Thế hệ kế nhiệm của `OneJev1.5-4B` (nhẹ hơn 0,64B và trễ giảm 4× xuống **27,2 ms**), RAGTruth **0,8338**, HoVer 0,8690, When2Call 0,8836; nhưng `new_domains` thấp hơn (**39,15**). |
| [`chinhnc/Quyet-1.0-Medium`](https://huggingface.co/chinhnc/Quyet-1.0-Medium) | 4.659.865.088 | Apache-2.0 | `bd509d64070e8ff39328e0b883ac86b9313d15f0` (2026-10-10) | Qwen3.5-4B *(merged LoRA)* | **`CANDIDATE`** *(ưu tiên thử tiếng Việt)* | Ghi nhận **"Also tuned for Vietnamese"**; tối đa 10 lựa chọn/lượt, prompt 8k/state 6k. Cần đấu trực tiếp với `KnowLine-4B`/`pplx-decider-flash`/`d3-mini`/`ProbGate` trên DataMate train. |
| [`baselabs/elephant-1`](https://huggingface.co/baselabs/elephant-1) *(MIT, 9,41B)* & [`PelaAI/KnowLine-9B-Gen1`](https://huggingface.co/PelaAI/KnowLine-9B-Gen1) *(Apache-2.0, 9,65B)* | 9,41B / 9,65B | MIT / Apache-2.0 | `b3f8a934` (`10-22`) / `4083a79a` (`10-25`) | Qwen3.5-9B | **`CANDIDATE`** *(chỉ khi hạ LLM xuống 4B)* | **Full 60,26 / 58,44** (`elephant-1` RAGTruth 0,8526, new_domains 57,49). Vượt 15B nếu ghép cùng LLM 8B/9B; chỉ xét nếu thử tổ hợp `Qwen3.5-4B` + `elephant-1` (`14,07B`). |
| [`vllm-sr/Decision-2.0-Nox-4B`](https://huggingface.co/vllm-sr/Decision-2.0-Nox-4B) | 4.208.383.488 | Apache-2.0 | `ae269ecf34` (2026-10-10) | Qwen3.5-4B-Base (`Decision2Model`) | **`CANDIDATE`** *(ưu tiên thấp)* | Jev Decision Index 43,80, When2Call 0,6153, RAGTruth 0,6803 — yếu hơn `d3-mini` ở kiểm chứng chứng cứ dù trễ 12,9 ms. |
| [`chinhnc/Quyet-1.0-Small`](https://huggingface.co/chinhnc/Quyet-1.0-Small) | 327.609.601 | Apache-2.0 | `f007dfeb4874f0f3b3a3cc0a63f4d4192164c1c2` (2026-10-10) | SEA-LION-ModernBERT-300M | **`CANDIDATE`** *(dự phòng nhẹ)* | Chỉ chiếm 0,33B (ghép vừa cả `Gemma 4 12B` và `Ministral-3-14B`), "tuned for Vietnamese", 8.192 token. Không có benchmark công bố. |
| [`Qwen/Qwen3-0.6B`](https://huggingface.co/Qwen/Qwen3-0.6B) | 751.632.384 | Apache-2.0 | `c1899de289a04d12100db370d81485cdf75e47ca` (2025-07-26) | Qwen3-0.6B | **`CANDIDATE`** *(dự phòng đọc logit)* | Chạy thẳng trên `vLLM v0.10.1.1`; dự phòng nếu không nâng base image. Chưa kiểm năng lực gate. |
| [`fastino/GLiDE-9B`](https://huggingface.co/fastino/GLiDE-9B) (7,94B), `apertixai/cerno-9b/4b-v1.2`, `agentscope-ai/Piccolo-9B/4B`, `newsbang/adjudex-9b-v2`, `Dexy-Decision-9B-V2`, `Senova-4B-v4`, `BaseDecision-Dyno` | 4,21B–9,65B | Apache-2.0 / other | `2026-10-30` – `2026-11-05` | Qwen3.5 | **`REJECTED`** *(sau cutoff 26/10)* | Toàn bộ có commit đầu tiên hoặc commit release trên HF **sau `2026-10-26`** (cộng thêm `GLiDE-9B` khai báo `other`). |
| [`startlux-models/StartLux-Decision-v1.1-4B/9B-Instant`](https://huggingface.co/startlux-models/StartLux-Decision-v1.1-4B-Instant), `victorbennett/Verdin-4B-v1.1`, `bespokelabs/Bespoke-Nimble-9B-v3` | 4,21B–9,65B | **`cc-by-nc-4.0`** | `2026-09-30` – `2026-10-26` | Qwen3.5 | **`REJECTED`** *(licence NC)* | Giấy phép phi thương mại `CC-BY-NC-4.0`, bị cấm sử dụng. |
| [`chinhnc/Quyet-1.0-Large`](https://huggingface.co/chinhnc/Quyet-1.0-Large) | 31.273.088.876 | Apache-2.0 | `9a0f0511` (2026-10-10) | Gemma 4 | **`REJECTED`** *(vượt 15B)* | Riêng nó đã **31,27B**, gấp đôi trần 15B. |
| [`corners-ai/CoCo-Decision-4B`](https://huggingface.co/corners-ai/CoCo-Decision-4B) | 4.205.751.296 | **CC-BY-NC-4.0** | `9996920c` (2026-10-11) | Qwen3.5 | **`REJECTED`** *(licence NC)* | Giấy phép phi thương mại (`NC`), không phù hợp điều kiện sử dụng của cuộc thi. |
| [`everettjf/ezjev-4b-s2`](https://huggingface.co/everettjf/ezjev-4b-s2) | 4.539.265.536 | **`other`** | `92cc7636` (2026-10-06) | Qwen3.5 | **`REJECTED`** *(licence không rõ)* | Licence khai báo `other`, không đủ cơ sở pháp lý cho phép nộp bài. |
| [`vllm-sr/d3-nano`](https://huggingface.co/vllm-sr/d3-nano) (2,21B), [`d3-lite`](https://huggingface.co/vllm-sr/d3-lite) (0,85B), [`d3-edge`](https://huggingface.co/vllm-sr/d3-edge) (0,59B), [`Decision-2.0-Kai-0.6B`](https://huggingface.co/vllm-sr/Decision-2.0-Kai-0.6B) (~0,60B), [`convaiinnovations/laya`](https://huggingface.co/convaiinnovations/laya) (0,42B) | 0,42B–2,21B | Apache-2.0 | `462efc36` (nano) / `03560c26` (lite) / `c454ee39` (edge) | Qwen3.5 / Qwen3 / khác | **`REJECTED`** *(kém kiểm chứng bằng chứng)* | Trên RAGTruth F1: `d3-nano` đạt **0,295**, `d3-lite` **0,297**, `Kai-0.6B` **0,010**, `Laya` **0,488** — **thấp hơn mức đoán ngẫu nhiên 0,518**. `Laya` còn đảo 30% đáp án khi đổi thứ tự lựa chọn và rev mới `2026-11-09` sau cutoff. |

### 2.3. Vai trò 3 — Chuẩn hóa câu hỏi tiếng Việt (`question_normalizer`, tùy chọn)
Danh sách khảo sát đầy đủ các model nhỏ khác (`Toshiiiii1`, `yammdd`, `chamdentimem`, `qthuan2604/*`) xem tại [vi_normalization_models.md](vi_normalization_models.md).

| Model / Phương pháp | Tham số | Licence | Revision ghim (ngày UTC) | Trạng thái | Nguyên nhân chính / Bằng chứng thực tế trên `train` |
|---|---:|---|---|---|---|
| **Baseline Rule + Từ điển + Entity Linking** | **0** | MIT (code nội bộ) | N/A | **`BASELINE_CANDIDATE`** | Không sửa bậy SKU/số (`0/60` thay đổi chuỗi số; `12/12` giữ nghĩa & `12/12` giữ protected span trong human review pilot); LLM nhận đồng thời câu gốc + cặp diễn giải ứng viên. |
| [`nrl-ai/vn-spell-correction-base`](https://huggingface.co/nrl-ai/vn-spell-correction-base) | 225.950.976 | Apache-2.0 | `ba1e57fc3bacdfb22bfa20b19db7182a6d1b0b6b` (2026-08-16) | **`CANDIDATE`** *(chỉ bật nếu qua guard & thắng PA)* | Điểm OOD trên card cao nhất họ `nrl-ai` (80,21%, nhưng `telex_real_25` chỉ 19,15%, `forum_25` 65,84%). Chưa chạy pilot trên train; nếu thử bắt buộc kèm source-aware guard và giữ song song câu gốc. |
| [`peterhung/vietnamese-accent-marker-xlm-roberta`](https://huggingface.co/peterhung/vietnamese-accent-marker-xlm-roberta) | ~560M *(2,24 GB fp32 `.bin`)* | Apache-2.0 | `3c8f1900acd785594ba5ffbbf8079424a6a7503d` (2024-06-24) | **`CANDIDATE`** *(dự phòng không viết lại chữ)* | Token classification (528 nhãn), không sinh tự do nên ít làm biến dạng ký tự gốc hơn seq2seq; giới hạn 512 token. Cần đo thêm vì không sửa được teencode/sai chính tả. |
| [`hao0256/vit5-vietnamese-diacritics`](https://huggingface.co/hao0256/vit5-vietnamese-diacritics) | 225.950.976 | MIT | `6eb5cfe2c63f...` (2026-10-08) | **`CANDIDATE`** *(chưa test)* | Công bố trước 26/10, chỉ khôi phục dấu trên ViT5-base; cần kiểm tra rủi ro làm hỏng span như `vn-diacritic-vit5-base`. |
| [`nrl-ai/vn-diacritic-vit5-base`](https://huggingface.co/nrl-ai/vn-diacritic-vit5-base) | 225.950.976 | Apache-2.0 | `30ea5a9e4a0b9436e18915fd4dbb5876eaee7325` (2026-08-16) | **`REJECTED`** *(thất bại ở pilot review)* | Trên human review pilot ([`07_human_review_pilot`](../04_experiments/07_human_review_pilot.md)): làm **hỏng nghĩa 7/12** câu ngẫu nhiên và **2/2** câu mơ hồ mục tiêu, hỏng span 3/12. Trên [`06_source_rule_development`](../04_experiments/06_source_rule_development.md): làm **mất 10/52 bề mặt khớp nguồn** (9/60 câu). Không sửa được teencode/chính tả. |
| [`nrl-ai/vn-spell-correction-small`](https://huggingface.co/nrl-ai/vn-spell-correction-small) | 131.603.038 | Apache-2.0 | `32c09da013861cab106aca255949f6871a501965` (2026-08-16) | **`REJECTED`** *(thất bại ở pilot review)* | Liên tục tự thêm/sửa chữ số (`1/60` ở `00`, `2/60` ở `02`, `1/60` ở `06`); làm **hỏng nghĩa 4/12** câu và hỏng span **2/12** câu trong human review; tệ hơn rõ rệt so với baseline rule (`0/12` hỏng). Nếu cần thử lại seq2seq thì dùng bản `-base` có guard. |
| [`bmd1905/vietnamese-correction-v2`](https://huggingface.co/bmd1905/vietnamese-correction-v2) (395,9M) & [`vietnamese-correction`](https://huggingface.co/bmd1905/vietnamese-correction) (420,4M) | 395,9M / 420,4M | Apache-2.0 | `a3d34234` / `aef51738` (2024-04-17) | **`REJECTED`** *(chất lượng thấp)* | Đạt 52,04% trên OOD real-error (kém ~28 điểm so với `nrl-ai/vn-spell-correction-base` 80,21%); card không có metric và ví dụ tự báo còn sai. |
| [`nrl-ai/vn-diacritic-small`](https://huggingface.co/nrl-ai/vn-diacritic-small) | 131.603.038 | Apache-2.0 | `379ae2d3` (2026-08-16) | **`REJECTED`** *(không đạt ngưỡng gốc)* | Đạt 94,44% ở business-register, **không đạt ngưỡng tối thiểu 96%** do chính tác giả đặt ra. |
| [`nmcuong/ByT5-Vi-Normalization`](https://huggingface.co/nmcuong/ByT5-Vi-Normalization) | ~300M | MIT | `2a1a34cd` (2025-10-03) | **`REJECTED`** *(sai tác vụ)* | Chuẩn hóa TTS: đọc số thành chữ (`20.000 đồng/kg` $\rightarrow$ `hai mươi nghìn đồng...`), phá hủy câu hỏi số học/SQL. |
| [`visolex/visobert-normalizer-mix100`](https://huggingface.co/visolex/visobert-normalizer-mix100) | ~98M | **Không có** | `86731c2a` (2025-12-24) | **`REJECTED`** *(rủi ro licence)* | Không khai báo licence ở cả model lẫn base `uitnlp/visobert`, có khả năng dính dữ liệu ViLexNorm `CC-BY-NC-SA-4.0`, cần `trust_remote_code`. |
| `duckling2211/bartpho-teencode-vilexnorm` (396M), `protonx-models/protonx-legal-tc` (226M), `saeliddp/distilbert-viet-diacritic-restoration` (~43M) | 43M–396M | **NC** | — | **`REJECTED`** *(licence NC)* | `CC-BY-NC-SA-4.0`, `ProtonX v1.3-NC`, `CC-BY-NC-4.0` — bị cấm dùng theo quy chế. |

### 2.4. Vai trò 4 — Retrieval (`embedder` / `reranker`, tùy chọn)

Chỉ đưa vào nếu khi đo trên pipeline v2 hoàn chỉnh, tập rule cards + catalog vượt ngưỡng 80% context (32.768 token) hoặc truy xuất BM25 / exact-match không đủ ghép entity & cột.

| Model (Hugging Face ID) | Tham số | Licence | Revision ghim (ngày UTC) | Trạng thái | Ghi chú |
|---|---:|---|---|---|---|
| **Lexical / BM25 / RapidFuzz** *(0 tham số)* | **0** | MIT | N/A | **`BASELINE_CANDIDATE`** | Mặc định cho v2 trước khi thêm model embedding; không tốn VRAM/budget 15B. |
| [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) | 595.776.512 | Apache-2.0 | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` (2026-04-20) | **`CANDIDATE`** | Nhẹ (0,6B), cùng họ tokenizer Qwen3, hỗ trợ đa ngôn ngữ. |
| [`aisingapore/SEA-LION-ModernBERT-Embedding-600M`](https://huggingface.co/aisingapore/SEA-LION-ModernBERT-Embedding-600M) | 611.640.320 | **MIT** | `e2a3ec223f` (2026-08-25) | **`CANDIDATE`** | `ModernBERT` 8.192 ctx, tokenizer Gemma 3, hỗ trợ chính thức `vi` (paper `2606.03027`). |
| [`aisingapore/SEA-LION-E5-Embedding-600M`](https://huggingface.co/aisingapore/SEA-LION-E5-Embedding-600M) | 559.890.432 | **MIT** | `6a97cedd22` (2026-08-25) | **`CANDIDATE`** *(ưu tiên thấp hơn)* | `XLMRoberta` 514 ctx trên E5-large, tối ưu 11 ngôn ngữ SEA gồm `vi`. |
| [`Qwen/Qwen3-Reranker-0.6B`](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) | 595.776.512 | Apache-2.0 | `e61197ed45024b0ed8a2d74b80b4d909f1255473` (2026-04-16) | **`CANDIDATE`** | Ghép cùng `Qwen3-8B` + `d3-mini` + `Qwen3-Embedding-0.6B` vẫn dư ~852M dưới trần 15B. |
| [`intfloat/multilingual-e5-base`](https://huggingface.co/intfloat/multilingual-e5-base) | 278.044.162 | MIT | `d128750597153bb5987e10b1c3493a34e5a4502a` (2026-04-02) | **`CANDIDATE`** | Nhỏ nhất nhóm embedder (~0,28B), licence MIT sạch. |
| [`AITeamVN/Vietnamese_Embedding`](https://huggingface.co/AITeamVN/Vietnamese_Embedding) | 567.754.752 | Apache-2.0 | `dea33aa1ab339f38d66ae0a40e6c40e0a9249568` (2025-08-25) | **`CANDIDATE`** | Mạnh tiếng Việt; cần kiểm nguồn gốc dữ liệu dẫn xuất nếu chọn. |
| [`BAAI/bge-reranker-v2-m3`](https://huggingface.co/BAAI/bge-reranker-v2-m3) | 567.755.777 | Apache-2.0 | `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e` (2024-06-24) | **`CANDIDATE`** | Đa ngôn ngữ chuẩn, ~0,57B. |
| [`BAAI/bge-m3`](https://huggingface.co/BAAI/bge-m3) | ≈568M *(2,27 GB `.bin`)* | MIT | `5617a9f61b028005a4858fdac845db406aefb181` (2024-07-03) | **`CANDIDATE`** *(ưu tiên thấp)* | Không có file `.safetensors` trên Hub API; ưu tiên thử `Qwen3-Embedding-0.6B` / `multilingual-e5-base` trước. |

### 2.5. Nhóm Dev-Only / Tham chiếu (tuyệt đối KHÔNG vào `manifest.toml`)

Các model sau chỉ từng dùng qua API OpenRouter để sinh dữ liệu tham chiếu ở giai đoạn dev (`scripts/experiments/`) hoặc smoke test prototype; đều bị **`REJECTED` cho inference** do chạy qua API ngoài (vi phạm offline) hoặc > 15B:

- `nvidia/nemotron-3-ultra-550b-a55b:free` (550B MoE — dùng trong `04_qa_batch_results.md`, vi phạm cả offline lẫn 15B).
- `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` (30B — smoke test prototype).
- `nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3.5-super-vl:free`, `liquid/lfm-3-1.7b:free`, `liquid/lfm-2.5-2.6b:free` (dùng trong `reference_questions.py` / blind review; không dùng lúc nộp bài).

---

## 3. Bằng chứng định lượng hiện có (phân tách theo nguồn & điều kiện đo)

Không gộp điểm từ các benchmark khác tác vụ/khác harness thành một bảng xếp hạng chung.

### 3.1. Thực nghiệm trực tiếp trên dữ liệu `train` DataMate (chỉ có cho Normalizer)

| Nguồn thí nghiệm | Tập mẫu (`train` only) | Đối tượng đo | Kết quả chính (từ báo cáo gốc) | Diễn giải kỹ thuật |
|---|---|---|---|---|
| [`00_normalization_pilot`](../04_experiments/00_normalization_pilot.md) | 60 câu thực (6 business) + 46 câu xóa dấu nhân tạo | `vn-spell-correction-small` vs `vn-diacritic-vit5-base` (CPU Mac) | Phục hồi nguyên văn nhân tạo: **6/46** vs **13/46**; đổi chuỗi số tự nhiên: **1/60** vs **0/60**; hỏng bề mặt nguồn (`pilot_source_surface_scan`): **4/19** vs **2/19** (khi không guard). | Khôi phục dấu nhân tạo không đại diện cho chất lượng bảo toàn thực thể. |
| [`02_pilot_holdout_results`](../04_experiments/02_pilot_holdout_results.md) | 60 câu ngẫu nhiên (6 business khác) + 49 câu xóa dấu nhân tạo | `Raw` / `2-rule` / `spell-small` / `diacritic-base` | Phục hồi nhân tạo: `0 / 0 / 14 / 23` trên 49; đổi chuỗi số tự nhiên: `0 / 0 / 2 / 0` trên 60; giữ 6 bề mặt tên SP kiểm sau: `6/6` (raw/rules/gated-diacritic) vs `5/6` (unguarded spell & diacritic, gated-spell). | Cả hai model seq2seq không qua source-guard đều đã sửa nhầm tên sản phẩm có thật trong bảng. |
| [`06_source_rule_development`](../04_experiments/06_source_rule_development.md) | 60 câu dev (dùng rule theo nguồn) | `Rules` / `+ spell-small` / `+ diacritic-base` | Đổi chuỗi số: `0/60` / **`1/60`** / `0/60`; **mất bề mặt khớp nguồn**: `0/52` / `0/52` / **`10/52`** (trên 9/60 câu); latency Mac CPU: `89 ms` / `160 ms`. | `vn-diacritic-vit5-base` sửa mất 19,2% bề mặt từ vựng khớp cell trong file dữ liệu. |
| [`07_human_review_pilot`](../04_experiments/07_human_review_pilot.md) | 12 câu ngẫu nhiên + 2 câu mơ hồ mục tiêu (người đánh giá trực tiếp trên Langfuse, non-blind) | `2-rule baseline` vs `+ spell-small` vs `+ diacritic-base` | **Giữ đúng nghĩa (12 câu):** Rules **12/12**, spell-small **8/12**, diacritic-base **5/12**. **Giữ protected span:** Rules **12/12**, spell-small **10/12**, diacritic-base **9/12**. 2 câu mơ hồ: Rules **2/2**, spell **1/2**, diacritic **0/2**. | **Tín hiệu loại trực tiếp:** hai model nhỏ viết lại câu không guard gây hại nghiêm trọng hơn nhiều so với giữ nguyên câu + rules. |
| [`04_qa_batch_results`](../04_experiments/04_qa_batch_results.md) | 60 câu (6 business) chạy batch trên prototype SQLite yếu + `nemotron-3-ultra:free` | `Raw` / `2-rule` / `spell-small` / `diacritic-base` | PA: `-0.2667` (`6/22/32`) / `-0.2167` (`4/17/39`) / `-0.2500` (`6/21/33`) / `-0.1167` (`6/13/41`, gồm 10 câu lỗi parse JSON ở `biz_114`). | Pipeline SQLite prototype quá yếu (PA âm ở cả 4 nhánh) và provider ngoài không ổn định; **không dùng làm bằng chứng chọn model**. |

### 3.2. Bằng chứng công bố bên ngoài (không chuyển ngang sang PA của DataMate)

| Nhóm / Model | Benchmark & Phiên bản | Điều kiện đo / Nguồn | Điểm số đã ghi nhận | Giới hạn áp dụng cho DataMate |
|---|---|---|---|---|
| **Qwen3-8B** vs **Qwen3-14B** vs **Qwen3-4B** | Tiếng Việt: MLogiQA, INCLUDE, MT-AIME24, PolyMath | [Qwen3 Technical Report (arXiv 2505.09388)](https://arxiv.org/abs/2505.09388), Table 33 — **self-reported** | **Thinking avg:** 14B **66,1** \| 8B **63,5** \| 4B **58,6**.<br>**Non-thinking avg:** 14B **43,2** \| 8B **38,4** \| 4B **38,3**. | Đo kiến thức & toán/suy luận; không đo đọc bảng SME, DuckDB SQL hay từ lóng bán lẻ. Cho thấy khoảng cách lớn giữa Thinking (+25 điểm) và Non-thinking trên tiếng Việt. |
| **SEA-HELM** *(tham chiếu khu vực)* | Tiếng Việt tổng hợp | [SEA-HELM leaderboard](https://leaderboard.sea-lion.ai) (snapshot 2026-09-18) — **độc lập** | Gemma 4 E2B **61,19**; SEA-LION v4.5 E2B **61,95**; MERaLiON 2 10B **51,89**; Tiny Aya Water 3B **32,15**. *(Gemma 4 31B 77,09 & Qwen 3.6 27B 76,12 > 15B).* | Thiếu vắng hoàn toàn `Qwen3-8B`, `Qwen3.5-9B`, `Gemma 4 12B`, `Ministral-3` trên bảng đã đọc $\rightarrow$ không xếp hạng được các ứng viên chính. |
| **XiYanSQL-14B / 7B-2504** | BIRD dev (SQLite) | Model card — **self-reported** | 14B: **65,32%** (M-Schema) / **60,17%** (DDL).<br>7B: **62,13%** (M-Schema) / **57,43%** (DDL). | Tiếng Anh + SQLite; chưa có bằng chứng hiểu rulebook tiếng Việt hay dialect DuckDB. |
| **Qwen3.5-9B** vs **Qwen3.5-4B** | BFCL v4 (tool calling aggregate) | Model card `Qwen/Qwen3.5-9B` — **self-reported** | 9B: **66,1** \| 4B: **50,3**. | Đo gọi hàm tiếng Anh trên harness của BFCL, không có số tiếng Việt tương đương. |
| **d3-mini** vs **OneJev1.5-4B** vs **Gemma-4-12B (logit)** vs **d3-nano/lite/Kai/Laya** | Jev Decision Index (`52da94d9`, 2026-10-14, 165 hệ thống) | Độc lập cộng đồng (RTX PRO 6000) | `d3-mini`: Full **52,61**, When2Call **0,845**, RAGTruth **0,716**, HoVer **0,815**, ECE 0,056, **50,4 ms**.<br>`OneJev1.5-4B`: Full **49,17**, When2Call **0,902**, RAGTruth **0,831**, HoVer **0,869**, ECE 0,034, **112,6 ms**.<br>`Gemma-4-12B (decisio logit)`: Full **47,47**, RAGTruth **0,696**.<br>`d3-nano`: Full 38,86, RAGTruth **0,295**. | Toàn bộ là benchmark **tiếng Anh**. Khảo sát độc lập (Deußer et al., Vals AI, Li) cảnh báo các model System One **giảm mạnh trên ngôn ngữ ít tài nguyên**, calibration (ECE/ngưỡng) không tự chuyển giữa miền, và yếu ở bài toán số học (`CRUXEval`/`GSM8K` 0,49–0,70). |
| **vn-spell-correction-base** | OOD real-error (n=200, 7 lát cắt) & synthetic 8-split grid | Model card `nrl-ai` — **tác giả tự đo** | Real-error OOD: **80,21%** (`forum_25`: **65,84%**, `telex_real_25`: **19,15%**), cao hơn `bmd1905` (**52,04%**) và `Toshiiiii1` (**78,19%**). | Dù cao nhất nhóm small normalizer nhưng vẫn yếu ở teencode/Telex thực tế và chưa thử bảo toàn SKU trên DataMate. |

---

## 4. So sánh các tổ hợp kiến trúc trong trần 15B

Vì quy chế cộng gộp **mọi** tham số của tất cả model dùng lúc inference, việc chọn LLM chính và các model phụ thuộc vào nhau theo **bài toán đánh đổi (trade-off) 15B**:

| Phương án | LLM chính | Decision Gate | Normalizer | Retrieval | Tổng tham số | Còn dư (<15B) | Base Image vLLM | Khả năng triển khai |
|---|---|---|---|---|---:|---:|---|---|
| **P1** *(Mốc 0)* | `Qwen3-8B` | Code Gate (0) | Rules+Dict (0) | Lexical/BM25 (0) | **8.190.735.360** *(8,19B)* | +6,81B | `v0.10.1.1` *(sẵn)* | **Thấp rủi ro nhất.** Thiết lập làm baseline đầu tiên để đo PA gốc. |
| **P2** *(Baseline v2)* | `Qwen3-8B` | `d3-mini` | `vn-spell-base` *(hoặc OFF)* | Lexical/BM25 (0) | **12.956.604.672** *(12,96B; OFF: 12,73B)* | +2,04B *(+2,27B)* | Cần vLLM mới cho `d3-mini` *(hoặc transformers)* | Đúng sơ đồ kiến trúc v2; giữ khoảng dư ~2,04B. |
| **P3** *(Đủ 4 lớp)* | `Qwen3-8B` | `d3-mini` | `vn-spell-base` | `Qwen3-Emb-0.6B` + `Qwen3-Rerank-0.6B` | **14.148.157.696** *(14,15B)* | +0,85B | Cần vLLM mới cho `d3-mini` | Kịch bản đầy đủ nếu phát hiện retrieval lexical bị thiếu ngữ cảnh. |
| **P4** *(Thay Gate Việt)* | `Qwen3-8B` | `Quyet-1.0-Medium` | `vn-spell-base` | Lexical/BM25 (0) | **13.076.551.424** *(13,08B)* | +1,92B | Cần vLLM mới cho `Quyet` | Kiểm chứng xem `Quyet-1.0-Medium` ("tuned for Vietnamese") có thắng `d3-mini` không. |
| **P5** *(Thay Gate bằng OneJev)* | `Qwen3-8B` | `OneJev1.5-4B` | `vn-spell-base` | Lexical/BM25 (0) | **13.591.651.072** *(13,59B)* | +1,41B | Cần vLLM mới cho `OneJev` | Mạnh kiểm nguồn tiếng Anh nhưng trễ gấp đôi `d3-mini`. |
| **P6** *(Nâng LLM lên 3.5)* | `Qwen3.5-9B` | `d3-mini` | `vn-spell-base` | Lexical/BM25 (0) | **14.418.973.680** *(14,42B)* | +0,58B | **Cần `vLLM >= v0.32.0`** | Rất đáng thử khi đã nâng image: ngữ cảnh 262k, BFCL mạnh hơn, vẫn giữ được Gate 4B. *(Nếu thay `Quyet-Medium`: **14,54B** — P7)*. |
| **P8 / P9** *(Nhánh Gemma 4)* | `gemma-4-12B-it` *(707f0a3b)* | Code Gate (0) *(hoặc `Quyet-Small`)* | `vn-spell-base` | `Qwen3-Emb-0.6B` *(tùy chọn)* | **12,51B–12,78B** | +2,22B–2,49B | **Cần `vLLM >= v0.32.0`** | **Không đi được với `d3-mini` (`16,50B > 15B`)**. Chỉ chọn nếu Gemma 4 đơn lẻ vượt `Qwen3-8B + d3-mini`. |
| **P11** *(Nhánh 14B đơn)* | `Qwen3-14B` | Code Gate (0) | `vn-spell-base` *(hoặc OFF)* | Lexical/BM25 (0) | **14.994.258.176** *(14,99B)* | **+5,74M** | `v0.10.1.1` *(sẵn)* | Sát trần 15B (dùng với `mE5-base` sẽ thành **15,05B > 15B**); nặng VRAM (27,51 GiB BF16 $\rightarrow$ dễ cần FP8/TP=2 trên 32 GB GPU). |
| **P13 / P14** *(Nhánh Ministral-3)* | `Ministral-3-8B` / `14B` | `d3-mini` (với 8B) / Code Gate (với 14B) | `vn-spell-base` | `Qwen3-Emb-0.6B` (với 14B) | **13,68B** / **14,77B** | +1,32B / +0,23B | `v0.10.1.1` *(sẵn)* | Dự phòng nếu toàn bộ dòng Qwen gặp lỗi CJK hoặc suy luận tiếng Việt không sửa được. |
| **P10 / P12 / P15** | Gemma4+d3-mini / Qwen3-14B+mE5 / Qwen3-8B+XiYanSQL-7B | — | — | — | **16,50B / 15,05B / 15,81B** | **ÂM** | — | **`REJECTED`** — Vi phạm trần 15B ngay trên giấy. |

---

## 5. Phân tích rủi ro kỹ thuật và phương án xử lý theo ứng viên

1. **Rò rỉ chữ Trung (CJK) ở họ Qwen (`Qwen3-8B`, `Qwen3-14B`, `Qwen3.5-9B`):**
   - `tokenizer.json` của `Qwen3-8B` chứa **31.079 / 151.669 token (20,5%)** có ký tự CJK, trong khi toàn bộ dữ liệu `train` (README, rulebook, CSV/XLSX/SQLite, câu hỏi, đáp án) hoàn toàn không có CJK. Nếu bật chế độ thinking hoặc ép format ngắn, model dễ nhảy sang token CJK trong `<think>` hoặc trong chuỗi đáp án tiếng Việt.
   - **Cách kiểm soát:** Thử nghiệm `logit_bias` âm / `bad_words` / `logits_processors` trong `SamplingParams` của vLLM kết hợp với `guided_json` (xgrammar), xác nhận không làm lỗi token tiếng Việt dùng chung byte UTF-8 và thêm validator hậu kiểm chặn mọi output chứa ký tự CJK trước formatter.
2. **Chế độ Thinking + Greedy Decoding & Ngân sách thời gian 6 giờ:**
   - Card chính thức của `Qwen3` cảnh báo greedy decoding ở chế độ Thinking có nguy cơ lặp vô hạn. Bắt buộc áp giới hạn token thinking + `repetition_penalty` hợp lý (chỉ áp dụng sau khi kiểm chứng tính deterministic) hoặc so sánh trực tiếp **Thinking vs Non-thinking** trên DataMate: chú ý ở tiếng Việt Table 33, Thinking giúp Qwen3-8B tăng từ **38,4** lên **63,5** (+25,1 điểm) nhưng kéo dài độ trễ mỗi lượt gọi. Với vòng lặp tối đa 3 lần planner + 1 lần retrieval + 2 lần formatter và trần ~40 s/câu, tổng token sinh ra mỗi câu cần kiểm soát chặt.
3. **Nâng cấp vLLM image nếu dùng Qwen3.5 / Gemma 4 / d3-mini:**
   - `vLLM v0.10.1.1` không tải được `Qwen3.5` và `Gemma 4`. Để thử **P2–P7** hoặc **P8–P9**, cần build trước một image đối chứng dùng `vLLM >= v0.32.0` (hoặc release hỗ trợ cả `sm_120` Blackwell lẫn `Qwen3_5`/`Gemma4`) trên RTX 5090, xác minh `xgrammar`/`guided_json` và thời gian cold-start vẫn nằm trong giới hạn image $\le 100\text{ GB}$ và thời gian chạy 6 giờ.
4. **Rủi ro từ `d3-mini` / `Quyet-1.0-Medium`:**
   - Card `d3-mini` ghi rõ **batching làm đổi 0,136% quyết định** ở các ca sát nút $\rightarrow$ bắt buộc chạy đơn lẻ (`batch_size = 1`) để thỏa sai số lặp lại $|\Delta \text{PA}| \le 0.03$.
   - Giá trị xác suất và ngưỡng mặc định (0,5) của System One **không chuyển được qua miền mới** (Deußer et al., Vals AI); phải calibrate nhiệt độ và ngưỡng quyết định PA > 0 trên các business train giữ riêng, không đoán theo cảm tính.
5. **Context budget với `Qwen3-8B`/`14B` (40.960 token):**
   - Phần tĩnh tối đa đã đo trên `rulebook.md` public test (6.022 token) + `README` dài nhất (3.869 token) $\approx 9,9\text{k}$ token; ngưỡng cảnh báo 80% là **32.768 token** (ứng với ~4,5 GiB KV cache trên `Qwen3-8B`). Nếu `rulebook` private dài hơn hoặc kèm nhiều bảng/mẫu dòng + 3 vòng sửa SQL, phải cắt bớt rule cards theo câu hỏi hoặc nâng lên `Qwen3.5-9B` (262k context).

---

## 6. Nhật ký lịch sử thử nghiệm và ra quyết định (Experiment & Decision Log)

> **Quy tắc cập nhật nhật ký:** Mỗi lần chạy test một model hoặc một tổ hợp mới phải ghi thành một mốc thời gian mới dưới đây **trước khi đổi trạng thái** ở Mục 2. Mọi kết quả chỉ tính hợp lệ khi đánh giá trên **tập con `train` tách theo `business_id`**, dùng chung phiên bản pipeline, calendar resolver, rulebook và greedy decoding.

### 6.1. Mốc đã ghi nhận

| Mốc | Ngày | Phạm vi & Tập đánh giá | Cấu hình đã test | Số đo quan sát được | Quyết định cập nhật trạng thái |
|---|---|---|---|---|---|
| **M0** | 2026-11-08 | **Pilot Normalizer (60–120 câu `train`)** — [`00`](../04_experiments/00_normalization_pilot.md), [`02`](../04_experiments/02_pilot_holdout_results.md), [`06`](../04_experiments/06_source_rule_development.md), [`07`](../04_experiments/07_human_review_pilot.md) | `vn-spell-correction-small` (`32c09da0`) và `vn-diacritic-vit5-base` (`30ea5a9e`) trên Mac CPU + so trên 60 câu QA prototype (`nemotron-3-ultra`) | • Giữ nghĩa (12 câu review): Rules **12/12**, spell-small **8/12**, diacritic-base **5/12**.<br>• Mất bề mặt nguồn (`06`): Rules **0/52**, spell-small **0/52**, diacritic-base **10/52**.<br>• Đổi chuỗi số: spell-small tự thêm/đổi số `1/60` (`00`), `2/60` (`02`), `1/60` (`06`).<br>• QA prototype (`04`): PA âm ở cả 4 nhánh (`-0.27` tới `-0.12`), pipeline SQLite yếu và thiếu ổn định. | **`REJECTED`** cho `vn-diacritic-vit5-base` và `vn-spell-correction-small` ở dạng sinh tự do không bảo vệ entity. Giữ **Rules + Từ điển + Entity Linking** làm **`BASELINE_CANDIDATE`**; giữ `vn-spell-correction-base` là **`CANDIDATE`** nếu bổ sung source-aware guard. |
| **M1** | 2026-11-11 | **Sàng lọc quy chế, Hub API, tương thích vLLM & ngân sách 15B** — [`01`](01_inference_model_candidates.md), [`02`](02_system_one_decision_models.md), [`03`](03_architecture_v2_calendar_context_formatter.md), tài liệu này | Kiểm tra trực tiếp HF Hub API, `safetensors` headers (gồm `readout.safetensors`), `config.json`, `vLLM v0.10.1.1` vs `v0.32.0` `registry.py` | • `Qwen3-8B` / `14B`, `Ministral-3`, `XiYanSQL` tương thích `vLLM v0.10.1.1`; `Qwen3.5-9B`, `d3-mini`, `Quyet-Medium`, `Gemma-4-12B` cần `vLLM >= v0.32.0` hoặc runtime mới.<br>• `d3-mini` tổng thực `4.539.918.336` (kèm `652.800` readout); cộng `Gemma-4-12B` (`11,96B`) vượt 15B (`16,50B`).<br>• Đọc bản `main` sau cutoff của `gemma-4-12B` và `d3-*` vi phạm luật $\rightarrow$ bắt buộc ghim SHA trước 26/10. | Đặt **P1 (`Qwen3-8B`)** và **P2 (`Qwen3-8B + d3-mini`)** làm **`BASELINE_CANDIDATE`**; gắn nhãn **`REJECTED`** cho các model NC, thiếu licence, vượt 15B, sai tác vụ (ByT5-Vi TTS) và nhóm Decision RAGTruth < random (`d3-nano/lite`, `Kai`, `Laya`). |
| **M2** | 2026-11-11 | **Rà soát sâu bằng 4 HF Skills (`hf-cli`, `datasets`, `papers`, `community-evals`)** — [`06`](06_hf_skills_deep_research_update.md) | Quét HF Hub models/datasets parquet (`multimodalart/decision-index-leaderboard`), bóc `.safetensors` header, đọc 5 paper (`2607.02770`, `2610.12274`, `2502.00675`, `2404.16659`, `2601.04711`, `2607.23340`) | • Bóc `Qwen3.5-9B`: `8,954B` LLM + `0,456B` visual + `0,243B` MTP = `9,653B`.<br>• Phát hiện & xác minh pre-cutoff trên Decision Index 4B: `KnowLine-4B-Gen5.5` (**55,99**), `pplx-decider-flash-v1.2` (**54,29**, OOD **52,07**), `Jeffan-4B-2010` (**52,21**), `OneJev1.6-4B` (27,2 ms) đều vượt/nhanh hơn `d3-mini` (49,97); phát hiện `GLiDE-9B`/`Cerno`/`Piccolo` sau cutoff và `StartLux`/`Verdin` dính `NC`.<br>• Từ `HarnessSQL`, `ReFoRCE`, `ProbGate`, `ViHallu`: bổ sung đối thủ `Code Gate + ProbGate (logprobs) + Self-Judge P(Yes)` (0B) vào E3. | Bổ sung `sqrl-9b`, `Apriel-1.6-15B`, `KnowLine-4B`, `pplx-decider-flash`, `Jeffan-4B`, `OneJev1.6-4B`, `SEA-LION-ModernBERT-Embedding-600M` vào `CANDIDATE`; loại `Hati-Glint`, `BIRD-Talon`, `Nemotron-9B-v2`, `GLiDE-9B`, `StartLux`, `Verdin` sang `REJECTED`. |

### 6.2. Kế hoạch thực nghiệm chốt model (E1–E5 — Chờ pipeline `src/datamate/` chạy được)

> **Thiết kế tập đánh giá chuẩn:** Chia `30 business` của `train` theo `business_id` thành **Tập Dev (20–24 business)** để chỉnh prompt/rules/ngưỡng abstain và **Tập Holdout nội bộ (6–10 business, phủ đủ CSV/XLSX nhiều sheet/SQLite và chưa từng dùng để tinh chỉnh prompt sau khi đóng băng)**. Tuyệt đối không dùng `public_test`.

| Đợt test | Biến số so sánh (giữ cố định phần còn lại) | Chỉ số bắt buộc ghi vào bảng log | Quy tắc quyết định (`ACCEPTED` vs `REJECTED`) |
|---|---|---|---|
| **E1 — Mốc P1 & Chống CJK / Thinking mode** | `Qwen3-8B` (`vLLM v0.10.1.1`) trên **P1**: (a) Non-thinking vs Thinking (giới hạn budget thinking); (b) Có/không `logit_bias` chặn 31.079 token CJK + `guided_json`. | `PA`, `%Correct`, `%Wrong`, `%Abstain`, `%SQL_err`, `%JSON_fail`, `%CJK_leak`, `s/câu`, `Peak VRAM`, `|\Delta PA| 2 lần chạy`. | Chốt cấu hình decoder tối ưu của `Qwen3-8B` làm **Mốc chuẩn P1** để so tất cả các đợt sau. |
| **E2 — Đấu tay đôi LLM chính (nâng image `vLLM >= v0.32.0` trên 5090)** | Trên cùng pipeline tối giản (Code Gate, không normalizer ML): `Qwen3-8B` (P1) vs `Qwen3.5-9B` (`c2022362`) vs `feyninc/sqrl-9b` (`654a17a8`) vs `Gemma-4-12B-it` (`707f0a3b`) vs `Qwen3-14B` *(+ `Apriel-1.6-15B` / `Ministral-3-8B` nếu nhóm Qwen trục trặc)*. | Như E1 + **lát cắt câu không dấu / teencode**, câu cần join nhiều sheet, tổng thời gian quy đổi cho 500 câu. | Loại (`REJECTED`) bất kỳ LLM nào thua PA rõ rệt, quá chậm (>35–40 s/câu ở đơn lẻ), hoặc OOM trên 32 GB GPU. |
| **E3 — Giá trị thực của Decision Gate (System One vs ProbGate/Self-Judge)** | Ghép LLM thắng E2 (nếu $\le 10\text{B}$) với: `Code Gate + ProbGate + Self-Judge P(Yes) (0B)` vs `KnowLine-4B-Gen5.5` (`779944d2`) vs `pplx-decider-flash-v1.2` (`9ff7cf98`) vs `Quyet-1.0-Medium` (`bd509d64`) vs `d3-mini` (`bd0090dd`) vs `Jeffan-4B-2010` (`937a008f`) vs `OneJev1.6-4B` (`bb248003`). Nếu LLM là 12–14B: so với `Quyet-1.0-Small` (0,33B). | `PA sau calibration ngưỡng` (fit ngưỡng trên Dev, chấm trên Holdout), `AUC (đúng vs sai)`, `%Abstain`, `FPR câu unanswerable`, latency tăng thêm. | **Chỉ chuyển sang `ACCEPTED`** nếu Decision model giúp tăng PA trên tập Holdout so với `Code Gate + ProbGate` và không đẩy tổng thời gian vượt giới hạn 6 giờ. Nếu không tăng rõ $\rightarrow$ **`REJECTED`** để giữ 2× VRAM worker & tránh suy giảm OOD. |
| **E4 — Giá trị thực của Question Normalizer** | Trên tổ hợp thắng E3: `Rules + Dict + Entity Linking (0B)` vs `+ vn-spell-correction-base` (kèm source-aware guard + giữ câu raw song song) vs `+ peterhung XLM-R`. | Delta `PA` riêng trên nhóm ~26% câu không dấu & toàn bộ Holdout; số ca làm biến dạng tên SP/SKU/số. | Chỉ giữ nếu làm tăng PA trên cả nhóm không dấu lẫn toàn bộ Holdout mà **0 ca hỏng thực thể** gây sai đáp án; nếu làm giảm PA hoặc sai số $\rightarrow$ **`REJECTED`**. |
| **E5 — Retrieval & Rà soát cuối trên RTX 5090** | Chỉ chạy nếu context vượt 80% trên business lớn: BM25/Lexical vs `Qwen3-Embedding-0.6B` vs `SEA-LION-ModernBERT-Embedding-600M` (+ `Qwen3-Reranker-0.6B` nếu còn ngân sách dưới 15B). Chạy lại toàn bộ 500 câu giả lập 2 lần liên tiếp không mạng. | Độ phủ context `<80%`, tổng wall-clock (load + 500 câu $\ll 6\text{h}$), `|\Delta PA| \le 0.03`, checksum `manifest.toml`, kích thước image $<100\text{ GB}$. | Khóa cấu hình cuối cùng thành **`ACCEPTED`** trong `models/manifest.toml` và cập nhật `README.md`. |

### 6.3. Mẫu bản ghi cho các lần chạy E1–E5 (sao chép khi ghi nhận mốc mới)

```markdown
#### M<N> — <Ngày YYYY-MM-DD> — <Tên đợt test: E1/E2/...>
- **Môi trường:** <vLLM version, GPU 2×RTX 5090 / Mac, image SHA, offline=true>
- **Tập test:** <Số câu / danh sách business_id holdout trên train; khẳng định KHÔNG dùng public_test>
- **Các nhánh đối chiếu:**
  1. `<Model A + revision SHA + tham số + decoding>`
  2. `<Model B + revision SHA + tham số + decoding>`
- **Kết quả định lượng:**
  | Nhánh | Correct | Wrong | Abstain | PA | % JSON lỗi | % CJK | s/câu | Peak VRAM | $|\Delta \text{PA}|$ (2 run) |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
  | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
- **Phân tích lỗi chính:** <SQL dialect / lệch rulebook / hỏng thực thể / lặp thinking / abstain sai ngưỡng>
- **Quyết định cập nhật bảng §2:**
  - Chuyển `<model>` sang `ACCEPTED` / `REJECTED` — Lý do: `...`
```

---

## 7. Checklist nghiệm thu trước khi chốt `ACCEPTED` vào `models/manifest.toml`

- [ ] Toàn bộ model được chọn có mặt tại đúng commit SHA công khai **trước `2026-10-26`** trên Hugging Face (đã tải đủ shard, tokenizer, config, readout vào `models/`).
- [ ] Tổng `params` (tính từ header `.safetensors`/weights thực tế gồm cả MoE experts, vision encoder, readout) $\le 15.000.000.000$.
- [ ] Giấy phép mọi model được chọn đã kiểm tra file `LICENSE`/terms gốc, không chứa điều khoản `NC` hay hạn chế thi đấu.
- [ ] Chạy thử Docker offline hoàn toàn (`--network none`), kiểm chứng `predict.sh` không đối số, ghi log đầy đủ `thinking`, `code`, `output`, `elapsed_ms`.
- [ ] Kết quả PA trên tập holdout `train` chứng minh tổ hợp được chọn thắng tất cả phương án bị `REJECTED` và lặp lại với $|\Delta \text{PA}| \le 0.03$.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được tổng hợp, kiểm chứng metadata trực tiếp qua Hugging Face Hub API / `safetensors` header / mã nguồn `vLLM` và biên soạn bởi **Antigravity (`google-antigravity/gemini-3.8-flash`)** vào ngày 2026-11-11. Các kết quả thực nghiệm M0 được trích từ các báo cáo pilot nội bộ `00`, `02`, `04`, `06`, `07`; chưa có model LLM chính hay Decision model nào được chạy benchmark end-to-end trên DataMate.
