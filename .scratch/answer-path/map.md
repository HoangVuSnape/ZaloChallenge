# Effort Map: Answer Path (Từ câu hỏi tới đáp án qua Metric Query)

Effort thực hiện [ADR 0004](../../docs/adr/0004_metric_query_ir_answer_path.md).
Mục tiêu điểm số: Nâng Penalized Accuracy (PA) từ mức baseline **0.251** lên vùng **0.35 – 0.45+**, chuẩn bị sẵn sàng image Docker offline nộp trước hạn 16/11/2026.

---

## 1. Ưu tiên HÔM NAY (14/11/2026): Tối ưu Workflow & Harness để Nâng PA

Tập trung loại bỏ 229 câu trả lời sai trên Public Test (chuyển thành Đúng hoặc Abstain để không bị phạt −1):

| Thứ tự | Ticket | Tiêu đề | Trọng tâm công việc | Trạng thái |
|---|---|---|---|---|
| **1** | **[33](issues/33-type-agreement-gate.md)** | Type-Agreement & Sanity Gate | Chặn câu sai format (hỏi list/percent nhưng trả number) $\rightarrow$ chuyển thành `abstain`, cứu ngay điểm phạt | `resolved` ✅ |
| **2** | **[34](issues/34-package-few-shot-pool.md)** | Đóng gói `few_shot_pool.jsonl` | Chấm dứt zero-shot của Qwen3-8B; nạp 313 mẫu chuẩn (252 active non-holdout) cho `series`, `top_k`, `days_from`, `share_of_total` | `resolved` ✅ |
| **3** | **[25](issues/25-model-output-contract.md)** | Schema Contract & Output Rule | Tích hợp toán tử `series` và sửa schema `const: []` không để model tự do bịa filter | `resolved` ✅ |
| **4** | **[30](issues/30-topk-empty-and-share-output.md)** | Top-k rỗng & Cửa sổ giá | Nối tên từ `gold_product`, kích hoạt `days_from` cho cửa sổ giá, sửa họ Tống | `resolved` ✅ |
| **5** | **[35](issues/35-rerun-eval-with-fixes-and-gates.md)** | Tái đánh giá Train & Public Shards | Áp dụng toàn bộ code mới (25+30+33+34) vào pipeline calibrate và eval train | `resolved` ✅ |
| **6** | **[36](issues/36-retune-calibrator-with-domain-and-gate-signals.md)** | Tinh chỉnh Calibrator | Fit lại trọng số với tín hiệu Gate và table availability, thắt chặt soft-abstain | `resolved` ✅ |

---

## 2. Ưu tiên NGÀY MAI (15/11/2026): Đóng gói Docker & Chạy Thử Offline GPU

Chuẩn bị sản phẩm nộp chính thức trước hạn chót 23:59 ngày 16/11:

| Thứ tự | Ticket | Tiêu đề | Trọng tâm công việc | Trạng thái |
|---|---|---|---|---|
| **1** | **[11](issues/11-model-runtime-loop.md)** | Nối Model thật & Runtime loop offline | Tải weights Qwen3-8B, điền sha256/revision trong `manifest.toml`, verify khởi động | `claimed` |
| **2** | **[17](issues/17-submission-readiness.md)** | Đóng gói Image & Kiểm tra tính tất định | Build Docker image, chạy `--network none` trên máy GPU, đo giây/câu, nộp thử bài | `ready-for-human` *(hoãn sang 15/11)* |
| **3** | **[38](issues/38-conservative-calibrator-threshold.md)** | Ngưỡng calibrator thận trọng + tín hiệu câu lạ | Thêm `few_shot_top`; chọn ngưỡng bằng leave-one-business-out theo P25 PA từng shop; sửa default `mean_logprob`. Không cần GPU, chạy song song với 17 | `done` |
| **4** | **[41](issues/41-zero-answer-gate.md)** | Chặn đáp án tổng bằng 0 | Train: đáp án 0 sai 50/53; chặn ở `value`/`share_of_total`/`having_count`, chừa `compare`. Train PA 0,7323 → 0,7483 | `done` |
| **5** | **[43](issues/43-entity-name-formatting.md)** | Tên trong đáp án dính mã/SĐT | `list`/`table` dính SĐT; bóc đuôi `(...)` theo Rulebook §9, tăng +6đ ròng trên Kaggle | `resolved` ✅ |
| **6** | **[42](issues/42-dropped-constraint-unanswerable.md)** | Ràng buộc trên thuộc tính thiếu bị bỏ lặng lẽ | 14 câu gold `unanswerable` bị trả số (giới tính, địa chỉ, lý do huỷ, lãi gộp); trường `unmapped` + từ chủ quan | `done` |
| **7** | **[44](issues/44-unsold-items-count.md)** | Đếm mặt hàng không bán được | Mẫu "mặt hàng ế" (~12 câu train) mà metric query không diễn đạt được; output `unsold_count` | `done` |
| **8** | **[45](issues/45-missing-attribute-code-gate.md)** | Code Gate chặn thuộc tính thiếu (Safe Abstain) | Chặn lãi gộp, giá vốn, giới tính, lý do hủy, nhóm khách khi shop thiếu; đưa về abstain | `resolved` ✅ |
| **9** | **[46](issues/46-ranking-tie-breaker.md)** | Tie-breaker chuẩn trong SQL Compiler | Thêm `ORDER BY {measure} DESC, {tie} ASC, {label} ASC` với code của dimension ngoài | `resolved` ✅ |

---

## 3. Các Ticket Hoãn lại / Xếp dưới (Chỉ làm khi thừa thời gian hoặc sau 16/11)

| Ticket | Tiêu đề | Lý do tạm hoãn | Trạng thái |
|---|---|---|---|
| **[23](issues/23-batch-model-calls-per-shop.md)** | Batch model calls per shop (vLLM) | Tối ưu thời gian (~20s/câu hiện vẫn chạy kịp trần 6h); ưu tiên accuracy trước | `needs-triage` |
| **[26](issues/26-model-json-truncated.md)** | Output JSON bị cắt giữa chừng | Chủ động giữ abstain cho câu thiếu bảng; không để biến thành unanswerable sai | `needs-triage` |
| **[15](issues/15-stock-debt-purchase-measures.md)** | Measure tồn kho, công nợ, giá | Chặn bởi `gold-cleaning` (chưa có bảng gold); cố làm dễ sinh lỗi −1 điểm | `claimed` (abstain) |
| **[28](issues/28-data-absent-false-negatives.md)** | Trả unanswerable vì gold thiếu bảng | Thuộc phạm vi của ticket 15; an toàn nhất là duy trì abstain | `claimed` *(sửa phần thuốc)* |
| **[18](issues/18-entity-linking-recall.md)** | Recall entity linking từ mượn/viết tắt | Dễ gây false-positive (khớp nhầm tên); rủi ro sai bị phạt −1 | `ready-for-agent` |
| **[20](issues/20-multi-measure-and-set-operators.md)** | IR cho câu nhiều số, measure ghép | Biên độ câu ít (< 2%), chi phí dev lớn | `needs-triage` |
| **[21](issues/21-rule-drift-detection.md)** | Phát hiện rulebook đổi nghĩa | Chưa cần thiết cho train/public test | `needs-triage` |
| **[22](issues/22-unseen-industry-validation.md)** | Validation mô phỏng ngành chưa thấy | Nhiệm vụ validation dài hạn | `needs-triage` |
| **[24](issues/24-measure-endpoint-latency.md)** | Đo độ trễ endpoint Kaggle | Đã có số đo thực tế từ đợt chạy ticket 31 | `needs-triage` |
| **[19](issues/19-bounded-repair-loop.md)** | Vòng sửa có giới hạn (sinh lại khi lỗi) | Đã làm R2/R3 (+0,018 PA trên log train) và 1 lượt gọi lại model; lượt gọi lại chưa đo, chờ endpoint | `claimed` |
| **[39](issues/39-dynamic-sql-probe.md)** | Thử SQL động trên gold (đo trần, `free-stack`) | Spike xong: SQL ≤15B thua metric (14B PA 0,13 vs 0,71); SQL làm kiểm chứng có tín hiệu mạnh; Gemini Flash SQL 0,84 nhưng không nộp được | `done` |
| **[47](issues/47-host-qwen3-5-9b-kaggle.md)** | Notebook Kaggle host Qwen3.5-9B (vLLM 0.17, T4 x2) | Host được trên T4; public v4 (ép schema) không hơn 8B trên 259 câu chung → giữ 8B (16/11) | `claimed` |
| **[40](issues/40-sft-dataset-metric-query.md)** | Bộ dữ liệu SFT cho 8B sinh metric query | Sau 16/11: nhãn tự kiểm (2.396 câu) + teacher cho câu thiếu; chia theo shop seed42; không thinking | `ready-for-agent` |

---

## 4. Các Ticket ĐÃ HOÀN THÀNH (Resolved)

- [x] **01**: Khai báo gói `query/` và sửa ranh giới import
- [x] **02**: Tracer bullet — "doanh thu tháng M/YYYY" đi hết hai seam
- [x] **03**: Time label tương đối
- [x] **04**: Entity linking trên gold
- [x] **05**: Top-k và argmax
- [x] **06**: So sánh hai kỳ và hai thành viên
- [x] **07**: Toán tử bổ sung — share of total, đếm có ngưỡng, xu hướng
- [x] **08**: Phân biệt `unanswerable` với abstain
- [x] **10**: Context builder và schema theo câu
- [x] **12**: Harness đánh giá trên train
- [x] **16**: Ngữ nghĩa dimension khách, mặt hàng, nhóm hàng theo §3
- [x] **25**: Model trả output và group_by sai schema (thêm `series` và schema `const: []`)
- [x] **27**: Nhãn thời gian tương đối bị chọn sai
- [x] **29**: Linking bỏ sót hoặc nhầm thực thể
- [x] **30**: Top-k rỗng và output tỉ trọng sai (nối `gold_product`, `days_from`, sửa họ Tống)
- [x] **31**: Chạy public test trên 2 endpoint Kaggle song song rồi gộp kết quả
- [x] **32**: Giảm câu sai: chặn `unanswerable` yếu và đóng gói calibrator (PA 0.211 $\rightarrow$ 0.251)
- [x] **33**: Type-Agreement & Sanity Gate chặn câu sai format (sửa `%` regex, chặn lệch kiểu)
- [x] **34**: Đóng gói `few_shot_pool.jsonl` (313 mẫu, chấm dứt zero-shot)
- [x] **35**: Tái đánh giá Train & Public Shards với bộ gate và few-shot mới
- [x] **36**: Tinh chỉnh Calibrator & Domain/Shop Gating (lọc bỏ 82 câu lỗi, chặn thảm họa dev_012, PA holdout +0.065)

> **Public test 15/11 (lần 2):** PA **0,335** (lần trước 0,251), Qwen3-8B trên Kaggle với pipeline ticket 19, 38, 41–46. File nộp: `data/derived/public_test_shards_v2/merged_calibrated/submission.jsonl` (637 trả lời, 363 abstain). Điểm public chỉ để theo dõi, không dùng để chỉnh ngưỡng hay luật.
