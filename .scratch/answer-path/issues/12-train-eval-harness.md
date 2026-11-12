# 12: Harness đánh giá trên train

**What to build:** Một lệnh dev chạy đường trả lời trên tập train. Lệnh báo PA và các chỉ số tách theo tầng, để biết lỗi nằm ở LLM, linking, compiler hay abstain.

**Blocked by:** 11

**Status:** ready-for-agent

- [ ] Báo PA, tỉ lệ trả lời, số abstain theo từng lý do, số câu `unanswerable` đúng và sai.
- [ ] Báo hai accuracy riêng:
  - accuracy của metric query, so với nhãn của ticket 09;
  - accuracy của compiler khi được đưa metric query đúng.
- [ ] Báo số giây/câu (p50, p95, max) và thời gian load model.
- [ ] Báo riêng kết quả trên holdout theo business.
- [ ] Ghi kết quả vào vùng data không commit, kèm fingerprint gồm model, tham số và phiên bản catalog.
