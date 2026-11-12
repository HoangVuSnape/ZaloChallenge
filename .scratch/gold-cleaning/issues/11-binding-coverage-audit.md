# 11: Audit độ phủ binding: shop có file nguồn mà gold thiếu bảng

Type: task
Status: ready-for-agent
Blocked by: —

**What to build:** Đường trả lời (answer-path ADR 0004) chỉ tính được trên những gì gold có. Binding thiếu bảng thì cả nhóm câu của shop đó mất trắng; binding nhầm cột thì compiler vẫn chạy và ra đáp án sai một cách tự tin (validator, calibrator, self-consistency đều không bắt được). Cần một audit cho mọi SME train/public: file nguồn nào có trong thư mục shop và README, bảng gold nào được dựng, và chỗ nào lệch.

- [ ] Với mỗi SME: danh sách file/sheet, loại bảng mà README hoặc tên cột gợi ý (dòng hàng, phiếu thu, lô hàng, tồn kho, phiếu nhập, lịch sử giá, chi phí…), và bảng gold thực sự dựng được kèm số dòng.
- [ ] Báo cáo các cặp "có nguồn nhưng gold thiếu bảng", sắp theo số câu train của shop cần bảng đó (answer-path 15: công nợ, tồn kho, lô hàng, giá).
- [ ] Kiểm tra gắn nhầm cột ở các cột tiền và ngày của `gold_order` / `gold_order_line` (ví dụ tiền hàng với tiền khách phải trả): đối chiếu tổng với đáp án train của câu doanh thu đơn giản.
- [ ] Output trong `data/derived/`, không đọc public/private test answers.

## Comments

- 2026-11-13 (từ answer-path 15): biz_124 có `BanHang_ChiTietHoaDon`, `BanHang_PhieuThu`, `BanHang_LoHang`, `BanHang_BanTheoLo`, `BanHang_LichSuGia`, `BanHang_DonViQuyDoi`, `SoTay_NhapHang`, `SoTay_ChiPhi`, `ton_kho.csv`, nhưng `build_sme_gold` chỉ dựng `gold_order`, `gold_customer`, `gold_product` (51 044 đơn, ~31 s). Shop này có 22 câu train về công nợ. Chưa kiểm các shop khác.
