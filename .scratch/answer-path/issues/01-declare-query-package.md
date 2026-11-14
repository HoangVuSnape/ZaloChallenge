# 01: Khai báo gói `query/` và sửa ranh giới import

**What to build:** Chuẩn bị repo cho code của đường trả lời (ADR 0004):

- Khai báo gói `query`, cho phép import `contracts, core, storage, semantic`.
- `linking` phụ thuộc `semantic` thay cho `business_data`.
- Doc cấu trúc team mô tả hai gói này.
- Doc 04 §3 ghi chú rằng phần này đã bị ADR 0004 thay thế.

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] Test ranh giới import chấp nhận `query` với đúng tập phụ thuộc ở trên, và vẫn fail khi có gói lạ hoặc import mạng.
- [x] Doc cấu trúc team và test ranh giới khớp nhau, sửa trong cùng một commit.
- [x] Doc 04 §3.1–§3.2 có callout trỏ tới ADR 0004; nội dung cũ giữ nguyên.
- [x] Test ranh giới và test layout bài nộp xanh (theo thoả thuận chỉ chạy test hẹp; thay đổi không đụng code gói nào).

## Answer

- `query` được khai báo trong `ALLOWED` và doc cấu trúc, phụ thuộc `contracts, core, storage, semantic`. Chưa tạo thư mục, vì doc cấm gói rỗng giữ chỗ; ticket 02 tạo cùng với code đầu tiên.
- Gói `linking` chưa có code, nên chỉ đổi khai báo phụ thuộc sang `semantic`.
- Doc 04 có callout WARNING ngay trước §3.1, trỏ tới ADR 0004. Nội dung cũ giữ nguyên từng byte.
