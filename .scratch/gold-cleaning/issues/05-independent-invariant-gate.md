# 05: Invariant gate độc lập trên 44 SME

Type: task
Status: resolved
Blocked by: —
Owner: nhóm Tích hợp (`testing/`)

**What to build:** Oracle đọc raw (openpyxl, csv, sqlite), không gọi code của `ingestion`, `semantic`, `storage`, và kiểm năm bất biến I1–I5 của ADR 0003 trên gold của mọi SME local.

- [x] I1 đếm đủ dòng: mỗi dòng raw có dữ liệu hoặc có ở gold, hoặc bị loại kèm lý do.
- [x] I2 cột mã: giá trị gold của khái niệm định danh đúng bằng chuỗi raw (bỏ khoảng trắng hai đầu).
- [x] I3 dòng tổng theo số học: không có số lượng, tiền bằng tổng nhóm liền trước (≥ 2 dòng) trong cùng sheet; dòng đó không có ở gold.
- [x] I4 bảo toàn tiền: tổng tiền raw của dòng dữ liệu bằng tổng `line_amount`; mỗi nhóm khớp dòng tổng của nó.
- [x] I5 độ lớn: không giá trị tiền nào > 1000 × trung vị cột.
- [x] Baseline cờ theo SME được commit (chỉ số đếm, không dữ liệu); cờ mới làm unittest fail; tự skip khi không có `data/`.
- [x] Viết lại `testing/invariants.py` để không còn gọi `DataCleaner`.
- [x] Ngưỡng chỉ hiệu chỉnh trên train.

## Answer

Phần lớn code do một phiên fork viết rồi dừng trước khi chạy gate trên 44 SME; phiên chính kiểm lại, chạy gate, ghi baseline và resolve.

- `src/datamate/testing/raw_oracle.py`: đọc csv / xlsx / sqlite bằng thư viện chuẩn và openpyxl, có `fold` và parser số riêng, không import `datamate.*` (test kiểm bằng AST). Chỉ dùng chung *dữ liệu* với pipeline: cột raw nào mang khái niệm nào (từ binding) và quy ước trong `vocabulary.yaml`. Mỗi dòng raw của nguồn dòng hàng được xếp vào: dòng hàng, header lặp, dòng tổng theo nhãn, dòng tổng theo số học (không số lượng, tiền bằng tổng ≥ 2 dòng liền trước), dòng không có hàng, dòng trùng §8; nhóm dòng theo mã + ngày đơn như gold spec §2.
- `src/datamate/testing/gate.py`: chạy pipeline thật trên một SME rồi đếm I1 (|dòng gold − dòng oracle|), I2 (mã đơn thiếu + mã bịa), I3 (dòng tổng số học còn trong gold), I4 (tổng tiền lệch quá 1 đồng/dòng), I5 (tiền > 1000 × trung vị), cùng `unlocated` và `crash`.
- `tests/test_invariant_gate.py`: oracle độc lập, phân loại dòng, gate trên SME tổng hợp (bắt được dòng `Subtotal` mà vocabulary không biết), và `TestLocalSmesAgainstBaseline` so mọi SME local với `tests/fixtures/invariant_gate_baseline.json`. `scripts/experiments/business_data/invariant_gate.py` chạy báo cáo và `--update-baseline`.
- `testing/invariants.py` không còn gọi `DataCleaner`.
- Kết quả trên 44 SME (`data/derived/invariant_gate/t05-first`): 40 SME có dòng hàng được kiểm, khớp số dòng và tổng tiền tới từng đồng (ví dụ biz_105: 138 006 dòng, 6 116 104 767 đ; oracle tự đếm 17 dòng tổng theo nhãn và 2 222 dòng trùng). biz_110, biz_124, dev_009 không có `gold_order_line`; dev_012 không có `gold_order` (ticket 07).
- Baseline chỉ có một cờ: dev_011 `I2_codes` = 7 638, lỗi thật của pipeline: silver đọc mã đơn `1`, `10`, `100` thành số nên gold ghi `1.0`, `10.0`. Ticket 06 sửa và hạ baseline về 0.
- Ngưỡng: so tiền cho phép 1 đồng/dòng; dòng tổng số học cần ≥ 2 dòng; I5 = 1000 × trung vị. Đặt theo ADR 0003, không fit trên public.
- Giới hạn: gate chỉ kiểm nguồn dòng hàng; header đơn và bảng trả hàng chưa được kiểm (dòng `tổng dd/mm` của dev_010 nằm ở header). Bộ test đầy đủ (163 test) pass nhưng tăng từ ~10 lên ~33 phút, vì gate dựng lại gold của cả 44 SME; xem 09 khi đo thời gian.
