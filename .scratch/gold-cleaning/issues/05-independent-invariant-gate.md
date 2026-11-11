# 05: Invariant gate độc lập trên 44 SME

Type: task
Status: ready-for-agent
Blocked by: —
Owner: nhóm Tích hợp (`testing/`)

**What to build:** Oracle đọc raw (openpyxl, csv, sqlite), không gọi code của `ingestion`, `semantic`, `storage`, và kiểm năm bất biến I1–I5 của ADR 0003 trên gold của mọi SME local.

- [ ] I1 đếm đủ dòng: mỗi dòng raw có dữ liệu hoặc có ở gold, hoặc bị loại kèm lý do.
- [ ] I2 cột mã: giá trị gold của khái niệm định danh đúng bằng chuỗi raw (bỏ khoảng trắng hai đầu).
- [ ] I3 dòng tổng theo số học: không có số lượng, tiền bằng tổng nhóm liền trước (≥ 2 dòng) trong cùng sheet; dòng đó không có ở gold.
- [ ] I4 bảo toàn tiền: tổng tiền raw của dòng dữ liệu bằng tổng `line_amount`; mỗi nhóm khớp dòng tổng của nó.
- [ ] I5 độ lớn: không giá trị tiền nào > 1000 × trung vị cột.
- [ ] Baseline cờ theo SME được commit (chỉ số đếm, không dữ liệu); cờ mới làm unittest fail; tự skip khi không có `data/`.
- [ ] Viết lại `testing/invariants.py` để không còn gọi `DataCleaner`.
- [ ] Ngưỡng chỉ hiệu chỉnh trên train.
