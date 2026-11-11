# 06: Silver không mất thông tin

Type: task
Status: ready-for-agent
Blocked by: 03, 04, 05

**What to build:** Silver chỉ khôi phục cấu trúc (header, dòng/cột trống hoàn toàn, gộp file cùng schema) và giữ mọi ô VARCHAR nguyên văn kèm provenance (ADR 0003, bước chuyển đổi 4).

- [ ] Bỏ ép kiểu, ffill, lọc dòng tổng và đoán năm khỏi `ingestion/cleaner.py`.
- [ ] Thêm cột `_file`, `_sheet`, `_row_no`, `_sheet_year` cho mọi bảng silver; gold áp `_sheet_year` cho ngày không ghi năm.
- [ ] Cập nhật các consumer còn đọc silver đã ép kiểu (hồ sơ giá trị trong `binding`, `testing/data_auditor.py`…).
- [ ] Gate 05 không thêm cờ; train 340/340.
- [ ] dev_011 `I2_codes` (7 638 trong baseline): silver đọc mã đơn `1`, `10`, `100` thành số nên gold ghi `1.0`, `10.0`. Silver giữ text thì mã đúng; hạ baseline về 0 bằng `invariant_gate --update-baseline` và ghi lý do.
