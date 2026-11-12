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
- 2026-11-13: dương tính giả trên shop thật (biz_120, seed42/valid): câu "Tổng doanh thu trong ngày hôm nay là bao nhiêu?" cho ứng viên khách `Tô Ngân Thu` (0.76) và `Tống Hạnh Phương` (0.74), dù câu không nhắc khách nào. Schema cho phép filter theo hai giá trị này, nên model có thể lọc nhầm. Cần đo cả precision, không chỉ recall.
- 2026-11-13: abstain oan trên shop thật (biz_120, `q_164202c9de46`, đáp án 114): tên hàng có hai cách viết chỉ khác hoa thường, `COSTAR OMEGA 3 1000MG LỌ 100 VIÊN` và `Costar Omega 3 1000mg lọ 100 viên`, cả hai điểm 1.0, nên `ambiguous_entity`. Hai chuỗi chỉ khác cách viết thì là một mặt hàng (§3, như đã làm cho khách ở ticket 16): gộp chúng thành một ứng viên, và filter phải chạm mọi cách viết.
