# 20: IR cho câu nhiều số, measure ghép và phép trên tập hợp

**What to build:** Metric query hiện chỉ có một measure. Các dạng câu sau chưa diễn đạt được và đang abstain dù gold đủ dữ liệu:

- hai số trong một câu, trả `list`: "nợ thêm bao nhiêu **và** trả được bao nhiêu", "doanh thu COD **và** tại quầy lần lượt là";
- measure ghép: lãi ròng = lãi gộp − chi phí (§5), nhập trừ bán (§5);
- phép trên tập hợp: mặt hàng ế = đã từng bán trước kỳ nhưng trong kỳ không bán (§5).

Mỗi dạng là một toán tử có tên trong catalog/compiler (ADR 0004), không để LLM viết SQL.

**Blocked by:** None

**Status:** needs-triage

- [ ] Đếm số câu train theo từng dạng (khi có nhãn ticket 09, dùng danh sách câu bị cờ `catalog_missing`); làm dạng nhiều câu nhất trước.
- [ ] Mỗi toán tử: schema, validator, compiler, test trên gold tổng hợp so với đáp án tính tay.
- [ ] Số câu train có nhãn khớp tăng, không câu nào tụt.

## Comments

- 2026-11-13: ghi lại từ buổi rà hạn chế. Ví dụ câu train: "khách … ghi nợ thêm bao nhiêu và trả nợ được bao nhiêu", "doanh thu các đơn bán qua điện thoại và doanh thu các đơn bán tại quầy lần lượt là bao nhiêu".
- 2026-11-14: tạm hoãn; các câu hỏi nhiều số và phép bù trừ phức tạp chỉ chiếm < 2% tập câu hỏi, trong khi chi phí sửa compiler rất lớn. Ưu tiên tối ưu 98% câu cơ bản và trung bình để kéo PA lên trước.
