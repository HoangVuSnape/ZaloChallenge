# 15: Đo offline từ điển và guard

**Blocked by:** 11, 12

**Status:** ready-for-agent

**What to build:**

Script dev đo trên 3.000 câu train, dùng `normalized_question` tham chiếu làm thay cho output LLM (chưa có GPU).

- [ ] Tỉ lệ câu bị từ điển sửa; số lần từ điển làm hỏng token có chữ số hoặc tên (phải là 0).
- [ ] Tỉ lệ bản tham chiếu bị guard bỏ, theo từng lý do; xem tay 20 câu bị bỏ để biết guard quá chặt hay bắt đúng.
- [ ] Báo cáo số liệu gộp dưới `docs/04_experiments/`; chỉnh guard nếu có lý do bỏ sai hàng loạt, ghi lại thay đổi.
