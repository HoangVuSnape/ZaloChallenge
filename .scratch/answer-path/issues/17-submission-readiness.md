# 17: Chạy model thật và đóng gói image trước hạn 16/11

**What to build:** Image Docker chạy `predict.sh` với model thật, offline, trên public test, và nộp được trước 23:59 ngày 16/11/2026 (README: private test phát hành 20/11, sau hạn image). Không có image thì 0 điểm, nên ticket này đứng trước mọi việc mở rộng catalog.

**Blocked by:** 11

**Status:** ready-for-human (ưu tiên hạ xuống sau ngày 14/11; dời sang ngày 15/11 sau khi tối ưu xong PA)

- [ ] Tải weights (Qwen3-14B hoặc 8B tuỳ số giây/câu đo được), điền `revision` và `sha256` trong `models/manifest.toml`; start-up check (ADR 0002) qua.
- [ ] Kiểm tra `GuidedDecodingParams` / tham số structured output với đúng bản vLLM của base image.
- [ ] Chạy `predict.sh` trên một SME train ở máy GPU: ghi số giây/câu, thời gian load model; ước lượng tổng cho ~500 câu nằm trong 6 giờ (deadline nội bộ 20 400 s).
- [ ] Build image, chạy `docker run --network none` trên public test; `submission.jsonl` đủ mọi `id`, log đủ trường theo Docker guideline.
- [ ] Chạy hai lần liên tiếp, so `submission.jsonl`: giống hệt (determinism).
- [ ] Nộp public test sớm để kiểm format. Không chỉnh gì theo đáp án public (Rule 6).

## Comments

- 2026-11-13: mở sau buổi rà hạn chế của answer path. Tính đến nay pipeline chỉ chạy với model giả (`tests/test_runtime_loop.py`) và oracle (harness ticket 12); chưa lần nào chạy model thật, chưa build image.
- 2026-11-14: user chỉ đạo tạm gác việc đóng gói Docker image sang ngày mai (15/11). Ngày hôm nay (14/11) tập trung cao nhất vào các ticket tối ưu workflow/harness để nâng PA trên public test (hiện đang ở mức 0.251 với 229 câu sai).
