---
id: "05_model_benchmark_context_conclusion"
title: "Nghiên cứu Benchmark, Context Window và Kết luận Lựa chọn Model cho DataMate"
category: "research"
status: "active"
last_updated: "2026-11-11"
author: "Claude Code"
model: "claude-code"
role: "Deep Research & Architecture Decision Analyst"
source_ref: "Deep research benchmark quốc tế, SEA-HELM VI, model fine-tune Hugging Face, cấu hình vLLM RTX 5090 và đo đạc thực tế trên tập train DataMate"
tags:
  - research
  - deep-research
  - model-selection
  - context-window
  - sea-helm
  - text-to-sql
  - vllm
---

# Nghiên cứu Benchmark, Context Window và Kết luận Lựa chọn Model cho DataMate

*Ngày lập: 2026-11-11 | Phạm vi: Sàng lọc tổng hợp ≤ 15B (tiếng Việt, Text-to-SQL, Context Window, Tool/Agent, vLLM Blackwell RTX 5090)*

> [!IMPORTANT] **Kết luận dứt khoát**
> 1. **Lựa chọn khuyến nghị làm mô hình đích (Primary Target Model): `Qwen/Qwen3.5-9B`** (Apache-2.0, `9.653.104.368` tham số, phát hành `2026-03-02`). Đây là model ≤ 15B đứng **#1 trên bảng tiếng Việt SEA-HELM (71,93)** — vượt cả `Qwen3-32B` (70,73) và `Llama-3.3-70B` (68,35); sở hữu **context native 262.144 token** với kiến trúc lai giúp KV cache ở 64K chỉ tốn ~2,0 GiB BF16 (~1,0 GiB FP8); **BFCL v4 đạt 66,1** và **TAU2-Bench 79,1**; chạy gọn trên **1× RTX 5090 32 GB** (17,98 GiB BF16) và còn dư **5,35B** tham số nếu cần ghép Decision Gate / Embedder. Điều kiện bắt buộc: nâng base image Docker lên **`vLLM >= v0.17.0` hỗ trợ RTX 5090 `sm_120`** (đã xác nhận đến `v0.32.0` trước cutoff, có chạy thực tế cộng đồng trên RTX 5090) và khóa chặn **22,30% token CJK**.
> 2. **Lựa chọn làm mốc nền tảng dựng pipeline an toàn (`Baseline` trên image BTC): `Qwen/Qwen3-8B`** (Apache-2.0, `8.190.735.360` tham số, `vLLM v0.10.1.1`). Chạy ngay không rủi ro hạ tầng để team hoàn thiện DuckDB + Calendar + Formatter, nhưng **không nên làm model nộp cuối** vì kém `Qwen3.5-9B` `-3,76` điểm SEA-HELM VI (`-7,50` ở Instruction Following) và context `32.768` / `40.960` đã chạm trần trên các business rộng nhất của `train` (`18.693` token tĩnh ở `biz_119` chưa tính vòng lặp sửa lỗi).
> 3. **Ứng viên đối chứng độc lập (nếu toàn bộ họ Qwen gặp trục trặc): `google/gemma-4-12B-it`** ghim SHA pre-cutoff `707f0a3b` (`2026-07-20`, Apache-2.0, `11,96B`). Đứng #2 SEA-HELM VI (`69,90`), ít CJK nhất (`7,84%`), code/agent mạnh, nhưng NLU tiếng Việt kém `Qwen3.5-9B` `5,44` điểm (`63,84` vs `69,28`), tốn 22,28 GiB BF16 (cần TP=2), hết dư địa cho Decision Gate 4B, bản pre-cutoff còn 210 glitch tokens (đã vá sau cutoff ngày `2026-10-30`), và đòi vLLM mới hơn (`>= v0.23.0`).
> 4. **Các model fine-tune Text-to-SQL cộng đồng tiếng Việt trên Hugging Face: Loại toàn bộ** vì thiếu benchmark, card rỗng, lệch phân phối sang `ViText2SQL` (tên cột tiếng Việt có dấu) hoặc vi phạm cutoff (`flash-sqlite-4b` tạo ngày `2026-10-27`). Ngoại lệ duy nhất đáng đưa vào nhánh thử nghiệm đối chứng E2 (không chọn mặc định) là **`feyninc/sqrl-9b`** (`9,65B`, phát hành `2026-07-05`, fine-tune từ `Qwen3.5-9B`, **66,6% pass@1 / 69,8% vote@8 BIRD-dev**), nhưng phải kiểm thực nghiệm nguy cơ suy giảm tiếng Việt.

---

## 1. Bối cảnh và Yêu cầu Kỹ thuật Đặc thù của DataMate

Khác với benchmark Text-to-SQL tiếng Anh thuần trên SQLite (BIRD, Spider), model cho DataMate phải đồng thời gánh 5 năng lực dưới ràng buộc cứng:
1. **Đọc hiểu tiếng Việt thông tục & đa miền SME** (không dấu, teencode, viết tắt bán lẻ, quán cà phê, hiệu thuốc, vật liệu xây dựng, sửa xe; private test có ngành mới).
2. **Tuân thủ `rulebook.md` và `README.md` dài tại runtime** (quy định trạng thái đơn hủy/trả, ngày đặt vs ngày thu tiền, đơn vị cơ bản/đơn vị lớn, làm tròn tiền đồng và phần trăm).
3. **Sinh SQL cho DuckDB + xử lý lỗi lặp ≤ 3 lượt**, đi kèm đọc giá trị thực tế trong bảng (tên sản phẩm/danh mục tiếng Việt có dấu hoặc mã SKU).
4. **Quyết định `unanswerable` và `abstain`** vì thang chấm **Penalized Accuracy (PA)**: Đúng `+1`, Abstain `0`, Sai `-1` (chỉ trả lời khi $P(\text{đúng}) > 0{,}5$).
5. **Ràng buộc hạ tầng & quy chế:** Offline hoàn toàn; tổng tham số **mọi** model suy luận $\le 15{,}00\text{B}$; công bố trước `2026-10-26`; $2 \times \text{RTX 5090}$ (32 GB VRAM/GPU, Blackwell `sm_120`, CUDA $\ge 12{,}8$); $\sim 500$ câu trong $\le 6\text{ giờ}$ kể cả load model ($\approx 40\text{ s/câu}$); image $\le 100\text{ GB}$; sai số tái lập $|\Delta \text{PA}| \le 0{,}03$.

---

## 2. Khảo sát & Thẩm định Model Fine-Tune trên Hugging Face

### 2.1. Nhóm Fine-Tune Tiếng Việt (Text-to-SQL / Table QA / Normalization)

Truy vấn trực tiếp Hugging Face Model Hub API (`/api/models`) và đọc model card thực tế:

| Repo Hugging Face | Base Model | Tham số | Licence | Ngày phát hành | Lượt tải | Benchmark / Minh chứng | Kết luận |
|---|---|---:|---|---|---|---|---|
| `zhenlong54/qwen-vitext2sql-3b-GGUF` | Qwen (~3B) | ~3B | Không ghi | 2026-10-09 | 253 | Không có card / không có số đo | **LOẠI** — 3B yếu, không kiểm chứng, dính cú pháp `ViText2SQL`. |
| `ducdzyb/qwen7b-vitext2sql-lora` | Qwen2.5-Coder-7B | LoRA (base 7B) | Không ghi | 2025-08-11 | 15 | Card mặc định rỗng | **LOẠI** — không có số đo, rủi ro hỏng năng lực tổng quát & schema. |
| `ducdzyb/qwen32b-vietnamese-sql` | Qwen 32B | 33,25B | Không ghi | 2025-06-13 | 17 | Card rỗng | **LOẠI** — vi phạm trần 15B (`33,25B > 15B`). |
| `ViFortune-AI/Qwen3-4B-text2sql` | Qwen3-4B-Instruct-2507 | 4,02B | Apache-2.0 | 2026-02-03 | 13 | Card thực chất là prompt demo ngân hàng cố định | **LOẠI** — hardcode schema `system_data`/`branch`, không tổng quát. |
| `Biscottezi/mT5-vietnamese-sql-translation` / `vit5-base-finetuned-vitext2sql` | mT5 / ViT5 | 0,22B–0,30B | Apache-2.0 / N/A | 2024-10 | 4–19 | Không có số đo thực chiến | **LOẠI** — seq2seq quá nhỏ, context ngắn. |
| `VinAIResearch/ViText2SQL` *(dataset/baseline 2020)* | PhoBERT / EditSQL | ~0,14B | Research | 2020-10 | N/A | EM ~50–58% trên ViText2SQL | **KHÔNG DÙNG ĐỂ HUẤN LUYỆN** — dịch tên bảng/cột thành `[dữ liệu xe].[số xi lanh]` lệch xa bảng SME thực tế. |
| `vilm/VinaLlama2-14B` | Llama-2-14B | 14B | MIT | 2024-05-02 | 14 | Đời cũ 2024 | **LOẠI** — thua xa thế hệ 2025–2026 về toán/logic/SQL. |

**Nhận định:** **Không có bất kỳ checkpoint Vietnamese Text-to-SQL hay Table QA nào từ cộng đồng đủ tiêu chuẩn chọn làm mô hình chính.** Riêng bài toán chuẩn hóa tiếng Việt (`bmd1905/vietnamese-correction-v2`, `nrl-ai/vn-spell-correction-small`, `vn-diacritic-vit5-base`) đã được thử nghiệm trực tiếp trong pilot nội bộ `00`, `02`, `06`, `07` và đều làm biến dạng tên sản phẩm/số hoặc kém hơn baseline rule (`12/12` giữ nghĩa vs `5–8/12`).

### 2.2. Nhóm Fine-Tune Text-to-SQL Quốc Tế Nổi Bật trên Hugging Face

| Repo Hugging Face | Base Model | Tham số | Licence | Ngày phát hành | Cutoff 26/10? | Thành tích công bố (tự báo cáo / leaderboard) | Đánh giá cho DataMate |
|---|---|---:|---|---|---|---|---|
| `AlioLeuchtmann/flash-sqlite-4b` | `Qwen3.5-4B` | 4,54B | Apache-2.0 | **2026-10-27** *(mới nhất 11-04)* | **KHÔNG (VI PHẠM)** | BIRD **test 75,68%**, dev-1106 **71,41%** (SC@32 + repair + self-judge, ~39,1 call/câu, `enable_thinking=False`) | **BẮT BUỘC LOẠI** do phát hành sau cutoff `2026-10-26`. Giá trị tham khảo: chứng minh nền `Qwen3.5` cực mạnh với Text-to-SQL non-thinking + repair loop. |
| `feyninc/sqrl-9b` | `Qwen3.5-9B` | **9,65B** | Apache-2.0 | **2026-07-05** *(mới nhất 07-07)* | **ĐẠT** | BIRD-dev **66,6% pass@1**, **69,8% vote@8** (từ ~56% base `Qwen3.5-9B` trên cùng agentic harness; SFT + CISPO RL với `<sql>` thăm dò DB) | **ỨNG VIÊN PHỤ ĐÁNG THỬ Ở E2.** Đúng kiến trúc `Qwen3.5-9B` + agentic `<sql>` probe rất hợp DataMate, nhưng card ghi `language: en` + SQLite backtick $\rightarrow$ phải kiểm thực nghiệm xem có mất tiếng Việt hay không. |
| `Snowflake/Arctic-Text2SQL-R1-7B` | Qwen2.5-Coder-7B | 7,62B | Apache-2.0 | 2025-05-22 | Đạt | BIRD dev **68,9%** / test **68,5%** (greedy), Spider test **88,8%** | **LOẠI / HẠN CHẾ CAO:** Card tuyên bố không hỗ trợ văn bản chung; rủi ro gãy tiếng Việt & JSON formatter. |
| `XGenerationLab/XiYanSQL-QwenCoder-14B-2504` | Qwen2.5-Coder-14B | 14,77B | Apache-2.0 | 2025-04-28 | Đạt | BIRD dev **65,32%** (M-Schema) / **60,17%** (DDL) | **DỰ PHÒNG THẤP:** Hết ngân sách (`+230M`), context chỉ 32.768, không có số tiếng Việt. |
| `seeklhy/OmniSQL-7B` | Qwen2.5-Coder-7B | 7,62B | Apache-2.0 | 2025-03-06 | Đạt | BIRD dev **63,9%** greedy / **66,1%** maj@8 | **LOẠI:** Card ghi rõ chỉ phục vụ tiếng Anh & SQLite. |

### 2.3. Nhóm Mô Hình Chuyên Đông Nam Á / Tiếng Việt (SEA-LION, SeaLLMs, Sailor2, Vistral)

Tất cả các model SEA fine-tune đời 2024–2025 đều bị **vượt qua toàn diện** bởi các model foundation mở năm 2026 ngay trên **SEA-HELM Vietnamese** (bảng §3.1 bên dưới):
- `Qwen-SEA-LION-v4-8B-VL`: **65,87** (kém gốc `Qwen3-VL-8B-Instruct` 66,79 và thua `Qwen3.5-9B` **6,06 điểm**).
- `Gemma-SEA-LION-v3-9B-IT`: **63,82** (`max_position_embeddings = 8.192` — quá ngắn cho DataMate).
- `Llama-SEA-LION-v3.5-8B-R` / `v3-8B-IT`: **60,66** / **57,20**.
- `Apertus-SEA-LION-v4-8B-IT`: **39,96**.
- `Sailor2-8B-Chat`: `max_position_embeddings = 4.096` (không đủ chứa riêng `rulebook.md`).
- `Viet-Mistral/Vistral-7B-Chat`: đời 2024, giấy phép `afl-3.0`, context ngắn, không cạnh tranh được ở coding/SQL.

---

## 3. Đối Chiếu Benchmark Chính Thức Có Số Liệu

> **Nguyên tắc so sánh:** Không gộp điểm từ các harness/prompt khác nhau thành một bảng xếp hạng đơn. Mỗi bảng dưới đây giữ nguyên harness và chỉ rõ nguồn **độc lập/maintainer-run** hay **self-reported**.

### 3.1. Năng lực Tiếng Việt Độc Lập — SEA-HELM Vietnamese (Snapshot `2026-09-18`)

Dữ liệu trích đầy đủ từ payload chính thức của [`leaderboard.sea-lion.ai/detailed/VI`](https://leaderboard.sea-lion.ai/detailed/VI) (58 open-weight models, trung bình 2.000 bootstrap, **maintainer-run độc lập** của AI Singapore). Bảng liệt kê toàn bộ các ứng viên tiêu biểu **$\le 15\text{B}$** cùng vài mốc **$> 15\text{B}$** để tham chiếu trần:

| Hạng / 58 | Model | Size | Reasoner? | **VI Overall** | Cultural | Inst. Follow | Knowledge | Multi-Turn | NLG | **NLR** | **NLU** | Safety |
|---:|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | *gemma-4-31B-it (>15B)* | 31B | Y | *77,09* | 75,32 | 96,21 | 84,11 | 87,12 | 56,21 | 77,20 | 68,11 | 72,42 |
| 4 | *Qwen3.6-27B (>15B)* | 27B | Y | *76,12* | 75,69 | 94,40 | 83,69 | 84,71 | 54,67 | 79,22 | 71,71 | 64,91 |
| **11 (#1 ≤15B)** | **`Qwen3.5-9B`** | **9B** | Y | **71,93** | 66,52 | 92,18 | 76,64 | 84,00 | 54,24 | **73,13** | **69,28** | 59,46 |
| 14 | *Qwen3-32B (>15B)* | 32B | Y | *70,73* | 72,34 | 84,62 | 74,30 | 82,58 | 54,10 | 71,01 | 65,32 | 61,55 |
| **17 (#2 ≤15B)** | **`gemma-4-12B-it`** | **12B** | Y | **69,90** | 59,49 | **93,42** | **77,63** | **85,24** | **55,44** | **74,54** | 63,84 | 49,63 |
| 18 | *gpt-oss-120b (>15B)* | 120B | Y | *69,81* | 66,08 | 88,25 | 74,79 | 83,50 | 53,40 | 71,74 | 65,06 | 55,67 |
| **19 (#3 ≤15B)** | **`Qwen3-14B`** | **14B** | Y | **69,07** | 67,24 | 87,64 | 70,83 | 82,05 | 54,27 | 70,66 | 68,52 | 51,38 |
| **20 (#4 ≤15B)** | **`Qwen3.5-4B`** | **4B** | Y | **68,97** | 66,03 | 90,90 | 70,37 | 78,67 | 53,59 | 69,58 | 66,81 | 55,82 |
| 22 | *Llama-3.3-70B-Instruct (>15B)* | 70B | N | *68,35* | — | — | — | — | — | — | — | — |
| **23 (#5 ≤15B)** | **`Qwen3-8B`** | **8B** | Y | **68,17** | **71,87** | 84,68 | 67,65 | 79,63 | 53,24 | 69,16 | 68,20 | 50,89 |
| 25 | `gemma-4-E4B-it` | 8B *(4.5B eff)* | Y | 67,14 | 66,05 | 85,05 | 66,54 | 82,04 | 53,80 | 71,23 | 56,89 | 55,54 |
| 28 | `gemma-3-12b-it` | 12B | N | 66,40 | 69,65 | 84,20 | 55,07 | 74,12 | 53,37 | 73,83 | 64,76 | 56,19 |
| 29 | `Qwen-SEA-LION-v4-8B-VL` | 8B | N | 65,87 | 71,11 | 89,63 | 55,57 | 77,62 | 53,72 | 64,84 | 70,38 | 44,06 |
| 35 | `Gemma-SEA-LION-v3-9B-IT` | 9B | N | 63,82 | 64,76 | 81,65 | 49,16 | 67,83 | 54,46 | 64,39 | 70,69 | 57,61 |
| 42 | `Llama-SEA-LION-v3.5-8B-R` | 8B | Y | 60,66 | 45,41 | 80,72 | 60,04 | 69,44 | 57,54 | 62,76 | 64,41 | 44,94 |
| 45 | `Llama-SEA-LION-v3-8B-IT` | 8B | N | 57,20 | 53,27 | 81,21 | 42,34 | 62,16 | 53,93 | 54,14 | 65,59 | 44,97 |
| 51 | `Llama-3.1-8B-Instruct` | 8B | N | 44,63 | 41,50 | 72,97 | 26,85 | 50,72 | 52,43 | 17,44 | 63,13 | 31,95 |

*(Lưu ý: `Ministral-3-8B/14B`, `phi-4`, `Qwen3-4B-Instruct-2507`, `XiYanSQL`, `Arctic-Text2SQL` không có trên SEA-HELM; VMLU public leaderboard đến 04/2026 chủ yếu có `Qwen3-32B` fine-tune ~77–81 và các bản thương mại đóng, không có `Qwen3.5-9B` / `gemma-4-12B-it` / `Qwen3-8B` bản gốc).*

**Điểm rút ra cốt lõi từ SEA-HELM VI:**
- `Qwen3.5-9B` là model **duy nhất dưới 15B vượt ngưỡng 71 điểm tiếng Việt (71,93, 95% CI [70,42; 73,42])**.
- So với `Qwen3-8B`: `Qwen3.5-9B` hơn `+3,76` overall, đặc biệt vượt trội ở **Instruction Following (`92,18` vs `84,68`, `+7,50`)**, **Knowledge (`+8,99`)**, và **NLR (`+3,97`)** — những kỹ năng quyết định khi đọc `rulebook.md` và làm đúng format JSON.
- So với `gemma-4-12B-it`: `Qwen3.5-9B` hơn `+2,03` overall, đặc biệt hơn hẳn về **NLU (`69,28` vs `63,84`, `+5,44`)** và **Cultural (`66,52` vs `59,49`, `+7,03`)**, trong khi `gemma-4-12B-it` nhỉnh nhẹ ở `NLR` (`+1,41`) và `Inst. Following` (`+1,24`).
- Ngay cả `Qwen3.5-4B` (`68,97`) cũng ngang ngửa `Qwen3-14B` (`69,07`) và vượt `Qwen3-8B` (`68,17`).

### 3.2. Năng lực Text-to-SQL (Tiếng Anh / SQLite)

| Nhóm benchmark & Nguồn | Model | Setup | BIRD dev EX | Spider test EX | Spider2.0-SQLite | Độ tin cậy & Diễn giải |
|---|---|---|---:|---:|---:|---|
| **Độc lập (có kiểm chứng thống kê)** — [arXiv:2606.29733](https://www.alphaxiv.org/abs/2606.29733) (Beskorovainyi, Oct 2026) | `Qwen2.5-Coder-7B` | Zero-shot greedy, schema tối giản (`base` / `+ self-corr`) | 42,63 / **46,54** | — | — | **Độc lập hoàn toàn.** Chứng minh **self-correction tăng chắc chắn +1,3 đến +3,9 điểm** (p < 0.015), còn **schema linking không giúp (thậm chí -4,2 điểm)** và self-consistency 5 mẫu không tăng EX (-0,07) mà tốn 5× token. |
| Cùng nguồn độc lập trên | `Qwen2.5-Coder-14B` | Như trên (`base` / `+ self-corr`) | 52,02 / **53,52** | — | — | Bước nhảy 7B $\rightarrow$ 14B là `+9,39` điểm trên thế hệ Qwen2.5-Coder. |
| **Tự báo cáo** — [OmniSQL (2503.02240)](https://arxiv.org/pdf/2503.02240) & [Arctic-R1 (2505.20315)](https://arxiv.org/pdf/2505.20315) | `OmniSQL-7B` / `14B` | DDL + sample rows, greedy | 63,9 / 64,2 | 87,9 / 88,3 | 13,3 / 12,6 | Chuyên English SQLite, bỏ năng lực tiếng Việt. |
| Cùng nguồn Snowflake | `Arctic-Text2SQL-R1-7B` / `14B` | Greedy (test hidden: 68,5 / 70,0) | 68,9 / 70,1 | 88,8 / 89,4 | 15,6 / 16,3 | Chuyên English SQLite, card từ chối tác vụ văn bản chung. |
| **Tự báo cáo** — `feyninc/sqrl-9b` *(base `Qwen3.5-9B`)* | `Qwen3.5-9B` base / `sqrl-9b` | Agentic `<sql>` probe, temp 0.7 | ~56 / **66,6** (vote@8: **69,8**) | — | — | Cùng họ kiến trúc `Qwen3.5-9B`; [`Chaoqi31`](https://github.com/Chaoqi31/text2sql-agent-rl) báo `Qwen3.5-9B` base greedy agentic đạt **44,98%** BIRD-dev (mini-dev 42,2%). |
| **Tự báo cáo** — HarnessSQL ([arXiv:2610.12274](https://arxiv.org/abs/2610.12274), Oct 2026) | `Qwen3-8B` / `14B` | One-shot vs multi-turn harness (chưa FT) | — | — | 2,2% (1-shot) / 15,5% / 22,2% | Cho thấy **multi-turn DB inspection** kéo Spider2.0 từ 2,2% lên 15,5% ngay cả khi chưa fine-tune. |
| — | `gemma-4-12B-it`, `Ministral-3-8B`, `phi-4` | — | **No data found** | **No data found** | **No data found** | Chưa có số liệu Text-to-SQL công khai. |

### 3.3. Coding, Agent/Tool Calling & Long Context Hiệu Dụng (Self-reported trên Model Cards & Technical Reports)

| Model | Context Native | Bằng chứng Long Context | BFCL | TAU2-Bench | LiveCodeBench | Thinking vs Non-Thinking Trade-off |
|---|---|---|---:|---:|---:|---|
| **`Qwen3.5-9B`** | **262.144** (YaRN 1,01M) | **AA-LCR 63,0** · **LongBench v2 55,2** | **66,1** (v4) | **79,1** | **65,6** (v6) | Mặc định `<think>`; tắt được qua `enable_thinking=False`. Card gợi ý `temp=0.6` (coding think) hoặc `0.7` (non-think), không còn cảnh báo cấm greedy như Qwen3. |
| **`gemma-4-12B-it`** | **256K** *(recipe vLLM ghim 128K; sliding 1024)* | **MRCR v2 8-needle 128k: 43,4%** | No data found | 69,0 (avg 3) | **72,0** (v6) | Tắt thinking vẫn xuất cặp tag rỗng `<\|channel>thought\n<channel\|>`. |
| **`Qwen3-14B`** | 32.768 (`max_pos` 40.960; YaRN 131K) | **RULER Avg 94,6** (no-think: 4K 98,0 → 32K 96,1 → 128K 85,1) / 90,1 (think) | 70,4 (think) / 61,5 (no-think) (v3) | — | 62,6 (think) / 29,8 (no-think) (v5) | **CẤM greedy ở thinking mode** (lặp vô tận). Bỏ thinking mất ~23 điểm tiếng Việt Table 33 (66,1 → 43,2) và -32,8 điểm LiveCodeBench! |
| **`Qwen3-8B`** | 32.768 (`max_pos` 40.960; YaRN 131K) | **RULER Avg 89,1** (no-think: 32K 91,2 → 128K 77,4) / 84,4 (think) | 68,1 (think) / 60,2 (no-think) (v3) | — | 57,5 (think) / 22,8 (no-think) (v5) | **CẤM greedy ở thinking mode.** Non-think tiếng Việt Table 33 tụt 63,5 → 38,4; tắt thinking gần như tê liệt suy luận khó. |
| **`Qwen3-4B-Instruct-2507`** | **262.144** | No data found (bản 2507) | 61,9 (v3) | ~25,9 avg | — | Chỉ chạy non-thinking, cực nhanh, hợp làm fallback nhẹ hoặc speed guard. |
| **`Ministral-3-8B-Instruct-2512`** | **262.144** *(YaRN 16K→256K)* | No data found | No data found | — | 61,6 *(bản Reasoning)* (v6) | Không có số liệu tiếng Việt; cần `vLLM >= 0.12.0` (`mistral_common >= 1.8.6`). |
| **`microsoft/phi-4`** | **16.384** | No data found | — | — | — | **LOẠI** vì context quá ngắn cho DataMate. |

**Bằng chứng coding thực chiến (độc lập, quantized trên phần cứng cục bộ):** Theo thử nghiệm đa seed chạy Go test suite thật của Miguel Filipe (04/2026), trên phần cứng cục bộ với `--reasoning off` để tránh tràn context, dòng Gemma 4 ổn định hơn Qwen3.5 khi lượng tử hóa 4-bit (`MXFP4`/`Q4_K_M`), trong khi Qwen3.5 dễ dao động khi bị quant nặng (`Q4_K_M`). Tuy nhiên trên DataMate với **2× RTX 5090 (32 GB/GPU)**, `Qwen3.5-9B` chạy thẳng ở **BF16 nguyên gốc (17,98 GiB)** — không phải nén 4-bit!

---

## 4. Đo Đạc Thực Nghiệm Cục Bộ trên Dữ liệu DataMate (`train` & `public_test/rulebook.md`)

Chạy trực tiếp trên `tokenizer.json` chính thức tải từ các revision ghim của 3 ứng viên chính và toàn bộ `30 business` của tập `train` (`questions.jsonl`, `README.md`, CSV/XLSX/SQLite schema + 3 dòng mẫu mỗi bảng/sheet) + `rulebook.md` public test:

| Chỉ số đo thực tế trên DataMate | `Qwen/Qwen3-8B` | `Qwen/Qwen3.5-9B` | `google/gemma-4-12B-it` *(pre-cutoff `707f0a3b`)* | Ý nghĩa kỹ thuật |
|---|---:|---:|---:|---|
| Tổng vocab | 151.669 | 248.070 | 262.144 | |
| **Token CJK (`U+4E00..9FFF`, `3400..4DBF`)** | **25.665 (16,92%)** | **55.328 (22,30%)** | **20.549 (7,84%)** | Qwen3.5 nhiều token CJK gấp >2,1× Qwen3-8B $\rightarrow$ bắt buộc chặn ở decoder/validator. |
| `rulebook.md` train (token) | 4.745 | **4.464** | 4.579 | Qwen3.5 tiết kiệm ~5,9% token tiếng Việt so với Qwen3-8B. |
| `rulebook.md` public test (token) | 6.022 | **5.665** | 5.827 | Rulebook private có thể còn dài hơn. |
| `README` (30 biz train, trung vị / max) | 781 / 3.869 | **739 / 3.672** | 779 / 3.769 | |
| Câu hỏi (3.000 câu train, trung vị / max) | 23 / 89 | **21 / 80** | 21 / 80 | |
| Schema + 3 dòng mẫu (trung vị / p90 / max) | 2.121 / 8.345 / 9.015 | **2.035 / 8.073 / 8.726** | 2.098 / 8.235 / 8.868 | Nặng nhất: `biz_119` (**28 bảng, 281 cột**), `biz_120` (27 bảng, 284 cột), `biz_128` (25 bảng, 263 cột). |
| **Tổng tĩnh `rulebook_pub + README + Schema` (trung vị / max)** | **8.612 / 18.693** | **8.194 / 17.871** | **8.387 / 18.259** | **Chưa gồm** system prompt (~1,2k), entity links (~1k), kết quả DuckDB và 3 lượt sửa lỗi SQL + thinking (~6–12k). |

**Kết luận sống còn từ phép đo này:**
- Tổng tĩnh ở `biz_119` đã là **18.693 token** trên `Qwen3-8B`. Cộng thêm system prompt, sample query probe và vòng lặp sửa lỗi DuckDB 3 lượt (đặc biệt nếu bật `<think>` vài nghìn token ở lượt cuối), tổng độ dài phiên dễ dàng chạm hoặc vượt **32.768–40.960 token**!
- Vì bằng chứng độc lập (Beskorovainyi 2026) chỉ ra **cắt schema bằng schema linking làm giảm hoặc không cải thiện accuracy** trong khi đầy đủ schema an toàn hơn, một model có **context native 262.144 token** như `Qwen3.5-9B` là lợi thế kiến trúc cực lớn để **nhét toàn bộ schema + rulebook + 3 vòng sửa lỗi mà không phải bật YaRN** (vốn làm giảm chất lượng ở prompt ngắn).

---

## 5. Phân Tích Hạ Tầng, KV Cache & Tương Thích vLLM trên `2 × RTX 5090 32 GB`

Đọc trực tiếp `config.json` của các model và `vllm-project/vllm` releases:

| Thông số triển khai | `Qwen/Qwen3-8B` | `Qwen/Qwen3.5-9B` | `google/gemma-4-12B-it` (`707f0a3b`) | `Qwen/Qwen3-14B` |
|---|---|---|---|---|
| Trọng số BF16 | 15,26 GiB | 17,98 GiB | 22,28 GiB | **27,51 GiB** |
| Cấu trúc Attention | 36 lớp Full GQA (`kvH=8, d=128`) | **24 lớp Gated DeltaNet + 8 lớp Full (`kvH=4, d=256`)** | 40 lớp Sliding (`sw=1024`) + 8 lớp Full (`kvH=8, d=256`) | 40 lớp Full GQA (`kvH=8, d=128`) |
| **KV Cache BF16 / 1 token** | **144 KiB/tok** | **32 KiB/tok** *(full attn)* + state tuyến tính cố định | **64 KiB/tok** *(full attn)* + sliding 1024 | **160 KiB/tok** |
| **KV Cache BF16 ở 32K / 64K** | 4,50 GiB / 9,00 GiB *(vượt native)* | **1,00 GiB / 2,00 GiB** *(FP8: 0,5 / 1,0 GiB!)* | 2,00 GiB / 4,00 GiB | 5,00 GiB / 10,00 GiB |
| Vừa **1× RTX 5090 (32 GB)** ở BF16? | **Có** (dư ~15 GiB; chạy 2 worker TP=1) | **Có** (dư ~12 GiB, bật `--language-model-only` dư thêm; chạy 2 worker TP=1 hoặc tách GPU 1 cho helper) | **Chật** (~8 GiB còn lại cho CUDA graph + activation + KV); nên chạy **TP=2** hoặc ép FP8 KV cache + `max-model-len 32768` | **Rất rủi ro OOM trên 1 GPU** (chỉ còn 4,5 GiB); **bắt buộc TP=2** |
| Tương thích `vllm/vllm-openai:v0.10.1.1` (image BTC gợi ý) | **Sẵn sàng** | **KHÔNG** (đòi **`vLLM >= v0.17.0`**) | **KHÔNG** (đòi **`vLLM >= v0.23.0` / `gemma4-unified`**) | **Sẵn sàng** |
| Phiên bản vLLM hỗ trợ Blackwell `sm_120` | `v0.10.1.1` (BTC test) | `v0.18.1` (`2026-03-31`) / `v0.29.0` (`2026-09-09`) / `v0.32.0` (`2026-10-18`); xác nhận thực tế RTX 5090 với `vllm/vllm-openai:nightly` (`v0.17+`) | `v0.29.0` (`cu129`) / `gemma4-unified` nightly | `v0.10.1.1` |
| Structured Output (`structured_outputs` / `xgrammar`) | Hỗ trợ | Hỗ trợ (cần kiểm `--language-model-only` + parser trên image mới) | Hỗ trợ (lưu ý `<\|channel>thought\n<channel\|>` khi ép grammar) | Hỗ trợ |
| Lưu ý kỹ thuật đặc biệt | Cấm greedy khi thinking | Lỗi `causal_conv1d_update` (`vllm#34571`): giảm `--max-cudagraph-capture-size`; dùng chat template sửa lỗi tool-call bleed | Bản `707f0a3b` trước cutoff **còn 210 glitch tokens** (bản vá `43c9d014` ngày 30/10 phạm luật cutoff!) | Chậm nhất trong 4 model |

---

## 6. Kết Luận Lựa Chọn & Lộ Trình Chốt Kiến Trúc cho Team

### 6.1. Quyết định đề xuất để Team chốt

1. **Chốt mục tiêu sản phẩm chính là nhánh `Qwen/Qwen3.5-9B` (`c2022362...`, 9,65B):**
   - **Vì sao phù hợp nhất với bài toán DataMate:**
     - **Mạnh nhất tiếng Việt ở phân khúc ≤ 15B (`71,93` SEA-HELM VI)**, hơn cả `gemma-4-12B-it` (`69,90`), `Qwen3-14B` (`69,07`) và `Qwen3-8B` (`68,17`), đặc biệt dẫn đầu về NLU tiếng Việt (`69,28`) và tuân thủ chỉ dẫn (`92,18`).
     - **Giải quyết triệt để điểm nghẽn Context Window:** Native `262.144` token chứa trọn `rulebook.md` + `README.md` + toàn bộ DDL & mẫu dòng của shop 28 bảng (`17.871` token) + 3 vòng sửa lỗi DuckDB mà không cần cắt schema (tránh mất bảng) hay bật YaRN.
     - **Tối ưu phần cứng RTX 5090 nhất:** Hybrid Gated DeltaNet chỉ tốn `32 KiB/token` KV cache (`1–2 GiB` ở 32K–64K), trọng số BF16 `17,98 GiB` **chạy thoải mái trên 1 GPU**, cho phép **chạy 2 worker song song trên 2 GPU** (gấp đôi tốc độ cho 500 câu) hoặc **tách GPU 1 chạy Decision Gate `d3-mini` / `Quyet-1.0-Medium`** (`9,65B + 4,54B = 14,19B < 15B`).
     - **Agent & Tool calling tốt nhất nhóm (`66,1` BFCL v4, `79,1` TAU2-Bench)** — khớp với vòng lặp agentic sinh SQL thăm dò DB + sửa lỗi theo thông báo DuckDB.
   - **Điều kiện hạ tầng cần team thống nhất hôm nay:** Chấp nhận **nâng base image Docker** từ `v0.10.1.1` lên bản vLLM mới hơn hỗ trợ `Qwen3_5ForConditionalGeneration` + `sm_120` (ví dụ `vLLM v0.29.0+cu129` hoặc `v0.32.0`, dung lượng tar vẫn nằm xa dưới trần 100 GB), và **verify 1 bài smoke test trên RTX 5090** (đặc biệt `xgrammar` + `--language-model-only` + `NCCL_P2P_DISABLE=1`).

2. **Dùng `Qwen/Qwen3-8B` (`b968826d...`, 8,19B) làm Mốc 0 dựng pipeline song song (không chờ build Docker mới):**
   - Trong lúc 1 người dựng & test image vLLM mới cho `Qwen3.5-9B`, team vẫn phát triển và chạy end-to-end toàn bộ pipeline Phase 1–2–3 trên `vllm/vllm-openai:v0.10.1.1` + `Qwen3-8B`. Theo ADR 0002, đổi model về sau chỉ là đổi cấu hình `models/manifest.toml` + 1 adapter engine.

3. **Các nguyên tắc pipeline bắt buộc đi kèm model để tối đa hóa PA:**
   - **Không** dùng model fine-tune ViText2SQL cộng đồng; **không** dùng `flash-sqlite-4b` (vi phạm cutoff `2026-10-27`); **không** dùng seq2seq normalizer tự do sửa câu hỏi (giữ nguyên câu gốc + từ điển/rule đối chiếu bề mặt trong dữ liệu).
   - **Bắt buộc** có **Execution-Guided Self-Correction (≤ 3 vòng)** + **1 bước thăm dò giá trị thật trong DB** (học theo `sqrl-9b` / HarnessSQL) vì đây là cơ chế duy nhất đem lại mức tăng ổn định nhất trong các thực nghiệm 2026.
   - **Không** bật schema linking cắt bảng khi toàn bộ schema vẫn nằm gọn dưới ngưỡng an toàn của `Qwen3.5-9B`.
   - **Không** bật multi-sample self-consistency (8–32 mẫu) mặc định vì tốn 5×–39× thời gian mà mức tăng không ổn định; thay vào đó ưu tiên **Cross-check bằng code/2 đường tính + Decision Gate calibrated trên train holdout** để đẩy các ca mơ hồ về `abstain` (0 điểm thay vì `-1`).

### 6.2. Ma trận Thí nghiệm Chốt Cuối trên `train` Holdout (E1–E3)

| Vòng test (trên 6–10 business giữ riêng của `train`) | Các nhánh đấu trực tiếp | Tiêu chí thắng (`ACCEPTED`) |
|---|---|---|
| **T1 (Kiểm chứng hạ tầng & baseline)** | `Qwen3-8B` (`v0.10.1.1`) vs `Qwen3.5-9B` (`v0.29+`/`v0.32`, `--language-model-only`, chặn CJK) | Xác minh `Qwen3.5-9B` chạy ổn định offline trên RTX 5090, `structured_outputs` pass, thời gian $< 40\text{ s/câu}$, $|\Delta \text{PA}| \le 0{,}03$. |
| **T2 (Thinking vs Non-Thinking & đối chứng `sqrl-9b`, `gemma-4-12B`)** | (a) `Qwen3.5-9B` Non-thinking greedy (`temp=0`) vs (b) `Qwen3.5-9B` Thinking (giới hạn budget) vs (c) `feyninc/sqrl-9b` *(vs `gemma-4-12B-it` nếu T1 Qwen gặp vấn đề)* | Chọn nhánh có **PA cao nhất trên holdout `train`** (đặc biệt trên lát cắt câu không dấu/teencode và câu `unanswerable`). |
| **T3 (Giá trị thực của Decision Gate)** | Code Gate (`0B`) vs `vllm-sr/d3-mini` (`4,54B`) vs `chinhnc/Quyet-1.0-Medium` (`4,66B`) ghép sau nhánh thắng T2 | Chỉ giữ model 4B nếu chứng minh tăng PA thực trên holdout so với Code Gate và tổng thời gian 500 câu $\ll 6\text{ giờ}$. |

---

## 7. Nguồn Tham Khảo Đã Kiểm Chứng

1. **SEA-HELM Vietnamese Leaderboard (AI Singapore, snapshot 2026-09-18):** [https://leaderboard.sea-lion.ai/detailed/VI](https://leaderboard.sea-lion.ai/detailed/VI) *(trích trực tiếp 58 model và 8 competency con từ SSR data)*; đối chiếu qua [AURION](https://aurion.semai.id/benchmarks/sea-helm/).
2. **VMLU & VN-Bench:** [https://vmlu.ai/leaderboard](https://vmlu.ai/leaderboard), [https://www.nrl.ai/en/bench](https://www.nrl.ai/en/bench), ACL 2025 VMLU Paper [https://aclanthology.org/2025.acl-long.563/](https://aclanthology.org/2025.acl-long.563/).
3. **Nghiên cứu độc lập Text-to-SQL Open-Weight (Oct 2026):** Vladimir Beskorovainyi, *"How far do on-premises open LLMs get on Text-to-SQL? A cross-family size and technique frontier on BIRD"*, [arXiv:2606.29733](https://www.alphaxiv.org/abs/2606.29733).
4. **OmniSQL & Arctic-Text2SQL-R1 & HarnessSQL & BIRD:** [arXiv:2503.02240](https://arxiv.org/pdf/2503.02240), [arXiv:2505.20315](https://arxiv.org/pdf/2505.20315), [arXiv:2610.12274](https://arxiv.org/abs/2610.12274), [bird-bench.github.io](https://bird-bench.github.io/).
5. **Model Cards & Technical Reports chính thức:**
   - [`Qwen/Qwen3.5-9B`](https://huggingface.co/Qwen/Qwen3.5-9B), [`Qwen/Qwen3-8B`](https://huggingface.co/Qwen/Qwen3-8B), [`Qwen/Qwen3-14B`](https://huggingface.co/Qwen/Qwen3-14B), [`Qwen/Qwen3-4B-Instruct-2507`](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), [Qwen3 Technical Report (arXiv:2505.09388)](https://arxiv.org/abs/2505.09388).
   - [`google/gemma-4-12B-it`](https://huggingface.co/google/gemma-4-12B-it), [Gemma 4 License](https://ai.google.dev/gemma/docs/gemma_4_license).
   - [`mistralai/Ministral-3-8B-Instruct-2512`](https://huggingface.co/mistralai/Ministral-3-8B-Instruct-2512), [arXiv:2601.08584](https://arxiv.org/abs/2601.08584).
   - [`feyninc/sqrl-9b`](https://huggingface.co/feyninc/sqrl-9b), [`AlioLeuchtmann/flash-sqlite-4b`](https://huggingface.co/AlioLeuchtmann/flash-sqlite-4b), [`XGenerationLab/XiYanSQL-QwenCoder-14B-2504`](https://huggingface.co/XGenerationLab/XiYanSQL-QwenCoder-14B-2504), [`Snowflake/Arctic-Text2SQL-R1-7B`](https://huggingface.co/Snowflake/Arctic-Text2SQL-R1-7B).
6. **vLLM & Triển khai RTX 5090:** [vLLM Structured Outputs Docs](https://docs.vllm.ai/en/latest/features/structured_outputs/), [vLLM Qwen3.5 Recipe](https://recipes.vllm.ai/Qwen/Qwen3.5-9B.md), [vLLM Gemma 4 12B Recipe](https://recipes.vllm.ai/google/gemma-4-12B-it.md), [Li-Lee/vllm-qwen3.5-nvfp4-5090](https://github.com/Li-Lee/vllm-qwen3.5-nvfp4-5090), [Miguel Filipe Local LLM Coding Benchmark](https://msf.github.io/blogpost/local-llm-coding-harder-test.html).
7. **Quy chuẩn & Tài liệu nội bộ dự án:** [`Docker_guideline.md`](../00_reviews/Docker_guideline.md), [`Evaluation.md`](../00_reviews/Evaluation.md), [`01_inference_model_candidates.md`](01_inference_model_candidates.md), [`02_system_one_decision_models.md`](02_system_one_decision_models.md), [`04_model_selection_log.md`](04_model_selection_log.md).

---

> [!INFO] **Agent Attribution**
> Nghiên cứu tổng hợp, kiểm chứng trực tiếp qua Hugging Face API, dữ liệu SSR của SEA-HELM (2026-09-18), mã nguồn vLLM releases và đo đạc thực tế trên bộ tokenizer + 30 business `train` của DataMate bởi **Claude Code (`claude-code`)** ngày 2026-11-11. Chưa chạy inference trực tiếp trên RTX 5090 để đo PA cuối cùng; toàn bộ điểm benchmark giữ nguyên theo nguồn trích dẫn.
