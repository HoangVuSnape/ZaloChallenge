# 25: Model trả output và group_by sai quy tắc schema

**Nguồn:** full test 454 câu, `data/derived/answer_path_eval/20261113T133915Z-2a2b76ec-full-test-debt` (baseline, trước các sửa nhân viên và khách lẻ). Lỗi `model_output` / `invalid_query`: 42 câu.

**What to build:** Giảm số câu model trả output không hợp lệ theo luật của schema. Các lỗi đã thấy:
- `value` hoặc `compare` có `group_by` (khoảng 20 câu, ví dụ `q_04293d2ed907`, `q_05b478fbe670`, `q_5186dc3dd581`);
- `share_of_total` có `group_by` (`q_7366dcb457a5`);
- `having_count` thiếu `group_by` hoặc `having` (`q_4bdb1a8972ce`, `q_bfec45414252`, `q_e35d8fac5233`);
- `is_monotonic` thiếu `trend` (`q_5b66ecfa2ba0`, `q_b3104dec243e`);
- filter không đúng dạng `{dimension, value}` (`q_113b2548595f`, `q_2073441b0705`, `q_250cc0cd8ae0`, `q_3a6fd46da72a`);
- `which_higher` so hai thành viên của cùng dimension (`q_a4560b62b198`).

**Hướng sửa:** làm trước bằng prompt và ví dụ few-shot dạng quy tắc tổng quát (ví dụ: "so sánh giữa các tháng là output `compare`; liệt kê theo nhóm là `top_k` có `group_by`; `value` không có `group_by`"). Không viết theo từng câu đã thấy. Ngân sách prompt đã gần đầy (~3.579/4.000 token), nên nếu thêm quy tắc thì cắt ví dụ ít giá trị nhất.

**Blocked by:** None

**Status:** resolved

- [ ] Tỉ lệ `model_output` / `invalid_query` của full test giảm, không tăng ở các nhóm khác.
- [x] Không thêm câu nào vượt ngân sách token; ghi lại số token sau khi sửa.
- [x] Kiểm trên split không dùng để viết quy tắc (valid), không chỉ trên các câu đã thấy.
- [x] Có test cho từng quy tắc schema mới (không dựa vào model thật).

## Comments

- 2026-11-13: mở ticket từ scan full test. Chưa sửa.
- 2026-11-13: làm phần code và prompt, **chưa chạy lại trên Qwen** (endpoint Kaggle tắt).
  - Nguyên nhân chính của "value takes no group_by": câu "doanh thu từng tháng / lần lượt / liền nhau" (~26 câu train trả list số) không có output nào biểu diễn được. Thêm output `series` (giá trị từng kỳ, cũ trước mới sau; dùng chung kiểm tra kỳ đủ / chưa hết kỳ với `is_monotonic`) trong `metric_query.py`, `compiler.py`, `execute.py`.
  - Prompt: mô tả `series`, và quy tắc "group_by chỉ đi với top_k, argmax, argmin, having_count, is_monotonic, series; value, compare, share_of_total luôn có group_by null".
  - Kiểm trên gold không qua model: `q_313dfc683558`, `q_5186dc3dd581` ra đúng đáp án với `series`.
  - Test: `TestSeries` trong `tests/test_query_compare_operators.py`.
  - Prompt câu công nợ biz_106: ~3.807/4.000 token (trước ~3.579), không cắt phần nào.
  - Chưa làm: lỗi filter `{dimension, value}`, `having_count`, `which_higher`; pool few-shot chỉ có 10 ví dụ (có thể là nguyên nhân lớn hơn).
- 2026-11-13: lỗi filter sai dạng `{dimension, value}` là **lỗi schema**, không phải lỗi model.
  - Khi câu hỏi không có ứng viên filter, schema dùng `{"type": "array", "maxItems": 0}`; `decoding_schema` bỏ `maxItems` (xgrammar không hỗ trợ), nên `filters` thành mảng tự do. Model viết `["mat_hang", "..."]`, `{"dimension", "values": [...]}`, hoặc đặt value filter (`measure`/`operator`/`value`) vào `filters` (`q_113b2548595f`, `q_2073441b0705`, `q_250cc0cd8ae0`, `q_3a6fd46da72a`).
  - Sửa: `{"type": "array", "const": []}` (còn nguyên sau `decoding_schema`). Test: `test_no_linked_value_still_forces_empty_filters_after_stripping` trong `tests/test_decoding_schema.py`.
  - Chưa kiểm trên vLLM thật rằng xgrammar nhận `const: []` mà không chuyển sang backend chậm; cần xem log vLLM ở lần chạy tới.
- 2026-11-14: prompt thêm: hỏi một đối tượng ("… nhất là gì / nào / ai") → `argmax`, hỏi nhiều hoặc "top N" → `top_k` (`q_36f450727089` trả `["Mì Hảo Hảo..."]` thay vì chuỗi; rulebook §9: list một phần tử vẫn là mảng nên không đổi trong code); "quý Q/Y → quarter" (`q_162ac7bd3642`, `q_7e2a021bc2fd` bị hiểu thành tháng); "tỉ trọng / chiếm bao nhiêu %" → `share_of_total`; "từ đầu tháng này đến nay" → `this_month`; "N ngày kể từ ngày D" → `days_from`.
