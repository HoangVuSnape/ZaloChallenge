# 05: Top-k và argmax

**What to build:** Trả lời được các câu như "top 3 món bán chạy", "khách mua nhiều nhất", "ngày/tháng doanh thu cao nhất", dưới dạng `list`, `string` hoặc `date`. `answer_type` suy ra từ trường `output` của metric query.

**Blocked by:** 02

**Status:** resolved

- [x] Metric query hỗ trợ:
  - `group_by` theo một dimension hoặc theo hạt thời gian (ngày, tuần, tháng);
  - `output` nhận một trong `top_k | argmax | argmin`;
  - tham số k.
- [x] Kiểu đáp án theo từng trường hợp:
  - top-k với k>1 → `list`, giữ đúng thứ tự;
  - argmax theo entity → `string`, là tên nguyên văn;
  - argmax theo ngày/tháng → `date` dạng `YYYY-MM-DD` hoặc `YYYY-MM`.
- [x] Thứ tự và cách phá hoà theo rulebook, có test cho trường hợp hoà.
- [x] Mọi trường hợp trên có test qua `execute_metric_query` trên gold tổng hợp.

## Answer

- Metric query có `group_by: {dimension} | {time_grain: day|week_mon|month}`, `output: value|top_k|argmax|argmin` và `k` (chỉ dùng khi `top_k`).
- Validator từ chối các kết hợp sai: `value` đi kèm group, top-k thiếu k, argmax có k, dimension hoặc hạt thời gian lạ.
- Kiểu đáp án: `top_k` cho ra `list` theo thứ tự; argmax/argmin theo entity cho ra `string` (tên nguyên văn); theo hạt thời gian cho ra `date` (`YYYY-MM-DD`, `YYYY-MM`, hoặc ngày thứ Hai của tuần). Dòng format §9 tương ứng được kiểm lúc chạy.
- Phá hoà theo §9: measure giảm dần, rồi mã tăng dần (`dimension.code`), không có mã thì theo tên. Group theo tuần kiểm luật "Tuần" (`thu hai`) của rulebook.
- Group theo dimension của master cube (nhóm hàng) đi qua `key`.
- Chưa làm: gộp khách "chỉ khác cách viết" và loại dòng "Phí phục vụ" khỏi xếp hạng. Cube chưa có cột `is_non_item`; nên mở ticket riêng khi cần.
- Test: `tests/test_query_entities_ranking.py::TestTopKAndArgmax`.
- Smoke trên train thật: 9/9 câu "top N món bán chạy / ngày doanh thu cao nhất / khách mua nhiều nhất tháng M/Y" khớp đáp án.
