# 07: Đơn không có mã (row_as_order)

Type: task
Status: ready-for-agent
Blocked by: —

**What to build:** Phép suy ra `row_as_order`: nguồn thoả grain `order_line` (có ngày, có tiền) nhưng không có `order_id` thì mỗi dòng dữ liệu là một đơn, với mã tổng hợp tạo từ provenance và được đánh dấu là tổng hợp.

- [ ] Khai báo trong `gold.yaml` và cài trong `gold.DERIVATIONS` / `gold_builder`.
- [ ] Đánh dấu mã tổng hợp để câu hỏi cần mã đơn thật abstain.
- [ ] Test tổng hợp kiểu sổ sửa xe chia sheet theo tháng; dev_012 có `gold_order` khi chạy audit (không dùng file public làm fixture).
