# 12: Dựng `gold_payment` cho các shop có phiếu thu

Type: task
Status: needs-triage
Blocked by: —

**What to build:** Audit ticket 11: `gold_payment` thiếu ở 7 shop train có nguồn phiếu thu: biz_106 (22 câu công nợ), biz_124 (22), biz_109 (20), biz_123 (19), biz_127 (10), biz_129 (10), biz_111 (9), tổng ~112 câu (~3,7% train; đếm bằng regex trên câu hỏi, không đọc đáp án). Public: dev_003, dev_006, dev_010. Không có bảng này thì mọi measure công nợ (`con_no`, `tra_no`, `no_them`…) không khả dụng và cả nhóm câu abstain.

- [ ] Binding phiếu thu (`BanHang_PhieuThu`, `thanh_toan.csv`, bảng `thanh_toan` trong SQLite…) theo khái niệm `payment_amount`, `payment_time`, `order_id` từ README và hồ sơ cột, không theo tên shop.
- [ ] Invariant gate không có hồi quy; audit 340/340 vẫn đạt.
- [ ] Số câu công nợ train trả lời đúng tăng (`eval_train` hoặc oracle harness), không câu nào tụt.

## Comments

- 2026-11-14: mở theo `docs/research/07_paper_research.md` mục 10 (D8, nhánh `tuan/preprocessing`), từ mục "Còn lại / ticket nên mở" của ticket 11. Đây là việc đơn lẻ mở lại nhiều câu train nhất.
