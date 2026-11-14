# 25: Vòng bổ sung ngữ cảnh sau bỏ phiếu (context-gap loop)

**Đã làm (chưa commit, chờ team review):** sau `_vote`, `answer_question` hỏi lại model khi code xác định được model còn thiếu ngữ cảnh gì. Tối đa `--refine-rounds` lần (mặc định 2, `0` = tắt). Logic nằm ở `src/datamate/query/refine.py`; `answer.py` dùng lại `_run`, `_generate`, `build_context` và kiểm tra tên mơ hồ có sẵn, không có bước kiểm thứ hai.

**Chỗ thiếu do code xác định, không hỏi model:**

| Lý do sau bỏ phiếu | Thêm gì | Khi nào dừng |
|---|---|---|
| `entity_not_linked` | Chạy lại linking trên chính câu hỏi, ngưỡng 0,55, chỉ cho dimension bị lọt | Không tìm thấy tên nào, hoặc có tên cạnh tranh trên cùng đoạn (xuống tới 0,55 − margin) |
| `invalid_query`, `invalid_time_label`, `measure_unavailable`, `filter_unreachable` | Thông báo lỗi của validator/executor + JSON cũ, đặt ngay trước câu hỏi | Gặp lại đúng lỗi cũ |
| Đáp án chạy được nhưng sai kiểu so với câu hỏi (`question_shape`) | Kiểu cần + JSON cũ | Lần sau vẫn sai kiểu thì giữ đáp án đầu |
| Mọi lý do khác (mơ hồ, quy tắc lạ, rỗng, thiếu dữ liệu, model/SQL lỗi) | Không hỏi lại | Ngay |

**Bảo vệ điểm:**
- Không bao giờ thêm tên mà câu hỏi không nhắc tới.
- Runtime tắt vòng này khi còn dưới `2 × reserve_s`.
- `signals.refine_rounds` cho bộ chấm tin cậy biết đáp án đến từ vòng bổ sung.
- `log.refine` ghi từng vòng: chỗ thiếu, đã thêm gì, kết quả.

**Còn phải làm:**
- [ ] Chạy `eval_train` với `--refine-rounds 0` và `2` trên cùng split. So điểm, số câu bỏ trống, số câu sai, giây/câu. Chỉ giữ mặc định 2 nếu điểm tăng thật, không chỉ số câu trả lời tăng.
- [ ] Đo riêng từng loại chỗ thiếu: lấy `log.refine[*].gap` × đúng/sai. Loại nào làm tăng số câu sai thì bỏ khỏi `FEEDBACK_KINDS`.
- [ ] Chọn `relaxed_min_score` trên train, không chọn trên test.
- [ ] Fit lại calibrator có feature `refine_rounds` (ticket 13).

**Test:** `tests/test_query_refine.py` (9 test). Toàn bộ suite: 309 test, 3 lỗi có sẵn từ trước, không liên quan (`test_data_quality_suite` ×2, `test_e2e_requirements` biz_103), đã kiểm bằng cách tạm bỏ thay đổi ra.
