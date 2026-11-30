# 17: Chạy model thật và đóng gói image trước hạn 16/11

**What to build:** Image Docker chạy `predict.sh` với model thật, offline, trên public test, và nộp được trước 23:59 ngày 16/11/2026 (README: private test phát hành 20/11, sau hạn image). Không có image thì 0 điểm, nên ticket này đứng trước mọi việc mở rộng catalog.

**Blocked by:** 11

**Status:** claimed (15/11: build image không chạy GPU, xem Comments)

- [x] Tải weights (Qwen3-14B hoặc 8B tuỳ số giây/câu đo được), điền `revision` và `sha256` trong `models/manifest.toml`; start-up check (ADR 0002) qua.
- [x] Kiểm tra `GuidedDecodingParams` / tham số structured output với đúng bản vLLM của base image.
- [x] Chạy `predict.sh` trên một SME train ở máy GPU: ghi số giây/câu, thời gian load model; ước lượng tổng cho ~500 câu nằm trong 6 giờ (deadline nội bộ 20 400 s).
- [x] Build image, chạy `docker run --network none` trên public test; `submission.jsonl` đủ mọi `id`, log đủ trường theo Docker guideline.
- [x] Chạy hai lần liên tiếp, so `submission.jsonl`: giống hệt (determinism).
- [ ] Nộp public test sớm để kiểm format. Không chỉnh gì theo đáp án public (Rule 6).

## Comments

- 2026-11-13: mở sau buổi rà hạn chế của answer path. Tính đến nay pipeline chỉ chạy với model giả (`tests/test_runtime_loop.py`) và oracle (harness ticket 12); chưa lần nào chạy model thật, chưa build image.
- 2026-11-14: **chốt phạm vi model (xem `docs/research/07_paper_research.md` mục 10 (nhánh `tuan/preprocessing`)).** Image chỉ có **một** LLM; không decision gate (d3-mini), không normalizer, không embedder/reranker. Thứ tự thử:
  1. `Qwen/Qwen3-14B` trên base image BTC `vllm/vllm-openai:v0.10.1.1` (BTC đo khởi tạo ~128 s). Kiểm số tham số chính xác trong `config` trước khi ghi manifest (khoảng 14,77B, trần 15B).
  2. `Qwen/Qwen3-8B` làm mốc an toàn (đã chạy với harness qua Kaggle, commit `7d47625`).
  - So hai model bằng `eval_train` trên cùng split theo shop: PA, giây/câu, `failed_at`. Chọn model có PA cao hơn mà tổng thời gian ước cho 500 câu vẫn dưới 6 giờ.
  - Qwen3.5-9B chỉ xét lại nếu đã có image vLLM ≥ 0.17 chạy ổn trên RTX 5090 (cần chặn token CJK).
  - Kiểm tên tham số structured output đúng với vLLM 0.10.1.1 (harness hiện chạy 0.9.2).
- 2026-11-14: user chỉ đạo tạm gác việc đóng gói Docker image sang ngày mai (15/11). Ngày hôm nay (14/11) tập trung cao nhất vào các ticket tối ưu workflow/harness để nâng PA trên public test (hiện đang ở mức 0.251 với 229 câu sai).
- 2026-11-15: claim. User chọn build image mà **không** chạy model thật trên GPU (máy dev chỉ có RTX 4050 6 GB; Docker Engine trong WSL Ubuntu, không có Docker Desktop). Kế hoạch: manifest chọn `qwen3-8b` (model đã cho PA 0,335 trên public), tải weights theo revision ghim, điền `revision`/`sha256`, build image trong WSL, smoke test CPU trong image với `--network none` (import, `GuidedDecodingParams`, `verify_selection`, đường dẫn weights). Phần đo giây/câu, chạy `predict.sh` thật và determinism vẫn chưa kiểm chứng.
- 2026-11-16: image `zaic2026_datamate_dev:final` build được trong WSL (Docker Engine, không GPU), 61,9 GB trên đĩa / 23,9 GB nén. Build từ `/mnt/e` bị treo ở bước chép context (~11 GB, 9p); build từ bản rsync trong `~/zalo-build` (ổ WSL) chạy được: rsync 248 s, build 1 304 s.
  - Smoke test CPU trong image (`--network none`): Python 3.12.11, vLLM 0.10.1.1 import được, `GuidedDecodingParams(json=...)` + `SamplingParams` tạo được, `LLM.generate` có `use_tqdm`, `datamate`/`__main__` import được, tokenizer Qwen3-8B load offline + chat template `enable_thinking=False` OK, resources (`calibrator.json`, `few_shot_pool.jsonl`) có trong image, `python -m datamate --help` khớp tham số trong `predict.sh`.
  - **Bắt được lỗi chặn nộp bài:** `verify_selection` trong image báo sha256 không khớp. Nguyên nhân: `weights_sha256` sắp xếp bằng `sorted(Path)`, trên Windows không phân biệt hoa thường (`config.json` trước `LICENSE`), trên Linux có phân biệt. Sửa: sắp xếp theo chuỗi POSIX tương đối; test `tests/test_manifest_hash.py`. Hash mới tính trên Windows `491148d7…` trùng đúng hash trong image → weights đúng. Manifest đã cập nhật; đang build lại để chạy lại smoke test.
  - Cảnh báo pip khi build: `numpy==2.5.4` của mình ghi đè numpy của base image; `numba 0.61.2` và `opencv-python-headless` đòi `numpy<2.3`. `import vllm` vẫn chạy; chưa biết có đường code nào của vLLM gọi numba khi sinh text không. Chỉ kiểm được khi chạy thật trên GPU.
  - Chưa kiểm chứng: load model và sinh trên GPU Blackwell, giây/câu, chạy đủ public test, determinism. Dự định thuê 1× RTX 5090 (vast.ai, VM) để chạy.
- 2026-11-16 (GPU): máy thuê vast.ai VM, 1× RTX 5090 32 GB (driver 580.95, Docker 28.1, phải cài thêm `nvidia-container-toolkit`), clone nhánh qua deploy key read-only, weights tải lại từ HF theo revision ghim, build image trên máy (100 s). Smoke test CPU trong image qua hết, gồm `verify_selection` với sha256 đầy đủ. Torch 2.7.1+cu128 thấy GPU, capability (12, 0).
  - Lần chạy GPU 1 hỏng: `Numba needs NumPy 2.2 or less. Got NumPy 2.5` (numpy 2.5.4 của `requirements.txt` ghi đè 2.2.6 của base image; numba được vLLM import lúc khởi động engine). Sửa: ràng buộc `numpy>=2.2,<2.3` cho Python < 3.14 (commit 5b02543).
  - Lần chạy GPU 2 hỏng sau khi engine lên: `RunSettings.record()` gọi `asdict` → deep-copy `count_tokens` (method của `VllmJsonModel`) → `cannot pickle 'msgspec.msgpack.Encoder'`. Sửa + test `tests/test_run_settings_record.py` (commit d39ef51). Test đỏ với image cũ, xanh với image mới.
  - Lần chạy GPU 3, lệnh chấm của ban tổ chức (`--network none --shm-size=16g --entrypoint bash`, 1 GPU) trên `biz_101` (40 câu train): 40/40 đúng, PA 1,0 (lạc quan: shop train, few-shot/calibrator làm từ train). 219 s cả lần chạy, load model 79 s, trung vị 2,5 s/câu, tối đa 41 s. Log có `id`, `answer`, `elapsed_ms`, `thinking`, `code` (SQL thật), `output`. Model 15,3 GiB, KV cache 10,5 GiB.
  - Determinism: chạy `biz_101` lần 2 (220 s), `cmp` hai `submission.jsonl`: giống hệt từng byte. Đang chạy đủ public test (1000 câu).
  - Public test đủ 1000 câu với lệnh chấm (1 GPU, `--network none --shm-size=16g`): RUN_EXIT=0, 3 717 s cả lần chạy (load model 79 s), trung bình 3,6 s/câu, trung vị 2,6 s, tối đa 44 s. `submission.jsonl` 1000 dòng, đủ và không trùng `id`; log 1000 bản ghi đủ trường, `elapsed_ms` nguyên không âm. 662 trả lời, 338 abstain. Ước lượng private (~500 câu) khoảng 32 phút, xa trần 6 giờ.
  - Export: `zaic2026_datamate_tvd:final` (linux/amd64, image 37,6 GB), `docker save | pigz` → `zaic2026_datamate_tvd.tar.gz` 23 986 895 099 byte, `.tar` 37 684 512 256 byte, md5 `3153cbeec518393809b40c6893bf0f9a`. Upload lên HF repo private `HoangVuSnape/zaic2026-datamate-submission` (222 s); tải lại trên máy khác + `md5sum -c`: OK.
  - Qwen3.5-9B: bỏ (cần vLLM ≥ 0.17 và sửa adapter; user quyết định giữ Qwen3-8B).
  - Còn lại cho người: đổi quyền truy cập repo HF để ban tổ chức tải được, gửi link + md5 + kích thước `.tar` trước 23:59 16/11; destroy instance vast.ai; xoá deploy key `vast-zalo-deploy`; revoke HF token.
