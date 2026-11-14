# 17: Chạy model thật và đóng gói image trước hạn 16/11

**What to build:** Image Docker chạy `predict.sh` với model thật, offline, trên public test, và nộp được trước 23:59 ngày 16/11/2026 (README: private test phát hành 20/11, sau hạn image). Không có image thì 0 điểm, nên ticket này đứng trước mọi việc mở rộng catalog.

**Blocked by:** 11

**Status:** ready-for-human (cần máy GPU và tải weights)

- [ ] Tải weights (Qwen3-14B hoặc 8B tuỳ số giây/câu đo được), điền `revision` và `sha256` trong `models/manifest.toml`; start-up check (ADR 0002) qua.
- [ ] Kiểm tra `GuidedDecodingParams` / tham số structured output với đúng bản vLLM của base image.
- [ ] Chạy `predict.sh` trên một SME train ở máy GPU: ghi số giây/câu, thời gian load model; ước lượng tổng cho ~500 câu nằm trong 6 giờ (deadline nội bộ 20 400 s).
- [ ] Build image, chạy `docker run --network none` trên public test; `submission.jsonl` đủ mọi `id`, log đủ trường theo Docker guideline.
- [ ] Chạy hai lần liên tiếp, so `submission.jsonl`: giống hệt (determinism).
- [ ] Nộp public test sớm để kiểm format. Không chỉnh gì theo đáp án public (Rule 6).

## Comments

- 2026-11-13: mở sau buổi rà hạn chế của answer path. Tính đến nay pipeline chỉ chạy với model giả (`tests/test_runtime_loop.py`) và oracle (harness ticket 12); chưa lần nào chạy model thật, chưa build image.
- 2026-11-14: **chốt phạm vi model (xem `docs/research/07_paper_research.md` mục 10 (nhánh `tuan/preprocessing`)).** Image chỉ có **một** LLM; không decision gate (d3-mini), không normalizer, không embedder/reranker. Thứ tự thử:
  1. `Qwen/Qwen3-14B` trên base image BTC `vllm/vllm-openai:v0.10.1.1` (BTC đo khởi tạo ~128 s). Kiểm số tham số chính xác trong `config` trước khi ghi manifest (khoảng 14,77B, trần 15B).
  2. `Qwen/Qwen3-8B` làm mốc an toàn (đã chạy với harness qua Kaggle, commit `7d47625`).
  - So hai model bằng `eval_train` trên cùng split theo shop: PA, giây/câu, `failed_at`. Chọn model có PA cao hơn mà tổng thời gian ước cho 500 câu vẫn dưới 6 giờ.
  - Qwen3.5-9B chỉ xét lại nếu đã có image vLLM ≥ 0.17 chạy ổn trên RTX 5090 (cần chặn token CJK).
  - Kiểm tên tham số structured output đúng với vLLM 0.10.1.1 (harness hiện chạy 0.9.2).
