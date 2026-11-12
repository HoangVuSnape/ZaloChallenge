# 02: Tracer bullet — "doanh thu tháng M/YYYY" đi hết hai seam

**What to build:** Một câu hỏi về một measure đã có trong `metrics.yaml`, với mốc tháng tuyệt đối, đi hết đường trả lời. Đường trả lời gồm:

1. model giả trả metric query;
2. validator kiểm tra query;
3. compiler sinh SQL trên cube/gold và áp các predicate luật;
4. formatter trả `number` đúng rulebook;
5. một bản ghi log.

Ticket này dựng cả hai seam của spec: `execute_metric_query` và `answer_question`.

**Blocked by:** 01

**Status:** resolved

- [x] Metric query tối thiểu gồm `reasoning`, `measure`, `time` (tháng, ngày hoặc khoảng tuyệt đối) và `output: value`. Validator từ chối measure lạ hoặc không khả dụng và `time` sai dạng, kèm lý do rõ ràng.
- [x] Mọi measure hiện có (doanh thu, số đơn, số đơn huỷ, tỉ lệ huỷ, số lượng bán, giá trị trung bình đơn, lãi gộp) chạy qua `execute_metric_query` trên gold tổng hợp và cho đúng đáp án tính tay.
- [x] Luật §1 (`counts_as_revenue`, `is_cancelled`) do compiler áp từ `metrics.yaml`, không viết cứng.
- [x] Formatter: tiền là số nguyên VND; số khác làm tròn 2 chữ số; `percent` ghi theo đơn vị phần trăm. Tất cả theo rulebook đọc lúc chạy.
- [x] `answer_question` với model giả trả đáp án có kiểu. Log có `id`, `answer`, `elapsed_ms`, `thinking` (= `reasoning`), metric query, SQL và output.
- [x] Model được nối qua Protocol; test chạy không cần GPU và không cần mạng.
- [x] Không rẽ nhánh theo business; test chung kiểm tra không có `biz_` vẫn xanh.

## Answer

- Gói `src/datamate/query/` có hai seam: `execute_metric_query` (tất định) và `answer_question` (model qua Protocol `ConstrainedModel.generate(prompt, schema) -> str`).
- Dạng metric query tối thiểu đã chốt: `{reasoning, measure, time, output}`, trong đó `time` là object `{kind, ...}` (`day`, `month`, `quarter`, `year`, `range` và các kind tương đối của ticket 03), `output` hiện chỉ có `value`. JSON schema sinh theo câu, enum `measure` chỉ chứa measure khả dụng.
- Measure khả dụng khi cube tồn tại và một bộ `requires`/`fallback_requires` được phủ bởi cột gold có trong availability.
- Compiler đọc `filters`, `numerator` và `denominator` từ `metrics.yaml`, thay `:as_of_date`. Luật đổi (`rule_changed`/`rule_missing`) của measure, predicate hoặc dòng format §9 dẫn tới hard abstain.
- SUM/COUNT trên kỳ có data nhưng không có dòng nào cho ra 0; ratio có mẫu số rỗng cho ra lỗi `empty`.
- Log gồm `id`, `answer`, `elapsed_ms`, `thinking` (= `reasoning`), `metric_query`, `code` (SQL), `output`, `time_range`, `reason`, `model_output`.
- Test: `tests/test_query_metric_path.py`, rulebook tổng hợp ở `tests/fixtures/rulebook_synthetic.md`.
- Smoke trên train thật (script dev, không commit): 21/21 câu "doanh thu / số đơn / tỉ lệ huỷ tháng M/YYYY" khớp `answers.jsonl`.
