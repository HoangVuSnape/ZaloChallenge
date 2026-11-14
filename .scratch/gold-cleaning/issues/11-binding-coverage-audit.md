# 11: Audit độ phủ binding: shop có file nguồn mà gold thiếu bảng

Type: task
Status: resolved
Blocked by: —

**What to build:** Đường trả lời (answer-path ADR 0004) chỉ tính được trên những gì gold có. Binding thiếu bảng thì cả nhóm câu của shop đó mất trắng; binding nhầm cột thì compiler vẫn chạy và ra đáp án sai một cách tự tin (validator, calibrator, self-consistency đều không bắt được). Cần một audit cho mọi SME train/public: file nguồn nào có trong thư mục shop và README, bảng gold nào được dựng, và chỗ nào lệch.

- [x] Với mỗi SME: danh sách file/sheet, loại bảng mà README hoặc tên cột gợi ý (dòng hàng, phiếu thu, lô hàng, tồn kho, phiếu nhập, lịch sử giá, chi phí…), và bảng gold thực sự dựng được kèm số dòng.
- [x] Báo cáo các cặp "có nguồn nhưng gold thiếu bảng", sắp theo số câu train của shop cần bảng đó (answer-path 15: công nợ, tồn kho, lô hàng, giá).
- [x] Kiểm tra gắn nhầm cột ở các cột tiền và ngày của `gold_order` / `gold_order_line` (ví dụ tiền hàng với tiền khách phải trả): đối chiếu tổng với đáp án train của câu doanh thu đơn giản.
- [x] Output trong `data/derived/`, không đọc public/private test answers.

## Comments

- 2026-11-13 (từ answer-path 15): biz_124 có `BanHang_ChiTietHoaDon`, `BanHang_PhieuThu`, `BanHang_LoHang`, `BanHang_BanTheoLo`, `BanHang_LichSuGia`, `BanHang_DonViQuyDoi`, `SoTay_NhapHang`, `SoTay_ChiPhi`, `ton_kho.csv`, nhưng `build_sme_gold` chỉ dựng `gold_order`, `gold_customer`, `gold_product` (51 044 đơn, ~31 s). Shop này có 22 câu train về công nợ. Chưa kiểm các shop khác.

- 2026-11-13 (phiên tự động, dở): đã viết `scripts/experiments/business_data/binding_coverage_audit.py` (chưa commit); báo cáo nháp ở `data/derived/binding_coverage/{train,public_test}.md` (chưa có cột "discount/shipping bound", cần chạy lại). Còn: đối chiếu tổng doanh thu với đáp án train, test đầy đủ, audit 340/340, `## Answer`, cập nhật docs/04_experiments/11 §10. Phát hiện: 7 shop thiếu gold_payment (biz_106/124/109/123 mỗi shop 19-22 câu công nợ); cột chưa gắn: ThueGTGT (biz_123, dev_006), Giảm (đ) dev_003, Tổng phiếu dev_004, Thu máy cũ dev_011.

## Answer

Đã làm (audit, không đổi `src/`): `scripts/experiments/business_data/binding_coverage_audit.py` (`--split train|public_test`), báo cáo ở `data/derived/binding_coverage/{train,public_test}.{json,md}`.

**1. Nguồn có mà gold thiếu bảng (train, theo số câu train nhắc tới chủ đề):**
- `gold_payment` thiếu ở 7 shop: biz_106 (22 câu), biz_124 (22), biz_109 (20), biz_123 (19), biz_127 (10), biz_129 (10), biz_111 (9). Đây là nhóm công nợ, ưu tiên cao nhất.
- `gold_purchase_line` thiếu ở 6 shop (biz_120 10 câu, biz_117 8, biz_119 8, biz_105 6, biz_121, biz_122); `gold_price_change` thiếu ở biz_105 (10) và biz_117 (8).
- `gold_stock_balance` thiếu ở 10 shop (biz_120 6 câu, biz_124 3, còn lại 0-1); `gold_sale_lot` ở 4 shop (biz_120 3, biz_119/121/122 2); `gold_delivery` ở 4 shop (biz_118 3, biz_117 2).
- Public (14 SME): payment 3 shop (dev_003, dev_006, dev_010), purchase_line 5, stock 5, delivery 1, price_change 1, sale_lot 1.
- Số câu chỉ là heuristic từ regex trên văn bản câu hỏi train, không đọc đáp án.

**2. Gắn cột tiền** (`order_total_payable = goods - discount + shipping`): chỉ gắn `shipping_fee`, chưa có cột giảm giá. Đồng nhất thức đúng 76-91% đơn ở biz_106/108/109/110/111/119/123/124, nhưng chỉ ~30% ở biz_127/128/129. Kiểm biz_127: chênh lệch chỉ là các bội của 5 000 đ (-10 000, 0, +5 000, +15 000), shop không có cột giảm giá/phí ship, nên `Tổng đơn` (payable) và tổng dòng (goods) khác nhau theo đúng nghĩa dữ liệu, rulebook định nghĩa doanh thu = tổng thành tiền dòng nên gắn như hiện tại là đúng. Không thấy gắn nhầm cột tiền hàng với tiền khách trả. Cột chưa gắn: `ThueGTGT` (biz_123, dev_006), `Giảm (đ)` (dev_003), `Tổng phiếu` (dev_004), `Thu máy cũ` (dev_011); `Thời gian` biz_106/109 và `Ngày trả` dev_014 là ngày, không phải tiền (heuristic khớp "thu"/"tra").
- Doanh thu so với đáp án train: 340/340 câu mẫu của `audit_all_smes` (gồm các câu doanh thu đơn giản) vẫn đạt, nên không có lệch tổng.

**3. Kiểm chứng:** audit train `--run bca11` 340/340 (cờ `NO_GOLD_LINES` chỉ ở biz_110, biz_124, đã có từ trước và giống lần t08b); public_test không thêm cờ mới. Bộ test đầy đủ: 291 test OK (5731 s). Invariant gate `--run bca11`: "regressions vs baseline: none".

**Còn lại / ticket nên mở:** dựng `gold_payment` (ưu tiên: biz_106/124/109/123/127/129/111), rồi `gold_purchase_line`, `gold_price_change`, `gold_stock_balance`; cân nhắc gắn cột giảm giá/thuế (`Giảm (đ)`, `ThueGTGT`).
