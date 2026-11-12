# 02: Tracer bullet — "doanh thu tháng M/YYYY" đi hết hai seam

**What to build:** Một câu hỏi về một measure đã có trong `metrics.yaml`, với mốc tháng tuyệt đối, đi hết đường trả lời. Đường trả lời gồm:

1. model giả trả metric query;
2. validator kiểm tra query;
3. compiler sinh SQL trên cube/gold và áp các predicate luật;
4. formatter trả `number` đúng rulebook;
5. một bản ghi log.

Ticket này dựng cả hai seam của spec: `execute_metric_query` và `answer_question`.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] Metric query tối thiểu gồm `reasoning`, `measure`, `time` (tháng, ngày hoặc khoảng tuyệt đối) và `output: value`. Validator từ chối measure lạ hoặc không khả dụng và `time` sai dạng, kèm lý do rõ ràng.
- [ ] Mọi measure hiện có (doanh thu, số đơn, số đơn huỷ, tỉ lệ huỷ, số lượng bán, giá trị trung bình đơn, lãi gộp) chạy qua `execute_metric_query` trên gold tổng hợp và cho đúng đáp án tính tay.
- [ ] Luật §1 (`counts_as_revenue`, `is_cancelled`) do compiler áp từ `metrics.yaml`, không viết cứng.
- [ ] Formatter: tiền là số nguyên VND; số khác làm tròn 2 chữ số; `percent` ghi theo đơn vị phần trăm. Tất cả theo rulebook đọc lúc chạy.
- [ ] `answer_question` với model giả trả đáp án có kiểu. Log có `id`, `answer`, `elapsed_ms`, `thinking` (= `reasoning`), metric query, SQL và output.
- [ ] Model được nối qua Protocol; test chạy không cần GPU và không cần mạng.
- [ ] Không rẽ nhánh theo business; test chung kiểm tra không có `biz_` vẫn xanh.
