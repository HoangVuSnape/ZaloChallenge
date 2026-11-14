---
id: "00_system_blueprint"
title: "System Blueprint — Kiến trúc tổng thể DataMate"
category: "architecture"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Researcher / System Architect"
source_ref: "Tổng hợp arXiv/OpenAlex/alphaXiv + kiểm chứng repo GitHub 2026-11-03"
tags:
  - architecture
  - blueprint
  - budget
  - datamate
---

# System Blueprint — Kiến trúc tổng thể DataMate

## 1. Mục tiêu (Objective)

Chốt kiến trúc 9 tầng cho agent hỏi–đáp tiếng Việt trên dữ liệu bảng, kèm phân bổ **ngân sách tham số** và **ngân sách thời gian** trước khi viết bất kỳ dòng code inference nào. Tài liệu này là điểm vào; các tầng chi tiết nằm ở các file được trỏ tới ở §3.5.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

| Ràng buộc | Giá trị | Nguồn |
|---|---|---|
| Tổng tham số **cộng dồn** mọi model dùng lúc inference | ≤ **15B** (tính cả MoE, mọi embedding/reranker/classifier) | `Rule_submission.md` Điều 2 |
| Thời gian chạy toàn bộ private test | ≤ **6 giờ** wall-clock, **tính cả load model** | `Rule_submission.md` Điều 7 |
| Phần cứng verify | 2 × RTX 5090 (32 GB mỗi card, 64 GB tổng), 512 GB RAM, CUDA ≥ 12.8 | `Rule_submission.md` Điều 7 |
| Mạng | Offline hoàn toàn, `--network none` | `Rule_submission.md` Điều 3 |
| Data mount | `/data` **read-only**; ghi ra ngoài | `Rule_submission.md` Điều 5 |
| Output | `/result/submission.jsonl`, mỗi câu đúng một dòng | `Rule_submission.md`, `Desc.md` |
| Chấm điểm | **PA = (correct − wrong) / N**; `abstain`/thiếu = 0; trả lời sai **hoặc trả lời câu unanswerable** = −1 | `Evaluation.md` |
| Tái lập | \|PA(upload) − PA(re-run)\| ≤ **0.03**, nếu không phải giải trình log | `Rule_submission.md` Điều 8 |

Hệ quả trực tiếp của PA: đây **không** phải bài tối đa hoá accuracy. Đây là bài tối đa hoá kỳ vọng có dấu, nên hành vi "từ chối trả lời" có giá trị dương thật.

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Sáu điều chỉnh so với cách đọc đề bài thông thường

Sáu điểm dưới đây không phải bắt bẻ câu chữ — mỗi điểm, nếu hiểu sai, dẫn tới một quyết định kiến trúc sai và mất điểm thật.

**3.1.1. "15B" là ngân sách *cộng dồn*, không phải "model lớn nhất ≤ 15B".**
Generator 14B + embedder 0.57B + reranker 0.57B = 15.14B → **vượt**. Nếu chọn một model 14B duy nhất thì gần như không còn chỗ cho tầng xác minh — mà dưới PA có dấu, **tầng xác minh chính là nơi sinh ra điểm**.

**3.1.2. `abstain` và `unanswerable` là hai hành động khác nhau về payoff.**
`abstain` = 0 trong mọi trường hợp → luôn an toàn. `unanswerable` = **đặt cược**: +1 nếu câu thật sự không trả lời được, **−1** nếu trả lời được. Chỉ được phát `unanswerable` khi $P(\text{unanswerable}) > 0.5$ — không phải khi "không tìm thấy bảng". Chi tiết: `02_abstain_framework.md`.

**3.1.3. $p$ trong $p > 0.5$ phải là xác suất **đồng thời** (type ∧ value) đúng.**
Một con số đúng độ lớn nhưng sai type (`number` thay vì `percent`) là −1. Nếu tách "chắc về type" và "chắc về value" rồi nhân với nhau, bạn sẽ đánh giá cao hơn thực tế — và đó là kiểu sai lệch nguy hiểm nhất, vì nó khiến bạn trả lời **nhiều hơn** mức nên trả lời.

**3.1.4. Dòng thiếu = 0 điểm, nhưng exception không bắt được thì tệ hơn 0 điểm.**
Một exception ở câu thứ 4.000 có thể làm hỏng cả file JSONL. Pipeline **phải** có đường suy giảm: mọi lỗi → một dòng `{"id": ..., "type": "abstain"}` hợp lệ. Đây là yêu cầu cứng.

**3.1.5. Ngân sách thời gian là ràng buộc chặt hơn ngân sách tham số.**
64 GB VRAM chứa thoải mái 8B + 4B @4-bit (~8 GB) cộng KV cache. Ràng buộc thật là 6 giờ chia cho số câu hỏi (§3.3). Mọi chiến lược "sample 8 lần rồi vote" phải được kiểm tra bằng số học này **trước khi** viết code.

**3.1.6. Không phải "chọn giữa" text-to-SQL và Pandas.**
Chạy trên bảng đầy đủ đạt **78%**, còn để model đọc biểu diễn văn bản top-5 chỉ đạt **15%** (FiCo, arXiv:2610.03958, Bảng 1, tr.2). So trực tiếp: **SQL-only 90.0%** vs **chunk-only 75.5%** (SQuARE, arXiv:2512.04292, Bảng IV, tr.6). Kiến trúc đúng là **SQL là đường chính, retrieval/Pandas là đường dự phòng và kênh kiểm chứng chéo**.

### 3.2. Phân bổ ngân sách tham số

| Thành phần | Model đề xuất | Tham số | VRAM @4-bit | Vì sao cần |
|---|---|---:|---:|---|
| Generator | Qwen3-8B / Qwen2.5-Coder-7B | ~8.2B | ~5.0 GB | Viết SQL + Python; ≥ 8B để còn tín hiệu tin cậy |
| Verifier / second opinion | Qwen3-4B-Instruct | ~4.0B | ~2.5 GB | Chấm lại candidate độc lập, sinh "lý do nghi ngờ" |
| Embedder | bge-m3 | 0.57B | ~1.2 GB | Link cột ↔ mention trong câu hỏi, retrieval row-group |
| Reranker | bge-reranker-v2-m3 | 0.57B | ~1.2 GB | Xếp hạng candidate table/column |
| **Tổng** | | **13.4B** | **~10 GB** | còn ~1.6B dự phòng |

Vì sao **không** dùng một model 14B rồi bỏ verifier:

- Nghiên cứu certified deferral (arXiv:2608.05064) chạy 11 model 0.5B–14B cục bộ: **AUROC dưới 2B xấp xỉ 0.5** — verifier 1.5B là vô dụng, không phải "rẻ mà vẫn có ích".
- Cùng bài: **Gemma3-12B đạt 89.2% ARC nhưng AUROC chỉ 0.509** (tr.8). Model giỏi **không tự động biết mình sai**.
- Vì vậy 8B + 4B (hai lần đọc độc lập) đánh đổi tốt hơn 14B + 0B.

> [!WARNING] Chưa chốt với BTC
> "Cộng dồn" là tổng các model *khác nhau* được dùng, hay tổng các model *load cùng lúc*? Embedding model có bị tính? Nếu chỉ tính model lớn nhất resident, phương án 14B + verifier nhỏ quay lại bàn. Xem `docs/00_reviews/01_open_questions.md`.

### 3.3. Phân bổ ngân sách thời gian

6 giờ = 21.600 s. Gọi $N$ là số câu hỏi private test:

| $N$ | Ngân sách / câu | Chiến lược khả thi |
|---:|---:|---|
| 500 | 43.2 s | 4 lượt gọi, beam 6, self-consistency $k{=}8$, repair 2 vòng |
| 1.000 | 21.6 s | 4 lượt gọi, beam 4, $k{=}6$ |
| 2.000 | 10.8 s | 3 lượt gọi, beam 4, $k{=}4$ |
| 5.000 | 4.3 s | 2 lượt gọi, beam 2, $k{=}3$ |
| 10.000 | 2.2 s | 1–2 lượt gọi, greedy + 1 verify |

*(Ước lượng, chưa đo trên máy thật)* Với 8B @4-bit trên 2×5090, decode batch 32 ước đạt ~2.000–4.000 token/s tổng; mỗi câu tốn ~600–1.000 token sinh → ~0.3–0.5 s/câu ở chế độ batch, cộng prefill schema card (~1.5–2k token) và retrieval. Mục tiêu thiết kế: **0.8–2 s/câu**; **đo bằng benchmark 200 câu trước khi chốt $k$.**

Hệ quả: **beam search thay vì sample+vote khi ngân sách chặt.** Ở cùng ngân sách token, beam vượt sample-and-vote trên text-to-SQL có grammar constraint với Qwen2.5 0.5B–7B 4-bit (arXiv:2608.25761). Beam còn cho "agreement" miễn phí: đếm số beam trùng giá trị cuối.

### 3.4. Kiến trúc 9 tầng

![[pipeline.svg]]

Nguyên tắc xuyên suốt: **làm hết những gì liệt kê được bằng code, trước khi gọi model.** Mỗi tầng ghi ra một artifact mà tầng sau (và người kiểm tra) có thể đối chiếu.

| Tầng | Tên | Input | Output | Model? | Chi phí |
|---|---|---|---|---|---|
| 1 | Census | workbook | `data_card.json` | không | 0.1–0.5 s/workbook |
| 2 | Canonicalize | `data_card` | bảng DuckDB | không | < 1 s |
| 3 | Rule compilation | `README.md` | `rule_cards/*.yaml` + views | 1 lượt LLM | vài KB/SME |
| 4 | Question frame | câu hỏi + `as_of_date` | `query_frame` | không (+ từ điển) | ~1 ms |
| 5 | Route & generate | frame + schema card | SQL / Pandas plan | **có** | phần lớn ngân sách |
| 6 | Execute & guard | SQL | value + `flags[]` | không | ~1–50 ms |
| 7 | Serialize | value | JSONL line | không | ~0 |
| 8 | Calibrate | `flags` + agreement | $c$, $u$ | không | ~0 |
| 9 | Decide | $c$, $u$, payoff | answer / unanswerable / abstain | không | ~0 |

### 3.5. Ranh giới module

| Chủ đề | Tài liệu |
|---|---|
| Định tuyến SQL / Pandas / view-hit | `docs/01_architecture/01_routing_strategy.md` |
| Tầng Semantic Cube & Metric Layer (ADR) | docs/01_architecture/04_semantic_cube_and_metric_layer.md |
| Calibration & quyết định abstain | `docs/01_architecture/02_abstain_framework.md` |
| Knowledge graph & semantic layer | `docs/01_architecture/03_knowledge_graph_layer.md` |
| Parse spreadsheet, suy header | `docs/02_data_normalization/00_spreadsheet_parsing.md` |
| Chuẩn hoá số/ngày/đơn vị tiếng Việt | `docs/02_data_normalization/01_cell_formatting_vn.md` |
| Canonical schema DuckDB + guard | `docs/02_data_normalization/02_duckdb_schema.md` |
| Biên dịch README → Rule Card | `docs/03_business_rules/00_rule_compilation_spec.md` |
| Phân loại câu hỏi & dev set | `docs/04_experiments/00_dev_set_taxonomy.md` |
| Nhật ký thực nghiệm | `docs/04_experiments/01_experiment_log.md` |
| Đóng gói Docker | `docs/05_deployment/00_docker_guideline.md` |
| Kiểm tra tái lập trước khi nộp | `docs/05_deployment/01_reproducibility_check.md` |

## 4. Code mẫu (Implementation)

Mã nguồn tham chiếu nằm ở `src/` (repo root, **không** nằm trong vault docs để tránh bị Obsidian index):

| File | Vai trò | Tầng |
|---|---|---|
| `src/cell_structure.py` | Census workbook: $H$, $d$, header path, dòng tổng, route | 1 |
| `src/vn_normalize.py` | Số VN, ngày, cửa sổ thời gian, viết tắt, format đáp án | 2, 4, 7 |
| `src/validators.py` | Fan-out, shape, default-filter, cross-path, unit conflict | 6 |
| `src/abstention.py` | Feature agreement, Platt (IRLS), quyết định theo kỳ vọng | 8–9 |

Ngân sách thư viện: chỉ `openpyxl` (+ `python-calamine` cho pass nhanh), `duckdb`, `sqlglot`. Không graph DB, không ORM, không service ngoài.

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| # | Rủi ro | Mức | Giảm thiểu |
|---|---|---|---|
| R1 | Nhầm đơn vị (×1000): `1.5 tr` vs `1.500.000` vs `1500` | Cao | Guard `magnitude_conflict` |
| R2 | Dòng tổng lọt vào `SUM` → gấp đôi, trông vẫn hợp lý | Cao | Tách `<sheet>__totals` + `additivity_check` |
| R3 | Percent: `10` hay `0.1` | Cao | Đối chiếu dev gold **trước** khi viết pipeline |
| R4 | "Tuần rồi"/"tháng này" mơ hồ (lệch 1–6 ngày) | Cao | Chốt trong rulebook, ghi vào run config |
| R5 | Lịch âm tự tính sai → sai cả tháng | Cao | Chỉ tra bảng được cấp; trượt → `lunar_miss` → abstain |
| R6 | Lượng tử hoá làm model im lặng hơn (20/26 cấu hình tăng over-abstention) | Cao | Refit calibration **sau** khi quantize |
| R7 | Ngưỡng không chuyển được giữa các tập (vi phạm 1.3–30.6 điểm %) | Cao | Refit trên phân phối test; đừng bê ngưỡng |
| R8 | `.xlsx` chưa từng mở bằng Excel → không có cached value → `data_only=True` trả `None` | TB | Phát hiện `n_formula_cells > 0` + body rỗng → fallback hoặc flag |
| R9 | `.csv` encoding legacy (TCVN3 / Windows-1258) | TB | Thử decode có kiểm tra, flag khi nghi ngờ |
| R10 | Tên cột trùng sau khi flatten header | TB | Hậu tố `[2]` trong `flatten_headers` |
| R11 | Một exception làm hỏng cả file JSONL | Cao | `try/except` bao ngoài cùng → dòng `abstain` hợp lệ |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] Tổng tham số các model **thực sự load** ≤ 15B (đếm cả embedding + reranker).
- [ ] Mỗi câu hỏi có đúng một dòng JSONL, kể cả khi exception.
- [ ] `id` khớp tuyệt đối file câu hỏi — không tự sinh, không đổi thứ tự.
- [ ] Quy ước `percent` / `date` / `boolean` / `list` đã đối chiếu dev gold.
- [ ] Chạy lại trên bản copy read-only của test: xác nhận không ghi vào `/data`.
- [ ] Đo wall-clock trên 200 câu, ngoại suy, so với 6 giờ, **để biên an toàn 30%**.
- [ ] Có ít nhất một lần chạy "tắt hết abstention" để biết trần PA nếu luôn trả lời.
- [ ] `|PA(upload) − PA(re-run)| ≤ 0.03` trên một lần chạy lặp lại.

## 7. Ma trận bằng chứng

### A. Chuẩn hoá bảng & cấu trúc spreadsheet

| Nguồn | Bối cảnh | Số liệu then chốt | Bài học kiến trúc |
|---|---|---|---|
| **SQuARE** arXiv:2512.04292 | QA trên bảng nhiều header, có merge | Multi-header **91.3%** vs ChatGPT-4o **28.7%** (tr.5); merged **86.0%**; flat **93.3%**. Chunk-only **75.5%** vs SQL-only **90.0%** (Bảng IV, tr.6). Gemma 3 12B / Llama 3.2 11B lượng tử hoá, T4 15 GB | Ngưỡng định tuyến: $\alpha{=}0.6$, $\beta{=}0.4$, $H \ge 2$, mật độ merge $\rho \approx 0.10$–$0.15$. Bài kết thúc bằng **abstain** khi header mơ hồ |
| **FiCo** arXiv:2610.03958 | Chuẩn hoá workbook → một bảng SQLite mỗi sheet | Biểu diễn văn bản top-5 tốt nhất chỉ **15%**, execute trên bảng đầy đủ **78%** (Bảng 1, tr.2). Workbook gold nâng baseline **66.3 → 76.3** (**10.0 điểm** là giá của chọn sai nguồn) | Đừng để model đọc bảng bị cắt — hãy **execute**. Suy header row bằng số cột + mật độ cell. Wide → long bắt buộc cho chuỗi thời gian |
| **SpreadsheetBench** arXiv:2406.14991 (+ `-2`, NeurIPS 2026) | Thao tác spreadsheet thực tế | Khoảng cách SOTA ↔ người còn lớn; lỗi tập trung ở thao tác nhiều bước trên vùng ô | Dùng làm bộ test *hành vi* cho tầng 2, không để tinh chỉnh model |
| **Cell-level structural prediction** (structural features + GBM) | Phân loại cell-type, header depth | Nhẹ, < 1 s/workbook, không cần GPU | Tầng census phải **hoàn toàn deterministic**; đừng dùng Transformer để đếm merge |

Đọc chéo ba bài này cho ra một quy tắc: *phần "hiểu bảng" phải kết thúc trước khi model được gọi.* Model không thấy merge cell, không thấy `number_format`, không biết dòng "Tổng cộng" là dòng tổng.

### B. Grounding business rule từ tài liệu

| Nguồn | Bối cảnh | Số liệu then chốt | Bài học kiến trúc |
|---|---|---|---|
| **EntSQL** arXiv:2606.03363 | Enterprise text-to-SQL có tài liệu dài | Base **6.8%** → nhồi cả doc **15.9%** → **evidence cô đọng 21.4%** (tr.5). Chuyên gia **84.0%** vs Claude Code **20.3%** (tr.6). Lỗi: **WRONG_FILTER 54.6%**, WRONG_SCOPE 14.4%, WRONG_AGGR 10.0% (tr.7). 1.066 ví dụ, doc 3.6k–5.3k token | Nhồi cả README **làm tăng** lỗi filter. Phải *biên dịch* tài liệu thành view/rule card. Thứ tự ưu tiên guard: filter → scope → aggregate |
| **GROUND** arXiv:2608.26157 | Semantic layer có quản trị | Validate SQL, retry hoặc abstain; **0 hallucination đo được** trên 6 nhóm lỗi | Kiến trúc "view có ràng buộc + validator + abstain" đã có bằng chứng |
| **MDB-Link** arXiv:2608.09588 | Schema linking phân cấp | Link hai tầng (bảng → cột) với Qwen2.5-14B | Link theo tầng rẻ và chính xác hơn link phẳng trên schema rộng |
| **VialectBench** arXiv:2608.10414 | Đầu vào phương ngữ / viết tắt | Thiệt hại trung bình **2.82%**, **QA là task giảm mạnh nhất** | Chuẩn hoá câu hỏi (viết tắt, teencode) là đầu tư nhỏ, lợi ích đo được |
| **arXiv:2610.31422** | 13 cấu hình phân loại tiếng Việt | Bỏ dấu giảm **9.51–15.47** macro-F1 — mức giảm lớn nhất | **Giữ dấu trong prompt**; bỏ dấu chỉ cho *khoá so khớp* |
| **ViText2SQL** (EMNLP 2020 Findings) | ~10.2k cặp câu–SQL, ~5.5k CSDL một bảng | Mô hình supervised ~84% exact match | Tiếng Việt + SQL giải được với model vừa; cái khó là **dữ liệu bẩn** |

### C. Sinh SQL có ràng buộc & engine thực thi

| Nguồn | Bối cảnh | Số liệu then chốt | Bài học kiến trúc |
|---|---|---|---|
| **GRID** arXiv:2607.11951 | Grammar-constrained decoding | **+13 điểm** execution accuracy ở model **0.5B**; mask **3.6–6.7 µs/token** | Ràng buộc ngữ pháp gần như miễn phí latency. **Việc đầu tiên** nên làm ở tầng 5 |
| **PICARD** 10.18653/v1/2021.emnlp-main.779 | Incremental parsing khi decode | Biến T5 "tạm được" thành SOTA trên Spider/CoSQL | Nền tảng lý thuyết của GRID; fallback nếu GRID không tương thích runtime |
| **PCC-SQL** arXiv:2607.12341 | Sinh candidate SQL có ràng buộc tiền tố | Nhiều candidate hợp lệ trong cùng một lần decode | Lấy $k$ candidate mà không cần $k$ lần gọi đầy đủ |
| **arXiv:2608.25761** | Beam vs sample+vote, Qwen2.5 0.5B–7B 4-bit | Ở **cùng ngân sách**, beam **vượt** sample-and-vote | Dùng beam; tính agreement trên beam |
| **sqlsure** (repo) | Semantic inspector cho SQL | Bắt fan-out double-counting, vi phạm additivity, sai join key; **tìm được lỗi thật trong kết quả BIRD/Spider đã công bố** | Fan-out phổ biến ở cả hệ SOTA. Guard này không phải phòng xa |

### D. Calibration & selective prediction

| Nguồn | Bối cảnh | Số liệu then chốt | Bài học kiến trúc |
|---|---|---|---|
| **Calibrated Confidence for Tabular QA** arXiv:2604.12491 | Calibration trên dữ liệu bảng | ECE **0.35–0.64** (bảng) vs **0.10–0.15** (textual QA). Self-eval AUROC **0.52–0.57** vs perturbation **0.74–0.78** (Bảng 6, tr.6). MFA (Markdown/HTML/JSON/CSV) 0.737. Structure-aware recalibration **+10 AUROC**. Risk–coverage Hình 8, tr.24 | **Đừng hỏi model "bạn chắc không".** Dùng nhiễu loạn: đổi serialization, đổi thứ tự cột, đổi cách diễn đạt — đo độ ổn định của *giá trị cuối* |
| **Can LMs Learn When to Abstain?** arXiv:2610.13821 | Học abstain bằng reward | $R_\tau = c - \tau a$ (Eq.1, tr.3–4). Qwen3-14B: coverage **20.2% → 30.9%** ở risk **23.0% → 14.5%** (TriviaQA); trên NQ-Open **vẫn tệ hơn luôn-abstain** | Selector học được **không ổn định giữa các bộ**. Dùng như *một feature*, không phải bộ quyết định duy nhất |
| **Certified Deferral** arXiv:2608.05064 | Deferral có bảo đảm, 11 model 0.5B–14B | AUROC $\approx 0.5$ dưới 2B; Gemma3-12B: 89.2% ARC nhưng AUROC **0.509** (tr.8). **3/22** cặp model–task đạt chứng nhận ở risk 20%, **0/22** ở risk 10% (tr.9). Ngưỡng **không chuyển được** (vi phạm 1.3–30.6 điểm %). **Platt > temperature** | (a) Verifier < 2B vô dụng. (b) Không bê ngưỡng dev → test. (c) Platt, không temperature |
| **Quantization & abstention** arXiv:2610.29657 | Ảnh hưởng lượng tử hoá lên abstain | **20/26** cấu hình giảm bias nhưng **tăng over-abstention** | Lượng tử hoá làm model **im lặng nhiều hơn**. Hiệu chỉnh lại sau khi quantize |

## 8. Câu hỏi mở

Chuyển sang `docs/00_reviews/01_open_questions.md` để không trộn câu hỏi vận hành với đặc tả kỹ thuật.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03, dựa trên vòng tra cứu arXiv/OpenAlex/alphaXiv và kiểm chứng repo GitHub cùng ngày.
