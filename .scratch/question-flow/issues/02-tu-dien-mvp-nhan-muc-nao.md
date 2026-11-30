# 02: Từ điển MVP nhận mục nào, theo luật gì

Type: grilling
Status: resolved
Blocked by: 01

## Question

Từ điển MVP nhận những mục nào, theo luật gì? Cụ thể:

- Ngưỡng để coi một token là "một nghĩa" (số lần tối thiểu, số business, tỉ lệ dạng chuẩn chiếm ưu thế).
- Xử lý các token nhạy cảm đã biết: `k` (không / nghìn), `tr` (triệu / trước), `dt` (doanh thu / điện thoại), `sp`, `kh`, `ck`, `đ`.
- Biểu thức số (`50k`, `1tr2`) để nguyên cho runtime hay chuẩn hoá ở đây.
- File từ điển nằm đâu trong package, định dạng, ghi nguồn và trạng thái review của từng mục ra sao; ai duyệt (driver) trước khi ship.

## Answer

Chốt với driver (2026-11-14): nhận một token khi gặp ≥ 3 lần, ở ≥ 2 cửa hàng, ≥ 90% số lần cùng một dạng chuẩn, và token không chứa chữ số. Từ nhiều nghĩa (`k`, `tr`, `dt`…) và biểu thức số (`50k`, `1tr2`) để nguyên cho LLM và runtime. Driver duyệt danh sách trước khi ship; file từ điển commit trong package, mỗi dòng ghi nguồn và trạng thái duyệt. Triển khai: [09](09-package-va-ap-dung-tu-dien.md), [10](10-dao-ung-vien-tu-dien.md), [11](11-duyet-tu-dien.md).
