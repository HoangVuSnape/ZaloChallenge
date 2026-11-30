# 18: Recall entity linking với cách viết mượn, viết tắt và biến thể tên

**What to build:** Entity linking là trần cứng của đường trả lời: `enum` của filter chỉ chứa ứng viên đã link được, nên link trượt thì model không cứu được và câu abstain. Tăng recall cho các cách viết mà câu hỏi thật dùng, và giảm chọn nhầm giữa các tên gần giống nhau.

**Blocked by:** None

**Status:** ready-for-agent

- [ ] Đo trên train: tỉ lệ câu có tên hàng/khách trong câu hỏi mà không có ứng viên đúng trong top-k (dùng câu có đáp án `string`/`list` là tên, hoặc nhãn ticket 09 khi có).
- [ ] Cách viết mượn và viết tắt: "cafe"/"cf" ↔ "cà phê", "sp", "nc"… Luật sinh biến thể tất định, áp cho mọi shop; không có từ điển alias viết tay theo shop (ADR 0004 §4).
- [ ] Tên gần giống nhau ("Trà" / "Trà (L)", "Panadol" / "Panadol Extra"): ngưỡng mơ hồ đo trên train; ứng viên mơ hồ thì abstain, không đoán.
- [ ] Test tổng hợp cho từng loại biến thể; số câu train link đúng tăng, không câu nào tụt.

## Comments

- 2026-11-14: tạm hoãn sau hạn 16/11; việc mở rộng recall từ mượn/teencode rất dễ tăng false-positive (khớp nhầm tên sản phẩm/khách), dẫn tới tính sai và bị trừ 1 điểm. Ngày 14/11 ưu tiên chặn các câu sai format (Ticket 33) và nạp few-shot (Ticket 34).

## Comments

- 2026-11-13: thấy khi chạy thử một câu qua toàn pipeline trên gold tổng hợp: "ca phe" link được "cà phê" (0.97), còn "cafe" không ra ứng viên nào, câu abstain.
- 2026-11-13: dương tính giả trên shop thật (biz_120, seed42/valid): câu "Tổng doanh thu trong ngày hôm nay là bao nhiêu?" cho ứng viên khách `Tô Ngân Thu` (0.76) và `Tống Hạnh Phương` (0.74), dù câu không nhắc khách nào. Schema cho phép filter theo hai giá trị này, nên model có thể lọc nhầm. Cần đo cả precision, không chỉ recall.
- 2026-11-13: abstain oan trên shop thật (biz_120, `q_164202c9de46`, đáp án 114): tên hàng có hai cách viết chỉ khác hoa thường, `COSTAR OMEGA 3 1000MG LỌ 100 VIÊN` và `Costar Omega 3 1000mg lọ 100 viên`, cả hai điểm 1.0, nên `ambiguous_entity`. Hai chuỗi chỉ khác cách viết thì là một mặt hàng (§3, như đã làm cho khách ở ticket 16): gộp chúng thành một ứng viên, và filter phải chạm mọi cách viết.
- 2026-11-13: **đã sửa phần "một mặt hàng nhiều cách viết"**. `cube_sales` có thêm `san_pham` (mã hàng khi shop có mã thật, nếu không thì khoá cách viết của tên) và `ten_san_pham_chuan` (cách viết dùng nhiều nhất); `mat_hang` dùng `member: san_pham`, nên filter theo một cách viết chạm mọi cách viết, và xếp hạng gộp chúng lại. Entity index nhớ member của từng giá trị và chỉ đưa một ứng viên mỗi member, nên không còn `ambiguous_entity` giữa hai cách viết. biz_120 `q_164202c9de46`: 39 + 75 = 114, khớp đáp án. Riêng biz_120 có 34 mã hàng nhiều cách viết, trước đây bị tách khi xếp hạng. Cùng cơ chế áp cho `khach_hang` (member đã có từ ticket 16). Các mục recall (cafe/cf…) vẫn mở.
- 2026-11-14: **đề xuất sửa dương tính giả** (xem `docs/research/07_paper_research.md` mục 10 (nhánh `tuan/preprocessing`), mục 9.3 hạng 3; ý từ CHESS và bộ tra giá trị của CodeS):
  - trước khi so khớp, che các cụm đã thuộc catalog (synonym của measure/dimension trong `metrics.yaml`) và cụm thời gian, nên "doanh thu" không còn chữ "thu" để khớp `Tô Ngân Thu`;
  - tầng thô yêu cầu ít nhất một token hiếm trong shop (IDF trên giá trị của shop), tầng tinh mới dùng `difflib`;
  - luật sinh biến thể viết tắt dùng chung mọi shop (cafe/cf ↔ cà phê), không từ điển theo shop.
  - Đo cả precision (ứng viên sai trên câu không nhắc entity) lẫn recall trên train; một ứng viên sai trong `enum` có thể thành −1.
