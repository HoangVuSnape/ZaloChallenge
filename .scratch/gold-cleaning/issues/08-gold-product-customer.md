# 08: gold_product và gold_customer

Type: task
Status: resolved
Blocked by: —

**What to build:** Binding và builder cho `gold_product`, `gold_customer` theo `gold.yaml`, rồi `cube_products`, `cube_customers` dựng trên gold để `so_san_pham`, `so_khach_hang`, `nhom_hang` hết abstain.

- [x] Grain `product`, `customer` trong binding; lấy từ bảng danh mục, hoặc suy từ dòng hàng / đơn khi không có danh mục.
- [x] `cube_products`, `cube_customers` trong `gold_cubes.py`, cột khớp `metrics.yaml`.
- [x] Test tổng hợp; train 340/340.

## Answer

**File đổi**
- `semantic/binding.py`: `GoldBinding.product_source` / `customer_source`. Nguồn chưa dùng làm dòng hàng, header hay bảng trả hàng mà thoả grain `product` / `customer` thì được chọn. Ưu tiên nguồn không đồng thời thoả grain cụ thể hơn (lịch sử giá, tồn kho…), rồi nguồn có mô tả trong README, nhiều khái niệm của bảng gold, nhiều dòng. Khi không có danh mục, `bound()` lấy khái niệm từ dòng hàng (`product_key`, `product_name`, `entity_name`) hoặc từ đơn (`customer_key`, `customer_name`, `customer_group`).
- `semantic/gold_builder.py`: `_master_sql` dựng `gold_product` và `gold_customer`, mỗi khoá một dòng, giữ giá trị gặp đầu tiên (theo thứ tự file, hoặc ngày đơn khi suy từ bán hàng). Khoá là mã thì giữ nguyên văn. Khoá lấy từ tên thì chỉ gộp các tên khác chữ hoa/thường và khoảng trắng; tên khác dấu hay khác chữ vẫn là hai (§3). Dựng được cả khi chỉ có danh mục, và khi có dòng hàng mà không có `gold_order`.
- `semantic/gold_cubes.py`: `build_master_cubes` tạo view `cube_products` (6 cột `metrics.yaml`) và `cube_customers` (2 cột).
- `resources/semantic/vocabulary.yaml`:
  - convention mới `walk_in_customer` (`khach le`, `khach vang lai`): không phải khách (§3);
  - `non_item_line` được dùng để bỏ phí phục vụ, voucher… khỏi `gold_product`;
  - grain `product` / `customer` nhận thêm `[mã, entity_name]`, vì bảng `san_pham` / `khach_hang` có cột "Tên" trần được bind thành `entity_name`. Nếu thiếu, danh mục thật bị bỏ qua.
- `semantic/metadata.py` nhận convention mới; `gold spec` §7.
- Test: `tests/test_gold_master.py` (7 test: suy từ bán hàng, bỏ dòng không phải hàng, gộp tên chỉ khác hoa/thường, hai mã trùng tên là hai khách, khách lẻ không phải khách, danh mục thắng dòng hàng, danh mục gọi tên bằng `entity_name`, danh mục đứng một mình); `test_gold_binding` cập nhật tập bảng.

**Kết quả**
- Audit train `t08b`: 340/340 qua gold và `cube_sales`. Mọi số đếm của từng SME giống `t08`; public giống `t07` (chỉ khác thời gian).
- `gold_product`: 29/30 SME train (thiếu biz_110: không có dòng hàng, không có danh mục), 12/14 public (thiếu dev_009, dev_012: không có tên hàng). `gold_customer`: 25/30 train, 13/14 public. Các SME còn thiếu là SME không ghi khách ở đâu cả.
- Danh mục hàng của shop được dùng ở 16 SME: biz_106, 108, 109, 111, 119, 120, 123, 127, 128, 129 và dev_003, 006, 007, 008, 010, 013. Danh sách khách được dùng ở 13 SME: các SME trên trừ dev_003/006/007/008, cộng biz_124. Các SME còn lại suy từ bán hàng.
- Bộ test đầy đủ: 176 test; chỉ `test_gold_binding.TestFlatExport.test_both_tables_available` hỏng vì kỳ vọng cũ (2 bảng), đã sửa và chạy lại: OK.

**Còn lại / ghi chú**
- Chưa có lớp metric đọc `cube_products`/`cube_customers` (không có consumer nào trong `src/`). "Hết abstain" ở đây nghĩa là cube và cột cần thiết đã có, còn việc tính `so_san_pham`/`so_khach_hang` sẽ làm khi có engine metric.
- biz_124 lấy sản phẩm từ bảng lịch sử giá (bảng duy nhất có cả mã và tên hàng), gộp theo mã nên không đếm trùng.
- "Chỉ khác cách viết" (§3) được hiểu hẹp: khác hoa/thường và khoảng trắng. Khác dấu được coi là khác chữ. Chưa có câu train nào kiểm điều này; nếu đáp án train cho thấy cần gộp cả dấu thì sửa ở `_master_sql`.
