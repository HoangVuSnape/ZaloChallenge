# 06: Silver không mất thông tin

Type: task
Status: resolved
Blocked by: 03, 04, 05

**What to build:** Silver chỉ khôi phục cấu trúc (header, dòng/cột trống hoàn toàn, gộp file cùng schema) và giữ mọi ô VARCHAR nguyên văn kèm provenance (ADR 0003, bước chuyển đổi 4).

- [x] Bỏ ép kiểu, ffill, lọc dòng tổng và đoán năm khỏi `ingestion/cleaner.py`.
- [x] Thêm cột `_file`, `_sheet`, `_row_no`, `_sheet_year` cho mọi bảng silver; gold áp `_sheet_year` cho ngày không ghi năm.
- [x] Cập nhật các consumer còn đọc silver đã ép kiểu (hồ sơ giá trị trong `binding`, `testing/data_auditor.py`…).
- [x] Gate 05 không thêm cờ; train 340/340.
- [x] dev_011 `I2_codes` (7 638 trong baseline): silver đọc mã đơn `1`, `10`, `100` thành số nên gold ghi `1.0`, `10.0`. Silver giữ text thì mã đúng; hạ baseline về 0 bằng `invariant_gate --update-baseline` và ghi lý do.

## Answer

Silver giờ chỉ khôi phục cấu trúc; gold đọc chuỗi nguyên văn.

**File đổi**
- `ingestion/cleaner.py`: `clean_table` chỉ bỏ dòng/cột trống hoàn toàn, ép mọi cột về VARCHAR (số nguyên không còn `.0`), thêm `_file`, `_sheet`, `_row_no` (số dòng trong sheet), `_sheet_year`. Bỏ `prune_summary_rows`, `apply_forward_fill`, `cast_column_types` và từ khoá riêng của chúng.
- `ingestion/census.py`: Excel đọc bằng `dtypes="string"`; truyền `first_row_no`; bỏ tham số `ffill`.
- `semantic/vn_sql.py`: `vn_date(text, year)`, `date_sql(expr, year)`; năm của sheet chỉ dùng cho ngày không ghi năm.
- `semantic/binding.py`: bỏ qua cột provenance; kiểm giá trị ngày dùng `_sheet_year`.
- `semantic/gold_builder.py`: truyền `_sheet_year` vào mọi phép ép ngày; khử trùng §8 bỏ qua cột provenance (không thì hai dòng giống nhau thành khác nhau, biz_105 từng sai doanh thu tháng 1/2026 +6 988 900).
- `testing/data_auditor.py`: hợp đồng silver chỉ còn bảo toàn dòng + không mất ô; tiền/dòng tổng do gate gold lo.
- Test: viết lại phần silver trong `test_adversarial_m2`, bỏ 12 test kiểm hành vi đã bị ADR 0003 đảo (prune/ffill/cast ở silver), sửa `test_e2e_requirements`, `test_data_quality_suite`, `test_cleaning_invariants`, `test_duckdb_execution` (đọc qua `vn_number`/`vn_date`), thêm 5 test gold tổng hợp (năm sheet, năm ghi sẵn thắng, không có năm thì không đoán, mã đơn `1/10/100`, khử trùng).
- `tests/fixtures/invariant_gate_baseline.json` hạ về `{}`; tài liệu: `docs/04_experiments/11_all_sme_pipeline_audit.md` §10.

**Kết quả**
- Train audit `t06_new`: 340/340 qua gold và `cube_sales`; mọi số đếm từng SME (đơn, huỷ, trả, đang giao, ngày, tỉ lệ null, cờ) giống hệt `t06_base` (30/30 SME).
- Public audit `t06_new` so với `gold-t04`: không thêm cờ; khác duy nhất dev_014 10 415 → 10 432 đơn, vì cột mã đơn của nguồn này thực chất là cột tiền (gán sai, thuộc ticket 07) giờ giữ nguyên văn (`19370k` và `19370000.0` trước đây gộp làm một).
- Gate `t06_gate`: "regressions vs baseline: none"; dev_011 `I2_codes` từ 7 638 về 0, nên baseline về rỗng.
- Bộ test đầy đủ: 159 test, chỉ 3 test `test_duckdb_execution` hỏng (đã sửa và chạy lại: 8/8 OK); các nhóm khác pass. Bộ đầy đủ không chạy lại sau sửa này (mất ~33 phút).

**Còn lại / ghi chú**
- `scripts/export_pruned_rows_log.py` còn gọi `apply_forward_fill` (đã xoá); silver không lọc dòng nữa nên nhánh đó không bao giờ chạy. Script dev, chưa dọn.
- Số thực Excel dạng `2.125` giờ là chuỗi: gold đọc `.125` là phần lẻ chỉ khi cột có giá trị chứng minh dấu chấm là dấu thập phân (quyết định theo cả cột, ADR 0003 §4); audit không phát hiện lệch.
- dev_014 cần `row_as_order`/binding mã đơn: ticket 07.
