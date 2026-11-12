# 01: Khai báo gói `query/` và sửa ranh giới import

**What to build:** Chuẩn bị repo cho code của đường trả lời (ADR 0004):

- Khai báo gói `query`, cho phép import `contracts, core, storage, semantic`.
- `linking` phụ thuộc `semantic` thay cho `business_data`.
- Doc cấu trúc team mô tả hai gói này.
- Doc 04 §3 ghi chú rằng phần này đã bị ADR 0004 thay thế.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] Test ranh giới import chấp nhận `query` với đúng tập phụ thuộc ở trên, và vẫn fail khi có gói lạ hoặc import mạng.
- [ ] Doc cấu trúc team và test ranh giới khớp nhau, sửa trong cùng một commit.
- [ ] Doc 04 §3.1–§3.2 có callout trỏ tới ADR 0004; nội dung cũ giữ nguyên.
- [ ] Toàn bộ test suite xanh.
