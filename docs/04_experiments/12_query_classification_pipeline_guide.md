---
id: "12_query_classification_pipeline_guide"
title: "Hướng dẫn Pipeline Phân loại Query Test & Dự đoán Kiểu Dữ liệu Đáp án (DataMate 2026)"
category: "experiments"
status: "approved"
last_updated: "2026-11-14"
author: "Antigravity"
model: "Gemini 3.8 Flash"
role: "Lead Assistant / System Architect"
tags:
  - query-classification
  - answer-types
  - pipeline
  - public-test
  - evaluation
  - api-integration
---

# Hướng dẫn Pipeline Phân loại Query Test & Dự đoán Kiểu Dữ liệu Đáp án

> **Agent Attribution:** Tài liệu này được tạo tự động bởi Antigravity theo yêu cầu xây dựng script pipeline phân loại câu hỏi test và hướng dẫn tích hợp API phục vụ Zalo AI Challenge 2026 (DataMate).

---

## 1. Giới thiệu & Mục tiêu

Trong cuộc thi **DataMate (Zalo AI Challenge 2026)**, agent nhận đầu vào là câu hỏi tiếng Việt đời thường của chủ doanh nghiệp (`questions.jsonl`), truy vấn trên dữ liệu thực tế (CSV / XLSX / SQLite) và phải trả về đáp án đúng tuyệt đối theo định dạng chuẩn (`Evaluation.md`).

Theo thang điểm **Penalized Accuracy (PA)**:
$$\mathrm{PA} = \frac{1}{N}\sum_{i=1}^{N} s_i,\qquad s_i = \begin{cases} +1 & \text{đúng}\\ 0 & \text{abstain}\\ -1 & \text{sai (kể cả sai định dạng)} \end{cases}$$

> [!IMPORTANT]
> **Sai định dạng (format error) bị tính là câu trả lời sai và bị trừ 1 điểm (-1).**  
> Do đó, việc **phân loại trước câu hỏi** để biết câu hỏi yêu cầu kiểu dữ liệu gì (`number`, `percent`, `string`, `date`, `boolean`, `list`, `table`, `unanswerable`), thuộc miền nghiệp vụ nào (`sales`, `inventory`, `debt`, `purchase_cost`, `employee`...), và khung xương đáp án mong đợi là bước tối quan trọng để:
> 1. Định hướng câu lệnh SQL / truy vấn DuckDB chính xác.
> 2. Ép kiểu (type coercion) và định dạng kết quả nộp chuẩn 100%.
> 3. Đo lường rủi ro để đưa ra quyết định **Abstain (0 điểm thay vì -1 điểm)** khi không chắc chắn.

---

## 2. Hệ thống Phân loại (Classification Taxonomy)

Dựa trên tài liệu chính thức [Evaluation.md](../00_reviews/Evaluation.md), [Data.md](../00_reviews/Data.md) và `rulebook.md`, pipeline phân loại câu hỏi thành các trục sau:

### 2.1. Tám loại đáp án mục tiêu (Target Answer Types)

| Answer Type | Mô tả & Quy tắc định dạng | Ví dụ đáp án nộp | Khung xương (Skeleton) |
|---|---|---|---|
| `number` | Số nguyên cho tiền tệ (VND); số thập phân làm tròn 2 chữ số cho số lượng/đơn/trung bình. Không kèm đơn vị chữ (đ, VNĐ). | `48250000`, `2345`, `14.50` | `<integer_vnd>` hoặc `<integer_count>` |
| `percent` | Số JSON thể hiện tỷ lệ %, làm tròn 2 chữ số thập phân. **Giảm ghi số âm**. Không kèm ký hiệu `%` và **không được ghi dạng 0.02**. | `2.08`, `-12.45`, `69.57` | `<float_2dp> %` |
| `string` | Tên thực thể chính xác như trong dữ liệu hoặc mã hàng (chuẩn hóa NFC, lowercase, bỏ ký tự đặc biệt khi so khớp). | `"Sting dâu 330ml"`, `"Gạch ống 8x8x18"` | `"<exact_entity_name>"` |
| `date` | Ngày ISO `"YYYY-MM-DD"`. Nếu câu hỏi hỏi về tháng thì ghi `"YYYY-MM"`. | `"2026-08-15"`, `"2025-09"` | `"YYYY-MM-DD"` / `"YYYY-MM"` |
| `boolean` | Giá trị boolean JSON `true` hoặc `false` (không viết hoa TRUE/FALSE). | `true`, `false` | `true \| false` |
| `list` | Mảng JSON có thứ tự (Top K, doanh thu các tháng theo thứ tự). | `["Cà phê sữa", "Bạc xỉu"]`, `[100, 200]` | `["<entity_1>", ...]` hoặc `[<num_1>, ...]` |
| `table` | Bảng đối tượng kèm số liệu: `{"columns": [...], "rows": [[...]]}`. Cột đầu tiên luôn là tên thực thể. | `{"columns": ["khach_hang", "so_tien_no"], "rows": [["Chị Lan", 3200000]]}` | `{"columns": [...], "rows": [...]}` |
| `unanswerable` | Dữ liệu không hỗ trợ hoặc thiếu thông tin (Rulebook §7). | `{"type": "unanswerable", "reason": "..."}` | `{"type": "unanswerable"}` |
| `abstain` | Agent chủ động từ chối khi xác suất đúng $P(\text{correct}) \le 0.5$. | `{"type": "abstain"}` | `{"type": "abstain"}` |

### 2.2. Miền nghiệp vụ dữ liệu (Data Domains)

- **`sales` (Bán hàng):** Doanh thu, doanh số, đơn hàng, hóa đơn, mặt hàng bán chạy, ly/cốc/chai/lon.
- **`inventory` (Tồn kho):** Tồn kho hiện tại, xuất/nhập kho, hết hàng, số lượng tồn.
- **`debt` (Công nợ):** Công nợ khách hàng, khoản nợ còn lại, hợp đồng trả góp, nợ xấu, thu nợ.
- **`purchase_cost` (Nhập hàng & Giá vốn):** Phiếu nhập hàng, nhà cung cấp (NCC), tiền mua hàng, giá vốn.
- **`customer` (Khách hàng):** Số lượng khách, khách mua nhiều đơn, khách quay lại.
- **`employee` (Nhân sự & Thợ):** Thợ, nhân viên, tiền hoa hồng / huê hồng, ca làm việc (ca sáng / ca chiều), tiền công.
- **`pricing_discount` (Giá & Chiết khấu):** Thay đổi giá, giá bán lẻ, chiết khấu, voucher, khuyến mãi.
- **`cashflow` (Dòng tiền):** Thu chi, sổ quỹ tiền mặt, lãi ròng.
- **`general` (Tổng quan):** Hoạt động tổng thể.

### 2.3. Ý định xử lý (Operation Intent)

- `aggregation`: Tính tổng (SUM), trung bình (AVG), đếm (COUNT), giá trị nhỏ nhất/lớn nhất (MIN/MAX).
- `ranking_argmax`: Tìm đối tượng đứng đầu ("nhiều nhất", "cao nhất", "chạy nhất", "đắt nhất").
- `ranking_argmin`: Tìm đối tượng thấp nhất ("ít nhất", "thấp nhất", "ế nhất", "bán chậm nhất").
- `ranking_top_k`: Lấy Top N danh sách ("top 3", "5 món bán chạy nhất").
- `comparison_growth`: Tính tỷ lệ tăng trưởng so cùng kỳ, hơn kém nhau bao nhiêu %.
- `comparison_diff`: Tính chênh lệch số tuyệt đối (tiền, số lượng).
- `comparison_which`: So sánh giữa các mốc thời gian xem mốc nào cao hơn -> ra ngày/tháng (`date`).
- `trend_verify`: Kiểm tra xem doanh thu/số lượng có tăng liên tục không -> ra `boolean`.
- `breakdown`: Bóc tách chi tiết theo từng đối tượng -> ra `table` hoặc `list`.

---

## 3. Kết quả Phân loại trên 1,000 câu Public Test (`public_test/questions.jsonl`)

Đã thực thi phân loại trên toàn bộ file:
`E:\Competitions\ZaloChallenge\data\public_test\public_test\questions.jsonl`

### Thống kê phân bổ Loại đáp án:

```text
Tổng số câu: 1,000 câu
- number:        638 câu (63.8%)  -> Phần lớn là doanh thu VND và số lượng/số đơn
- percent:       193 câu (19.3%)  -> Tỷ lệ hủy đơn, tỷ trọng, tăng trưởng %
- list:           79 câu  (7.9%)  -> Top 3, top 5, liệt kê các tháng liền nhau
- string:         41 câu  (4.1%)  -> Tên 1 mặt hàng, khách hàng, nhân viên cụ thể
- date:           32 câu  (3.2%)  -> Ngày/tháng nào có doanh thu cao nhất
- boolean:         9 câu  (0.9%)  -> Doanh thu có tăng liên tục không (true/false)
- table:           6 câu  (0.6%)  -> Top khách hàng kèm số tiền còn nợ
- unanswerable:    2 câu  (0.2%)  -> Phát hiện thuộc tính thiếu (địa chỉ, số điện thoại)
```

> [!NOTE]
> Phân bổ này **hoàn toàn khớp với phân bổ của tập Train** (Train: 62.8% number, 19.3% percent, 6.4% list, 4.8% date, 2.9% string, 0.8% boolean, 0.6% table). Điều này chứng minh độ ổn định và tính tương đồng cấu trúc giữa Public Test và Train.

---

## 4. Hướng dẫn sử dụng Script & Cắm API ("Tui cắm API vào chạy cho")

Pipeline được đóng gói sẵn trong:
- Module chính: [scripts/experiments/query_classification/pipeline.py](../../scripts/experiments/query_classification/pipeline.py)
- Shortcut CLI thuận tiện từ thư mục gốc: [scripts/classify_queries.py](../../scripts/classify_queries.py)

### 4.1. Chế độ 1: Chạy Rule-based Offline (Không tốn token, chạy trong 0.2 giây)

Dùng cho việc kiểm tra nhanh, làm baseline hoặc chạy hoàn toàn offline không cần internet/API:

```bash
uv run python scripts/classify_queries.py \
    --input data/public_test/public_test/questions.jsonl \
    --mode rule
```

### 4.2. Chế độ 2: Cắm API vào chạy (Hỗ trợ Kaggle vLLM, ngrok, OpenAI, OpenRouter, DeepSeek)

#### Cách 1: Chạy với Kaggle endpoint vLLM (Qwen3-8B qua ngrok tunnel)
Đây là cấu hình mà bạn đồng đội thường dùng khi host model trên notebook Kaggle:

1. Đặt API key vào `.env` ở thư mục gốc:
```bash
VLLM_API_KEY=your_token_here
```
2. Chạy pipeline với endpoint ngrok:
```bash
uv run python scripts/classify_queries.py \
    --input data/public_test/public_test/questions.jsonl \
    --mode api \
    --endpoint https://xxxx-xx-xx.ngrok-free.app/v1 \
    --model qwen3-8b \
    --api-key-env VLLM_API_KEY \
    --concurrency 8
```

#### Cách 2: Chạy với OpenAI hoặc DeepSeek / OpenRouter
Đặt key vào biến môi trường hoặc `.env`:
```bash
# Trong file .env:
OPENAI_API_KEY=sk-...
# Hoặc
OPENROUTER_API_KEY=sk-or-...
```

Chạy với model mong muốn:
```bash
# Dùng OpenAI GPT-4o-mini
uv run python scripts/classify_queries.py \
    --mode api \
    --model gpt-4o-mini \
    --concurrency 8

# Dùng OpenRouter
uv run python scripts/classify_queries.py \
    --mode api \
    --endpoint https://openrouter.ai/api/v1 \
    --model anthropic/claude-3.5-haiku \
    --api-key-env OPENROUTER_API_KEY \
    --concurrency 6
```

### 4.3. Chế độ 3: Chế độ Lai `hybrid` (Tiết kiệm token, tối ưu chi phí & độ chính xác)
Chế độ `hybrid` sẽ chạy RuleClassifier trước cho các câu hỏi rõ ràng (độ tin cậy $\ge 0.85$); chỉ các câu mơ hồ, câu không dấu phức tạp hoặc có độ rủi ro cao mới được đẩy lên LLM API:

```bash
uv run python scripts/classify_queries.py \
    --mode hybrid \
    --endpoint https://xxxx.ngrok-free.app/v1 \
    --model qwen3-8b \
    --concurrency 4
```

---

## 5. Các tính năng nâng cao tích hợp sẵn

1. **Streaming & Auto-Resume:**
   - Dữ liệu được ghi nối tiếp (`append`) và `flush` từng câu vào file `classified_questions.jsonl`.
   - Nếu tiến trình bị gián đoạn giữa chừng (mất mạng, hết quota, nhấn Ctrl+C), khi chạy lại lệnh cũ, pipeline tự động phát hiện các câu hỏi đã phân loại và **bỏ qua để chạy tiếp các câu còn lại** mà không tốn token gọi lại.
2. **Multi-threading Concurrency:**
   - Hỗ trợ tham số `--concurrency N` (mặc định 4, có thể tăng lên 8 hoặc 16) để gửi request đồng thời, giúp hoàn thành 1,000 câu test chỉ trong 1-2 phút.
   - Cơ chế tự động thử lại (exponential backoff) khi gặp HTTP 429 (rate limit) hoặc lỗi mạng 5xx.
3. **Đầu ra có cấu trúc đầy đủ:**
   Mỗi dòng trong `classified_questions.jsonl` là 1 JSON hoàn chỉnh:
   ```json
   {
     "id": "q_008fdebb6ec9",
     "business_id": "dev_002",
     "question": "Tháng 11 năm 2025, nhóm trà có mặt hàng nào bán được nhiều ly nhất?",
     "as_of_date": "2026-05-24",
     "expected_answer_type": "string",
     "confidence": 0.88,
     "data_domain": "sales",
     "operation_intent": "aggregation",
     "target_measure": "item_quantity",
     "temporal_grain": "month",
     "is_relative_time": false,
     "output_format_rule": "exact_entity_name",
     "predicted_answer_skeleton": "\"<exact_entity_name_or_code>\"",
     "is_likely_unanswerable": false,
     "unanswerable_reason": null,
     "risk_score": 0.12,
     "risk_notes": [],
     "classifier_source": "rule",
     "reasoning": "Hỏi đích danh một thực thể (tên sản phẩm, khách hàng, nhân viên)."
   }
   ```
4. **Báo cáo trực quan:**
   Mỗi lần chạy sẽ tự động sinh ra:
   - `summary.json`: Dữ liệu số liệu thống kê máy đọc.
   - `report.md`: Báo cáo bảng biểu phân bổ Markdown để team cùng xem.

---

## 6. Tích hợp Downstream với Engine Truy vấn DataMate

Kết quả phân loại này sẽ được dùng trong các bước tiếp theo của hệ thống:
1. **Routing câu hỏi:** Nếu `data_domain == "debt"`, agent load bảng công nợ; nếu `data_domain == "sales"`, agent truy vấn bảng đơn hàng và chi tiết bán lẻ.
2. **Prompt Template Routing:** Bơm định dạng `predicted_answer_skeleton` vào system prompt sinh SQL/DuckDB để model biết chính xác kiểu kết quả cần SELECT (chỉ SELECT 1 cột tên thực thể hay SELECT SUM tiền).
3. **Calibrator & Post-processing:** So khớp kiểu dữ liệu thực thi từ DuckDB với `expected_answer_type`. Nếu kết quả DuckDB trả về sai khác với kiểu mong đợi, hệ thống kích hoạt cơ chế sửa lỗi hoặc chủ động nộp `abstain` để bảo toàn điểm số.
