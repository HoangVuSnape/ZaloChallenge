# 50: Catalog cho các luật mới trong rulebook public

**What to build:** Rulebook public dài 176 dòng, train 142 (notebook `01_explore_and_visualize.ipynb`): thêm ngành sửa xe (mỗi dòng sổ là một lượt xe, khách quen = xe có ≥ 2 phiếu có thu tiền), mẹ và bé (voucher, điểm thưởng, phí ship trả số dương; size bỉm), điện thoại (thu máy cũ không trừ doanh thu, trả góp là đơn nợ, hãng = chữ đầu), "khách sộp nhất" (giá trị trung bình đơn cao nhất, khách ≥ 3 đơn), "giờ cao điểm" (khung 1 giờ nhiều đơn nhất, đáp án là giờ bắt đầu), topping ghi chung ô. Private có ngành mới và rulebook có thể giữ các dòng này. Mỗi luật thành measure/dimension/toán tử có tên trong `metrics.yaml`, kèm `rule.anchor`/`expect` để abstain khi luật đổi.

**Blocked by:** None

**Status:** needs-triage

- [ ] Chỉ dùng chữ trong rulebook và README; **không** dùng câu hỏi hay đáp án public (Rule 6, ADR 0003 §7).
- [ ] Mỗi entry: test trên gold tổng hợp so với đáp án tính tay; test chặn fan-out nếu measure cộng cột cấp đơn trên `cube_sales`.
- [ ] Concept mới (biển số xe, phiếu sửa, trả góp…) thêm vào `vocabulary.yaml`; shop không bind được thì measure không khả dụng (abstain), không đoán.
- [ ] Ưu tiên luật có ở nhiều ngành (khách sộp nhất, giờ cao điểm) trước luật một ngành.

## Comments

- 2026-11-14: mở theo `docs/research/07_paper_research.md` mục 10 (nhánh `tuan/preprocessing`) (D8). Câu ngoài catalog hiện abstain (0 điểm); đây là cách tăng phạm vi trên private mà không cần sinh measure lúc chạy.
