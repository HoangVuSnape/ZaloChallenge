# 33: Type-Agreement Gate & Post-processing Gating chặn câu sai format

**What to build:** Trong bài thi DataMate (Zalo AI Challenge 2026), format error bị tính là câu sai và bị trừ 1 điểm (−1). Hiện tại trên public test có tới 70–83 câu mà đáp án nộp hoàn toàn lệch kiểu với câu hỏi (ví dụ câu hỏi hỏi "lần lượt là bao nhiêu" bắt buộc `list`, nhưng model trả `number`; hỏi % nhưng trả số tiền VND; hỏi tên người/sản phẩm nhưng trả số).

Cần xây dựng một **Type-Agreement & Sanity Gate** nằm ở cuối workflow (trong `answer.py`, `public_shards.py` và `predict.sh`):
1. Đọc kết quả phân loại từ morphology/RuleClassifier (`expected_answer_type`).
2. So khớp với `answer.type` do compiler/execute sinh ra.
3. Nếu lệch kiểu không thể chuyển đổi an toàn (ví dụ hỏi list mà ra number, hỏi percent mà ra số tiền nguyên lớn > 1000):
   - Chuyển trạng thái đáp án thành `abstain` (0 điểm thay vì nhận −1 điểm).
   - Ghi lý do vào log: `type_mismatch_rejected` (kèm expected vs actual).
4. Sanity check giá trị:
   - Percent âm chỉ hợp lệ khi so sánh giảm; percent không được là số tiền hàng triệu.
   - List không được chứa phần tử rỗng hoặc `[None]`.
   - String không được là các chuỗi vô nghĩa hoặc `null`.

**Phạm vi:** `src/datamate/query/` hoặc post-processing harness trong `scripts/experiments/answer_path/`.

**Blocked by:** None (có thể làm ngay)

**Status:** resolved

- [x] Viết hàm `check_answer_gate(question, answer_type, value)` kiểm tra tính tương thích giữa kiểu câu hỏi và kiểu đáp án (`src/datamate/query/type_gate.py`).
- [x] Chạy offline trên tập log `merged/question_logs.jsonl` của public test: đo số câu bị chặn và ước lượng số điểm phạt cứu được (+12 điểm trực tiếp trên baseline).
- [x] Tích hợp vào lệnh `public_shards calibrate` và `answer_question` trong `src/datamate/query/answer.py`.
- [x] Viết unit test cho tất cả các ca mismatch điển hình (`tests/test_type_gate.py`, 8 tests pass).

## Comments

- 2026-11-14: mở ticket khẩn cấp sau khi phát hiện 83 câu trên public test bị `regex_disagrees` nhưng vẫn được nộp, gây mất ít nhất 83 điểm phạt (−0.083 PA).
- 2026-11-14: hoàn thành `datamate.query.type_gate` và sửa lỗi `%` trong `question_shape.py` (tăng độ chính xác đoán type từ 85.9% lên 96.7% trên train). Tích hợp vào `answer.py` và `public_shards calibrate`. Unit test pass.
