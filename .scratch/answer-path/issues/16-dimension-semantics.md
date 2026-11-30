# 16: Ngữ nghĩa dimension khách, mặt hàng, nhóm hàng theo §3

**What to build:** Sửa ba lỗi ngữ nghĩa dimension mà smoke train của ticket 06/07 phát hiện. Cả ba ảnh hưởng `having_count`, top-k / argmax (ticket 05) và share nhóm hàng.

**Blocked by:** 07

**Status:** resolved

- [x] Định danh khách (§3 "Xác định khách"): shop có mã khách thì mỗi mã là một khách, đơn không mã (khách lẻ) không đếm, không xếp hạng. Shop không có mã thì gộp các tên chỉ khác cách viết; đơn khách lẻ không tính. Nhãn trả lời vẫn là tên khách.
- [x] Dòng "Phí phục vụ" không phải mặt hàng (§3 "Mặt hàng"): bỏ khỏi dimension `mat_hang` khi xếp hạng hoặc đếm, vẫn tính vào doanh thu và mẫu số tỉ trọng.
- [x] Nhóm hàng khi dòng bán thiếu mã sản phẩm: nối dòng bán với danh mục hàng theo tên, để filter `nhom_hang` chạm được dòng bán thay vì abstain `filter_unreachable`.
- [x] Luật nằm trong `metrics.yaml` (predicate có `rule` trỏ về rulebook), không rẽ nhánh theo `business_id`.
- [x] Test trên gold tổng hợp, so với đáp án tính tay.
- [x] Smoke train: câu having-count theo khách, theo sản phẩm và share nhóm hàng tăng, không câu nào tụt.

## Answer

- **Khách** (`khach_hang`): `cube_sales` có thêm `ma_khach_hang`, `khach_hang` (định danh) và `ten_khach_hang_chuan` (nhãn), dựng trong `gold_cubes.customer_sql`.
  - Shop có mã (có ít nhất một `customer_key`): định danh là mã; đơn không mã là NULL, không đếm, không xếp hạng.
  - Shop không mã: định danh là tên đã fold (`vn_sql.fold_sql`: bỏ hoa thường, dấu, khoảng trắng, dấu câu). Train xác nhận: biz_124 tháng 2/2026 ra đúng 145/378 = 38.36 %; chỉ lowercase thì sai.
  - Khách lẻ: predicate `is_walk_in` trong `metrics.yaml` ("Khách lẻ", "lẻ", "KL", "khách vãng lai"), áp qua `exclude` của dimension.
  - Nhãn trả lời: cách viết xuất hiện ở nhiều đơn nhất của khách, hoà thì lấy nhỏ nhất. Không dùng `MIN(tên)`, vì nó chọn bản không dấu ("Ta Ngoc Hoang"), mà phép so đáp án giữ dấu.
  - Filter theo một cách viết thì chạm mọi dòng của cùng khách.
- **Phí phục vụ**: predicate `is_service_fee`, dùng trong `mat_hang.exclude`. Chỉ áp khi group theo mặt hàng (xếp hạng, đếm); doanh thu và mẫu số share không đổi.
- **Nhóm hàng khi dòng bán thiếu mã**: cube có thêm `name_key` (`cube_products.name_key: ten_san_pham`). Khi `ma_san_pham` NULL, filter và group qua master cube nối theo tên đã fold. Tên bán khác danh mục ở dấu và khoảng trắng ("Da xay cookie (L)", "Bánh  tiramisu"). Nếu cả mã và tên đều không khớp thì vẫn abstain `filter_unreachable`.
- **Metadata**: thêm `Cube.name_key`, và `Dimension.member` / `display` / `exclude`. Các predicate `exclude` đi qua `_rule_failure`, nên rulebook đổi luật thì abstain.
- **Test**: `tests/test_query_dimension_semantics.py` (đáp án tính tay trong docstring). Test `filter_unreachable` cũ nay dùng dòng có tên lạ, vì dòng thiếu mã mà tên khớp giờ trả lời được (18.75 %).
- **Smoke train 06/07** (cùng script, 213 câu đã map):
  - trước: 184 đúng, 12 sai, 15 abstain;
  - sau: 209 đúng, 1 sai, 1 abstain.
  - Khách ≥ N đơn: 0 → 12/12. Sản phẩm ≥ N đơn: 2 → 3/3. Share nhóm hàng: 15 → 27/28. Không câu nào tụt.
  - Smoke top-k / argmax của ticket 05: 9/9.
- **Còn lại (ngoài ticket)**: biz_118 share nhóm "điện" 2/2025 ra 25.86, gold 25.99. Sản phẩm SP0055 "Công tắc 1 chiều Panasonic Wide kèm mặt" có trong `Danh sách hàng hóa.xlsx` nhưng mất khỏi `gold_product`; đây là lỗi gold-cleaning.
