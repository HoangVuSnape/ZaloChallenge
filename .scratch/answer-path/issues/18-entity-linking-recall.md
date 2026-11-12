# 18: Recall entity linking với cách viết mượn, viết tắt và biến thể tên

**What to build:** Entity linking là trần cứng của đường trả lời: `enum` của filter chỉ chứa ứng viên đã link được, nên link trượt thì model không cứu được và câu abstain. Tăng recall cho các cách viết mà câu hỏi thật dùng, và giảm chọn nhầm giữa các tên gần giống nhau.

**Blocked by:** None

**Status:** ready-for-agent

- [ ] Đo trên train: tỉ lệ câu có tên hàng/khách trong câu hỏi mà không có ứng viên đúng trong top-k (dùng câu có đáp án `string`/`list` là tên, hoặc nhãn ticket 09 khi có).
- [ ] Cách viết mượn và viết tắt: "cafe"/"cf" ↔ "cà phê", "sp", "nc"… Luật sinh biến thể tất định, áp cho mọi shop; không có từ điển alias viết tay theo shop (ADR 0004 §4).
- [ ] Tên gần giống nhau ("Trà" / "Trà (L)", "Panadol" / "Panadol Extra"): ngưỡng mơ hồ đo trên train; ứng viên mơ hồ thì abstain, không đoán.
- [ ] Test tổng hợp cho từng loại biến thể; số câu train link đúng tăng, không câu nào tụt.

## Comments

- 2026-11-13: thấy khi chạy thử một câu qua toàn pipeline trên gold tổng hợp: "ca phe" link được "cà phê" (0.97), còn "cafe" không ra ứng viên nào, câu abstain.
