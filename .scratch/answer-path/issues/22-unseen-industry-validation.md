# 22: Validation mô phỏng ngành chưa thấy

**What to build:** README: private test **có loại shop không có trong train/public**. Ngành mới kéo theo measure, dimension, luật §6 và định dạng file mới, nên tỉ lệ abstain (và rủi ro binding sai) trên private có thể cao hơn hẳn train. Holdout Phase 1 đã retired và chia theo business, không theo ngành. Cần một cách đo gần với tình huống private.

**Blocked by:** None

**Status:** needs-triage

- [ ] Gán ngành cho từng shop train/public từ README shop (không dùng `business_id`).
- [ ] Harness ticket 12 báo kết quả theo ngành; chế độ leave-one-industry-out cho few-shot pool và calibrator.
- [ ] Báo tỉ lệ câu catalog không diễn đạt được theo ngành, để biết ngành nào phụ thuộc measure riêng.

## Comments

- 2026-11-13: ghi lại từ buổi rà hạn chế. Ngoài ra, oracle harness trên biz_130 mới cho 10/118 câu trả lời được (0 sai): con số này đo phạm vi phủ, chưa đo độ chính xác của model. Ticket 09 mới gán nhãn 10/3000 câu, nên pool few-shot gần như rỗng.
