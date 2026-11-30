# 03: Ép kiểu theo khái niệm trong gold bằng một parser VN

Type: task
Status: resolved
Blocked by: —

**What to build:** Gold đọc tiền, số lượng và ngày qua một parser VN duy nhất (UDF DuckDB), theo `ConceptType` của khái niệm được gán; không còn dựa vào `TRY_CAST` hay vào kiểu mà silver đã đoán theo tên cột.

- [x] Một parser VN cho số và ngày, đăng ký làm UDF; `cast_sql` của gold dùng nó cho BIGINT / DOUBLE / DATE / TIMESTAMP.
- [x] Khái niệm định danh (mã đơn, mã hàng, SĐT, IMEI…) luôn VARCHAR nguyên văn.
- [x] Dấu phẩy mơ hồ (`27,333`) quyết định theo hồ sơ cả cột, không theo từng ô.
- [x] Số ô parse lỗi mỗi cột ghi vào binding làm bằng chứng; `MIN_CAST_SHARE` giữ nguyên.
- [x] Gold materialize thành bảng thay vì view.
- [x] Test tổng hợp: `D1`, `3,035tr`, `1tr2`, `55k`, `(50.000)`, `27,333` trong cột tiền và cột số lượng. Ngày không ghi năm chuyển sang 06 (cần `_sheet_year`).
- [x] Train 340/340; public không thêm cờ.

## Answer

- `src/datamate/semantic/vn_sql.py`: UDF `vn_number(text, decimal_mark)` và `vn_date(text)` bọc `VNNormalizer.parse_vn_number` / `parse_vn_date`; `number_sql` chỉ gọi Python cho ô VARCHAR, ô đã là số giữ nguyên. `date_sql` giữ đường nhanh ISO và d/m/Y, rồi mới tới `vn_date`.
- `parse_vn_number` có thêm `decimal_mark`. Binding quyết định dấu thập phân một lần cho mỗi cột số: cột có giá trị dạng `1,5` / `0,25` (và không có dạng `2.25`) thì `,` là dấu thập phân, nên `27,333` = 27,333; không có bằng chứng thì giữ cách đọc cũ (hàng nghìn).
- Binding: kiểm giá trị số qua `number_sql` thay cho `TRY_CAST`; `ColumnBinding` ghi `decimal_mark`, `nonnull`, `parse_failures`; ô rỗng sau khi trim không còn tính là có giá trị.
- `gold_builder`: mọi chỗ đọc số (cột gold, đơn giá × số lượng, quy đổi đơn vị, số lượng âm / số lượng trả, nhận dòng tổng) đi qua `number_sql`; `gold_order`, `gold_order_line` là bảng.
- Test: `tests/test_vn_sql.py` (8 test). Bộ test đầy đủ 147 pass.
- Audit `gold-t03`: train 340/340 qua gold và `cube_sales`; public 13/14 có `gold_order`, không thêm cờ. Binding của cả 44 SME giống hệt bản trước: 513 cột số/ngày, 0 ô parse lỗi, không cột nào cần `decimal_mark`, vì silver hiện vẫn ép kiểu trước. Tác dụng thật của parser sẽ thấy ở 06, khi silver để nguyên text. Thời gian mỗi SME giảm nhờ materialize (biz_105: 27 s → 11 s).
- Chưa làm: ngày không ghi năm (06); cột mã mà silver đã đọc thành số (`001` → `1.0`) vẫn sai cho tới 06.
