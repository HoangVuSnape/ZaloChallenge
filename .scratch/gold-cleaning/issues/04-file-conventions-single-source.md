# 04: Quy ước file một nguồn và ffill theo khái niệm

Type: task
Status: resolved
Blocked by: —

**What to build:** Mọi quy ước "dòng này là gì" chỉ khai báo trong `vocabulary.yaml` → `conventions`; gold áp chúng theo thứ tự gold spec §2 (loại dòng không phải dữ liệu trước khi ffill).

- [x] Thêm `conventions.repeated_header`: dòng có ≥ 50% ô có giá trị bằng (sau fold) tên cột của chính nó (dev_002).
- [x] Gold loại header lặp và dòng tổng trước khi ffill.
- [x] ffill trong gold cho các khái niệm thuộc grain order (suy từ `gold.yaml`), trong phạm vi một sheet.
- [x] Đường gold không còn phụ thuộc regex dòng tổng trong `ingestion/cleaner.py` và `testing/invariants.py` (tắt hẳn ở silver thuộc 06).
- [x] Test tổng hợp: header lặp giữa dữ liệu; dòng tổng nằm giữa nhóm có mã đơn ffill; nhãn tổng mới chỉ cần thêm vào YAML.
- [x] Train 340/340; public không thêm cờ.

## Answer

- `vocabulary.yaml`: `conventions.repeated_header_share: 0.5` (số, không phải regex; `metadata` kiểm giá trị trong (0, 1]). Bỏ chú thích còn trỏ tới `cube_config` đã xoá.
- `SilverSource.sql()` bỏ header lặp cho mọi nguồn silver (dòng, header đơn, trả hàng, kiểm giá trị của binding): ít nhất 2 ô và ≥ 50% số ô có giá trị bằng tên cột của chính nó. Một ô trùng tên cột vẫn là dữ liệu.
- `gold_builder.data_rows_sql`: dòng tổng = nhãn `total_row` ở cột mã đơn hoặc cột hàng và không có số lượng; áp cho cả nguồn dòng, header đơn và bảng trả hàng (bắt được `tổng 01/05` trong cột `Số CT` của dev_010).
- `lines_sql` theo thứ tự gold spec §2: bỏ dòng tổng → nhóm dòng → bỏ dòng không có hàng → khử trùng §8. Nhóm dòng chỉ trong nguồn có mã đơn: dòng có hàng mà trống cả mã đơn và ngày đơn thuộc đơn của dòng đầu nhóm cùng sheet; ô cấp order còn trống lấy giá trị dòng đầu. Chỉ dùng mã + ngày để nhận nhóm, vì cột khác (giờ) có thể lặp ở mọi dòng (dev_004).
- Tắt ffill của silver cho Excel (`census.py`). Lý do: ffill theo tên cột điền ngày nhưng bỏ sót cột `Ma don` không dấu, nên mỗi dòng con thành một đơn riêng.
- Kết quả audit `gold-t04`: train 340/340 qua gold và `cube_sales`. Chạy lại khi tắt cả lọc dòng tổng của silver (`gold-t04-nosilver`): số liệu giống hệt trên cả 44 SME, nên gold tự đủ.
  - dev_004: 32 774 → 14 681 đơn, đúng bằng số mã ORD000001…ORD014681.
  - dev_002, dev_010: bớt 1 đơn ảo mỗi SME (header lặp; dòng `tổng dd/mm`).
- Test: `tests/test_gold_file_conventions.py` (8 test, tắt lọc dòng tổng của silver). `test_e2e_requirements` biz_103 kiểm nhóm dòng ở gold thay vì ffill ở silver. Bộ test đầy đủ pass.
- Chưa làm (06): silver vẫn lọc dòng tổng và ép kiểu; `invariants.py` vẫn gọi `DataCleaner` (05).
