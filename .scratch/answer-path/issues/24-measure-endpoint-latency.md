# 24: Đo độ trễ endpoint Kaggle (ngrok, guided_json, concurrency)

**What to build:** Trước khi tối ưu code, xác định latency nằm ở đâu: tunnel ngrok, guided decoding, hay chính GPU. Đo cùng một prompt (~3.900 token, ~165 token đầu ra) qua ba đường: (1) gọi qua ngrok như hiện tại, (2) gọi trực tiếp vLLM trong Kaggle (localhost trên notebook), (3) không ràng buộc `guided_json`. Ghi time-to-first-token và tokens/s decode từ log vLLM, và thử `concurrency` 1, 4, 8.

**Phạm vi:** chỉ `scripts/experiments/` và notebook trong `scripts/experiments/model_comparison/kaggle/`. Không đụng `src/`, không đổi `predict.sh`, không đổi submission.

**Blocked by:** None

**Status:** needs-triage

- [ ] Bảng số liệu cho ba đường và các mức concurrency, lưu dưới `data/derived/` (không commit `data/`).
- [ ] Xác định nguyên nhân chính của ~20 s/câu: prefill, decode, tunnel, hay guided decoding.
- [ ] Ghi kết luận vào ticket 23 để chọn cách batch phù hợp.
- [ ] Ghi lại phiên bản vLLM đang chạy trên Kaggle (notebook dùng 0.9.2, image dùng 0.10.1.1) để so sánh đúng.

## Comments

- 2026-11-13: mở ticket từ khảo sát. Đây là bước đo trước khi làm ticket 23.
- 2026-11-14: đã có số liệu thực tế qua đợt chạy 1,000 câu của Ticket 31 trên 2 endpoint Kaggle (trung bình ~17-20s/câu). Không cần khảo sát thêm; hoãn cùng Ticket 23.
