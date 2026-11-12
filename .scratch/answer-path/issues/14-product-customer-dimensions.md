# 14: Dimension mới trên sản phẩm và khách hàng

**What to build:** Lọc và nhóm được theo các dimension: hoạt chất, size đồ uống, kê đơn hay không, nhóm khách, kênh bán, nhân viên, nhóm hàng. Nhóm câu này có khoảng 250 câu train.

**Blocked by:** 04; gold-cleaning 08 (`gold_product`, `gold_customer`, nằm ngoài effort này)

**Status:** claimed

- [x] Mỗi dimension trên được khai báo trong catalog, có mô tả tiếng Việt và alias, và đọc từ cột gold.
- [x] Entity index chứa thêm giá trị của các dimension này.
- [x] Mỗi dimension có test trên gold tổng hợp.
- [ ] Số câu train có nhãn khớp (ticket 09) tăng lên, không câu nào tụt.

## Comments

- 2026-11-12: code xong, **chưa test, chưa chạy lại nhãn**.
  - `metrics.yaml`: `nhom_khach`, `kenh_ban`, `nhan_vien`, `size_mon` (cube_sales); `hoat_chat`, `ke_don` (cube_products, nối qua mã/tên sản phẩm). Mỗi dimension có mô tả, alias và luật rulebook (đã kiểm tra mọi anchor khớp rulebook train).
  - `gold_cubes`: cột mới của `cube_sales` đọc từ `gold_order` (NULL khi bảng không có cột); nhóm khách lấy từ đơn, không có thì từ `gold_customer`; đơn khách lẻ/vãng lai không thuộc nhóm nào (§1). `size_mon` = tên kết thúc `(M)`/`(L)` (§6). `ke_don` = cờ kê đơn trong danh mục, còn lại là không kê đơn (§6).
  - Entity index tự có giá trị mới vì dựng từ `available_dimensions`.
  - Còn mở: test trên gold tổng hợp, chạy lại ticket 09 để đếm số câu khớp. Blocker gold-cleaning 08 vẫn áp cho chất lượng cột `gold_product`/`gold_customer`.
- 2026-11-13: tick khai báo catalog (test_semantic_metadata, test_gold_cubes qua) và entity index (dựng từ `available_dimensions`, không cần code riêng). Chưa có test riêng từng dimension trên gold tổng hợp, chưa chạy lại ticket 09: chưa tick.
- 2026-11-13 (sau): `tests/test_query_order_product_dimensions.py` có test cho cả 6 dimension trên gold tổng hợp, so với đáp án tính tay (nhóm khách lấy từ đơn hoặc danh sách khách, khách vãng lai không thuộc nhóm nhưng vẫn vào mẫu số; nhân viên theo doanh thu; size theo hậu tố (M)/(L) mọi kiểu chữ; hoạt chất đúng như ghi, thuốc phối hợp riêng; không cờ kê đơn = không kê đơn). Xếp hạng theo dimension có `labels` giờ trả nhãn ("Size L", "Thuốc kê đơn"). Tick mục test. Còn mở: chạy lại ticket 09 để đếm câu khớp (cần API).
