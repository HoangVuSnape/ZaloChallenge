# 17: Chạy model thật và đóng gói image trước hạn 16/11

**What to build:** Image Docker chạy `predict.sh` với model thật, offline, trên public test, và nộp được trước 23:59 ngày 16/11/2026 (README: private test phát hành 20/11, sau hạn image). Không có image thì 0 điểm, nên ticket này đứng trước mọi việc mở rộng catalog.

**Blocked by:** 11

**Status:** claimed (15/11: build image không chạy GPU, xem Comments)

- [x] Tải weights (Qwen3-14B hoặc 8B tuỳ số giây/câu đo được), điền `revision` và `sha256` trong `models/manifest.toml`; start-up check (ADR 0002) qua.
- [ ] Kiểm tra `GuidedDecodingParams` / tham số structured output với đúng bản vLLM của base image.
- [ ] Chạy `predict.sh` trên một SME train ở máy GPU: ghi số giây/câu, thời gian load model; ước lượng tổng cho ~500 câu nằm trong 6 giờ (deadline nội bộ 20 400 s).
- [ ] Build image, chạy `docker run --network none` trên public test; `submission.jsonl` đủ mọi `id`, log đủ trường theo Docker guideline.
- [ ] Chạy hai lần liên tiếp, so `submission.jsonl`: giống hệt (determinism).
- [ ] Nộp public test sớm để kiểm format. Không chỉnh gì theo đáp án public (Rule 6).

## Comments

- 2026-11-13: mở sau buổi rà hạn chế của answer path. Tính đến nay pipeline chỉ chạy với model giả (`tests/test_runtime_loop.py`) và oracle (harness ticket 12); chưa lần nào chạy model thật, chưa build image.
- 2026-11-14: user chỉ đạo tạm gác việc đóng gói Docker image sang ngày mai (15/11). Ngày hôm nay (14/11) tập trung cao nhất vào các ticket tối ưu workflow/harness để nâng PA trên public test (hiện đang ở mức 0.251 với 229 câu sai).
- 2026-11-15: claim. User chọn build image mà **không** chạy model thật trên GPU (máy dev chỉ có RTX 4050 6 GB; Docker Engine trong WSL Ubuntu, không có Docker Desktop). Kế hoạch: manifest chọn `qwen3-8b` (model đã cho PA 0,335 trên public), tải weights theo revision ghim, điền `revision`/`sha256`, build image trong WSL, smoke test CPU trong image với `--network none` (import, `GuidedDecodingParams`, `verify_selection`, đường dẫn weights). Phần đo giây/câu, chạy `predict.sh` thật và determinism vẫn chưa kiểm chứng.
- 2026-11-16: image `zaic2026_datamate_dev:final` build được trong WSL (Docker Engine, không GPU), 61,9 GB trên đĩa / 23,9 GB nén. Build từ `/mnt/e` bị treo ở bước chép context (~11 GB, 9p); build từ bản rsync trong `~/zalo-build` (ổ WSL) chạy được: rsync 248 s, build 1 304 s.
  - Smoke test CPU trong image (`--network none`): Python 3.12.11, vLLM 0.10.1.1 import được, `GuidedDecodingParams(json=...)` + `SamplingParams` tạo được, `LLM.generate` có `use_tqdm`, `datamate`/`__main__` import được, tokenizer Qwen3-8B load offline + chat template `enable_thinking=False` OK, resources (`calibrator.json`, `few_shot_pool.jsonl`) có trong image, `python -m datamate --help` khớp tham số trong `predict.sh`.
  - **Bắt được lỗi chặn nộp bài:** `verify_selection` trong image báo sha256 không khớp. Nguyên nhân: `weights_sha256` sắp xếp bằng `sorted(Path)`, trên Windows không phân biệt hoa thường (`config.json` trước `LICENSE`), trên Linux có phân biệt. Sửa: sắp xếp theo chuỗi POSIX tương đối; test `tests/test_manifest_hash.py`. Hash mới tính trên Windows `491148d7…` trùng đúng hash trong image → weights đúng. Manifest đã cập nhật; đang build lại để chạy lại smoke test.
  - Cảnh báo pip khi build: `numpy==2.5.4` của mình ghi đè numpy của base image; `numba 0.61.2` và `opencv-python-headless` đòi `numpy<2.3`. `import vllm` vẫn chạy; chưa biết có đường code nào của vLLM gọi numba khi sinh text không. Chỉ kiểm được khi chạy thật trên GPU.
  - Chưa kiểm chứng: load model và sinh trên GPU Blackwell, giây/câu, chạy đủ public test, determinism. Dự định thuê 1× RTX 5090 (vast.ai, VM) để chạy.
