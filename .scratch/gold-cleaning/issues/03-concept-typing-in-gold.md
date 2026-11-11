# 03: Ép kiểu theo khái niệm trong gold bằng một parser VN

Type: task
Status: ready-for-agent
Blocked by: —

**What to build:** Gold đọc tiền, số lượng và ngày qua một parser VN duy nhất (UDF DuckDB), theo `ConceptType` của khái niệm được gán; không còn dựa vào `TRY_CAST` hay vào kiểu mà silver đã đoán theo tên cột.

- [ ] Một parser VN cho số và ngày, đăng ký làm UDF; `cast_sql` của gold dùng nó cho BIGINT / DOUBLE / DATE / TIMESTAMP.
- [ ] Khái niệm định danh (mã đơn, mã hàng, SĐT, IMEI…) luôn VARCHAR nguyên văn.
- [ ] Dấu phẩy mơ hồ (`27,333`) quyết định theo hồ sơ cả cột, không theo từng ô.
- [ ] Số ô parse lỗi mỗi cột ghi vào binding làm bằng chứng; `MIN_CAST_SHARE` giữ nguyên.
- [ ] Gold materialize thành bảng thay vì view.
- [ ] Test tổng hợp: `D1`, `3,035tr`, `1tr2`, `55k`, `(50.000)`, `27,333` trong cột tiền và cột số lượng; ngày không ghi năm.
- [ ] Train 340/340; public không thêm cờ.
