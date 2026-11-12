# 13: Self-consistency và calibrator (soft abstain)

**What to build:** Chỉ trả lời khi xác suất đúng đã hiệu chỉnh lớn hơn 0.5. Xác suất này đến từ hai nguồn:

- k lần sinh tất định có đa dạng hoá, bỏ phiếu theo kết quả thực thi;
- một calibrator fit trên train.

**Blocked by:** 12

**Status:** ready-for-agent

- [ ] k lần sinh vẫn dùng greedy; đa dạng hoá bằng hoán vị few-shot hoặc biến thể của câu đã chuẩn hoá. Bỏ phiếu theo đáp án thực thi. k là tham số, k=1 nghĩa là tắt.
- [ ] Calibrator logistic/Platt dùng các tín hiệu: độ đồng thuận, điểm link, log-prob, và regex classifier có đồng ý hay không. Fit trên train, validation chia theo business. Hệ số đóng gói tĩnh.
- [ ] Ngưỡng P > 0.5. Có biểu đồ hoặc bảng reliability trên holdout.
- [ ] Harness của ticket 12 báo PA trước và sau khi bật, cùng chi phí giây/câu.
