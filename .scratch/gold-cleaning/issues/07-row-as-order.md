# 07: Đơn không có mã (row_as_order)

Type: task
Status: resolved
Blocked by: —

**What to build:** Phép suy ra `row_as_order`: nguồn thoả grain `order_line` (có ngày, có tiền) nhưng không có `order_id` thì mỗi dòng dữ liệu là một đơn, với mã tổng hợp tạo từ provenance và được đánh dấu là tổng hợp.

- [x] Khai báo trong `gold.yaml` và cài trong `gold.DERIVATIONS` / `gold_builder`.
- [x] Đánh dấu mã tổng hợp để câu hỏi cần mã đơn thật abstain.
- [x] Test tổng hợp kiểu sổ sửa xe chia sheet theo tháng; dev_012 có `gold_order` khi chạy audit (không dùng file public làm fixture).

## Answer

**File đổi:** `src/datamate/resources/semantic/gold.yaml` (`order_id` suy ra bằng `row_as_order` khi có `order_date`; cột mới `order_id_synthetic` ở `gold_order` và `gold_order_line`), `src/datamate/semantic/gold.py` (đăng ký `row_as_order`), `src/datamate/semantic/binding.py` (bỏ thủ thuật luôn gán `order_id`; khi không có nguồn dòng hàng và không có header, nguồn có ngày + `order_total_payable`/`line_amount` mà không có mã đơn trở thành `header_source`, ghi note), `src/datamate/semantic/gold_builder.py` (khoá header tổng hợp `_hk` từ provenance, cờ `_syn`/`_hsyn`), `tests/test_row_as_order.py` (5 test tổng hợp kiểu sổ sửa xe chia sheet theo tháng + 1 test mã thật không bị đánh dấu), gold spec §3/§7, audit doc §10.

**Kết quả:**
- Bộ test đầy đủ: 164 test, OK.
- Audit train (`t07`): 340/340 qua gold và `cube_sales`; số đơn mọi SME giống hệt `t06_new`.
- Audit public (`t07`): chỉ dev_012 đổi. `NO_GOLD_ORDER` biến mất, có `gold_order` 6 078 đơn (bằng số dòng silver, không dòng nào bị gộp). Vì chưa có dòng hàng nên hiện cờ `NO_GOLD_LINES`, `AMOUNT_NULL>5%` (tiền ở `order_total_payable`, không ở `line_amount`), `STATUS_ALL_COMPLETED`. Đây là cờ của một SME trước đó không có bảng nào, không phải hồi quy ở SME khác.
- Invariant gate: "regressions vs baseline: none".

**Còn lại:** `cube_sales` chưa tính doanh thu cho dev_012 vì chỉ có tiền cả phiếu, không có `line_amount`; cần đưa `order_total_payable` vào luật doanh thu (ngoài ticket này). Mã tổng hợp vẫn có tiền tố `line-` (gate đang dựa vào tiền tố này); cờ `order_id_synthetic` là dấu hiệu chính thức. Metrics cần mã đơn thật chưa được nối với cờ này.
