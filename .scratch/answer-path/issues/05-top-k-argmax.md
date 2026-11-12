# 05: Top-k và argmax

**What to build:** Trả lời được các câu như "top 3 món bán chạy", "khách mua nhiều nhất", "ngày/tháng doanh thu cao nhất", dưới dạng `list`, `string` hoặc `date`. `answer_type` suy ra từ trường `output` của metric query.

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] Metric query hỗ trợ:
  - `group_by` theo một dimension hoặc theo hạt thời gian (ngày, tuần, tháng);
  - `output` nhận một trong `top_k | argmax | argmin`;
  - tham số k.
- [ ] Kiểu đáp án theo từng trường hợp:
  - top-k với k>1 → `list`, giữ đúng thứ tự;
  - argmax theo entity → `string`, là tên nguyên văn;
  - argmax theo ngày/tháng → `date` dạng `YYYY-MM-DD` hoặc `YYYY-MM`.
- [ ] Thứ tự và cách phá hoà theo rulebook, có test cho trường hợp hoà.
- [ ] Mọi trường hợp trên có test qua `execute_metric_query` trên gold tổng hợp.
