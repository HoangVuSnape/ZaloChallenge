# 45: Code Gate chặn câu hỏi chứa thuộc tính shop không có (Safe Abstain)

**Type:** task
**Status:** resolved
**Blocked by:** —
**Effort:** S

## Vì sao

Trong 104 câu sai trên Kaggle 8B (và 14 câu sai trong nhóm 70 câu `unanswerable` ở tập train), mô hình 8B thường bỏ qua các điều kiện ràng buộc về thuộc tính mà shop không có dữ liệu (lãi gộp, lợi nhuận, giá vốn, giá nhập, giới tính nam/nữ, lý do hủy đơn, nhóm khách thân thiết). Do không tự giác điền trường `unmapped`, mô hình vẫn trả về một con số tổng (ví dụ doanh thu toàn bộ), dẫn đến bị phạt −1 điểm.

Thay vì dựa hoàn toàn vào LLM, một Code Gate tất định đối chiếu từ khóa câu hỏi với danh sách thuộc tính có sẵn của shop (`available_measures`, `available_dimensions`) sẽ phát hiện ngay sự vắng mặt này và chủ động chuyển sang **abstain** (0 điểm, bảo toàn điểm số).

## Cần làm

- [x] Trong `src/datamate/query/type_gate.py`, bổ sung kiểm tra thuộc tính thiếu:
  - Nếu câu hỏi chứa từ khóa liên quan đến giá vốn/lãi gộp (`lãi gộp`, `lợi nhuận`, `giá vốn`, `tiền vốn`) mà `available_measures` không có measure tương ứng $\rightarrow$ `keep=False`, `reason="shop_lacks_cost_profit_measure"`.
  - Nếu câu hỏi chứa từ khóa giới tính (`khách nam`, `khách nữ`, `giới tính`) mà `available_dimensions` không có $\rightarrow$ `keep=False`, `reason="shop_lacks_gender_dimension"`.
  - Nếu câu hỏi chứa từ khóa lý do hủy (`lý do`, `vì giao trễ`) mà không có cột lý do $\rightarrow$ `keep=False`, `reason="shop_lacks_cancel_reason_dimension"`.
  - Nếu câu hỏi chứa từ khóa nhóm khách (`nhóm thân thiết`, `nhóm khách`) mà không có dimension nhóm khách $\rightarrow$ `keep=False`, `reason="shop_lacks_customer_group_dimension"`.
- [x] Tích hợp vào `check_answer_gate`.
- [x] Viết unit test trong `tests/test_type_gate.py` (toàn bộ 17 test đều pass).

## Comments

- 2026-11-15: Đã hoàn thiện và vượt qua toàn bộ unit test.
