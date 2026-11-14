# 36: Tinh chỉnh Calibrator với tín hiệu Gate và tính năng bảng dữ liệu

**What to build:** Calibrator trước đây (`calibrator.json`) có hệ số chặn intercept = +0.884, khiến gần như tất cả các câu (trừ `unanswerable`) đều có xác suất $P > 0.50$, để lọt nhiều câu trả lời sai (đặc biệt dev_012 thay thế doanh thu bằng số đơn, câu hỏi cảm tính, bảng corrupted None entity).

Đã thực hiện:
1. Nâng cấp `src/datamate/query/type_gate.py`:
   - Chặn câu hỏi cảm tính / chủ quan (`is_subjective_question`: nhiệt tình, chăm chỉ, thân thiện, khó tính nhất,... theo Rulebook §7).
   - Chặn bảng kết quả bị corrupted entity (cột thực thể toàn None / null).
   - Chặn tráo đổi measure (`measure_substitution`): Hỏi tiền/doanh thu nhưng shop không có cột doanh thu, hoặc LLM thay bằng measure đếm `so_don` ra số tiền < 10,000 VND hoặc % tỷ lệ doanh thu từ `so_don`.
   - Chặn thiếu chiều/bảng chuyên môn (`shop_lacks_employee_dimension`, `shop_lacks_debt_measure`).
2. Sửa lại `scripts/experiments/answer_path/fit_calibrator.py`:
   - Tính toán lại `regex_agrees` và `regex_disagrees` chuẩn xác dựa trên câu hỏi và `expected_answer_type`.
   - Regularize L2 = 0.5, intercept giảm từ +0.884 về +0.107, trọng số `regex_disagrees` âm mạnh (-0.211).
   - PA trên validation holdout tăng từ **0.4731 lên 0.5376** (+0.0645).
3. Đóng gói calibrator mới vào `src/datamate/resources/answer_path/calibrator.json`.
4. Chạy calibrate lại trên public test shards:
   - Loại bỏ tổng cộng **82 câu rủi ro sai** (chuyển sang 0 điểm thay vì ăn phạt -1 điểm).
   - Chi tiết: 54 `unanswerable`, 13 `number` sai lệch lớn/thay thế measure, 7 `string` cảm tính/mismatch, 4 `table` rỗng/corrupted, 3 `percent` dùng sai measure, 1 `list` rỗng/null.

**Status:** closed

- [x] Trích xuất các features mới từ run log mới.
- [x] Chạy `scripts/experiments/answer_path/fit_calibrator.py` với validation theo business holdout.
- [x] Kiểm tra PA trên holdout tăng lên so với baseline (+0.0645).
- [x] Đóng gói `calibrator.json` mới và chạy thử trên public test shards.
- [x] Viết unit tests kiểm tra toàn bộ các gate và invariants (`tests/test_type_gate.py`, `tests/test_packaged_calibrator.py`).

## Comments

- 2026-11-14: Hoàn thành Ticket 36. Toàn bộ các câu lỗi thảm họa (như dev_012 27 VNĐ, câu hỏi cảm tính Rulebook §7, bảng lỗi None) đã được Gate và Calibrator chủ động lọc sang `abstain` (0đ).
