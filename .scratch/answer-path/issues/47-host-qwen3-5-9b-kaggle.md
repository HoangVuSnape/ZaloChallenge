# 47: Notebook Kaggle host Qwen3.5-9B qua ngrok (thử trên T4 x2)

**Type:** prototype
**Status:** claimed
**Blocked by:** —
**Effort:** S

## Vì sao

Muốn so Qwen3.5-9B với Qwen3-8B trên đường trả lời. Notebook `02_host_qwen3_8b_ngrok.ipynb` không dùng lại được:
Qwen3.5-9B (`Qwen3_5ForConditionalGeneration`, 24 lớp Gated DeltaNet + 8 lớp full attention, có vision encoder)
cần vLLM ≥ 0.17, trong khi notebook 02 ghim vLLM 0.9.2 + engine V0 để chạy trên T4.

Model hợp luật: 9,65B tham số (19,3 GB bf16), Apache-2.0, HF `Qwen/Qwen3.5-9B` sha `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, sửa lần cuối 2026-03-02.

## Phạm vi

Chỉ `scripts/experiments/model_comparison/kaggle/`. Không đụng `src/`, `predict.sh`, Docker.

## Cần làm

- [x] Notebook `03_host_qwen3_5_9b_ngrok.ipynb`: vLLM 0.17.x (engine V1) trong venv Python 3.12, fp16, TP=2, tắt vision encoder, cache trạng thái GDN fp32, structured outputs xgrammar, tự dò flag theo bản vLLM đã cài.
- [x] Ô test: chat thường (kiểm output không phải rác fp16) + JSON đúng schema qua `structured_outputs`.
- [x] README kaggle: thêm mục Qwen3.5-9B, cách gọi từ `eval_train` (`--endpoint-model qwen3.5-9b --structured structured_outputs`).
- [x] Notebook `05_upload_qwen3_5_9b_to_kaggle_dataset.ipynb`: tải từ HF theo sha ghim, kiểm đủ 4 shard + tokenizer/chat template, ghi `PROVENANCE.json` (9.653.104.368 tham số, tạo 2026-02-27, Apache-2.0), đẩy lên dataset private `<username>/qwen3-5-9b`.
- [ ] Chạy notebook 05 trên Kaggle, rồi Add Input dataset vào notebook 03.
- [ ] **Chạy thật trên Kaggle T4 x2** và ghi kết quả vào Comments: server có lên không, lỗi gì, VRAM, s/câu trên ~50 câu train.
- [ ] Nếu chạy được: so PA với Qwen3-8B trên cùng tập train; ghi vào `models/manifest.toml` nếu quyết định dùng.

## Ước lượng có host được không (trước khi chạy)

- **VRAM: đủ.** Mỗi T4 ~15 GB × 0,90 = 13,6 GB. Weights fp16 chia 2 ≈ 9,7 GB/GPU. KV chỉ có 8 lớp full attention, 4 KV head × 256: 32 KB/token (16 KB/GPU), 16k token ≈ 256 MB/GPU. Trạng thái GDN fp32 ≈ 50 MB/chuỗi (25 MB/GPU). Còn ~2 GB cache sau activation/CUDA graph: đủ ~8 chuỗi 16k song song, dư cho prompt ~4k.
- **Rủi ro chính: kernel trên Turing (sm_75), chưa ai xác nhận.** (1) Kernel Gated DeltaNet (Triton/FLA) chạy fp16 trên T4: có thể vượt 64 KB shared memory hoặc ra NaN. (2) Attention head_dim 256 trên backend Triton của V1 (đã có báo lỗi shared memory với head_dim 512). (3) Wheel vLLM 0.17 cần driver CUDA đủ mới; notebook cài bằng `uv --torch-backend=auto`.
- **Đánh giá: ~50–60% lên được ngay; nếu lỗi kernel thì phương án là `--enforce-eager`, đổi attention backend, hoặc bỏ T4 (Qwen3.5-4B / llama.cpp GGUF).**

## Comments

- 2026-11-15: mở ticket, viết notebook 03 (chưa chạy trên Kaggle).
- 2026-11-15: lần chạy 1 trên Kaggle (T4 x2, driver 580.178.04, CUDA 13.0) hỏng trước khi server lên: `--torch-backend=auto` chọn torch 2.10.0+cu130, nhưng wheel vLLM 0.17.1 trên PyPI build với CUDA 12.9 → `ImportError: libcudart.so.12`. Ô kiểm `AutoConfig.for_model('qwen3_5')` báo lỗi là kiểm sai: vLLM 0.17.1 đòi `transformers<5` (cài 4.57.6) và tự có `Qwen3_5Config`. Sửa: ghim `TORCH_BACKEND = "cu129"`, `uv venv --clear`, kiểm `import vllm._C` và `vllm.transformers_utils.configs.Qwen3_5Config`. Dataset `qwen3-5-9b` (notebook 05) đã upload và gắn vào notebook 03 được.
- 2026-11-15: lần chạy 2: cài đặt qua, model load tới bước khởi tạo engine. Engine chết vì vLLM tự chọn FLASHINFER, JIT-compile kernel decode head_dim 256 fp16 và hỏng ở bước link: `/usr/bin/ld: cannot find -lcuda`. Sửa: mặc định `--attention-backend TRITON_ATTN` (0.17.1 đã bỏ biến `VLLM_ATTENTION_BACKEND`), `VLLM_USE_FLASHINFER_SAMPLER=0`, thêm symlink `libcuda.so` vào `LIBRARY_PATH` để phòng hờ. Chưa tới phần kernel Gated DeltaNet.
- 2026-11-15: lần chạy 3: server LÊN được (`/health` 200 qua ngrok, TRITON_ATTN). Request đầu tiên (ô test) chạy rất lâu rồi trả 500 `EngineCore encountered an issue`; ngrok sau đó báo `ERR_NGROK_8012` (vLLM chết). Engine chết ở forward đầu tiên: nghi kernel Triton (GDN hoặc attention head_dim 256) trên sm_75. Đang chờ traceback trong `vllm.log`. Ô test đã thêm `timeout=900, max_retries=0` và kiểm `server.poll()`.
  - Log đầy đủ: khởi động OK (load weights 173 s, 8,46 GiB/GPU; torch.compile 60 s; KV cache 3,64 GiB = 59.136 token, concurrency 12,9× ở 16k; CUDA graph 16 s; tổng ~7 phút). Request đầu (41 token prompt, không ép JSON) làm worker im 300 s rồi `TimeoutError: RPC call to sample_tokens timed out` (`VLLM_EXECUTE_MODEL_TIMEOUT_SECONDS` mặc định 300). Không có traceback trong worker → không phải crash kernel; hoặc Triton JIT/autotune kernel GDN cho đường prefill thật (profile run chưa chạm), hoặc deadlock giữa 2 rank TP (P2P không có, custom all-reduce tắt, async scheduling đang bật).
  - Sửa: `STEP_TIMEOUT_S = 1800`, `TRITON_CACHE_DIR=/tmp/triton-cache`, biến `ASYNC_SCHED`, ô warmup localhost mới in GPU util + CPU từng tiến trình mỗi 30 s và `py-spy dump` worker từ phút 3 để phân biệt biên dịch / kẹt GPU / deadlock. API key chuyển sang env `VLLM_API_KEY` (log cũ in key ra dòng `non-default args`).
- 2026-11-15: lần chạy 4: **Qwen3.5-9B trả lời đúng trên T4 x2** (fp16 không ra rác). Warmup: GPU 0%, worker 20–70% CPU, Kaggle báo CPU ~296%, VRAM tăng dần 13,56 → 13,73 GiB = Triton biên dịch kernel lần đầu (mất vài phút, mỗi phiên một lần). Chat 41 → 123 token: 170 s (còn biên dịch). JSON 34 → 256 token: 32,9 s ≈ 7,8 token/s, nhưng output hỏng: sau `"time":` toàn khoảng trắng tới hết `max_tokens` (grammar xgrammar cho phép whitespace tùy ý). Sửa: `disable_any_whitespace=True` trong `--structured-outputs-config`, test JSON `max_tokens=1024` + kiểm `finish_reason`. Chưa có tốc độ ổn định (chạy lại ô test lần 2 để đo). Ghi chú: T4 chỉ dùng để dev; máy chấm là 2× RTX 5090 (bf16, sm_120) theo `Docker_guideline.md`.
- 2026-11-16: **lượt public test v3 (1.000 câu, 2 Kaggle) không hợp lệ: schema không được ép.**
  - Chạy với `--structured guided_json` (mặc định của `public_shards`). vLLM 0.17 **lặng lẽ bỏ qua `guided_json`**: test với schema `{"code": int}` vẫn ra bài thơ; `response_format` (json_schema) thì ra `{"code": 0}` đúng schema.
  - Hậu quả: model trả JSON sai hình (lồng `output` thành object, `time.kind` bịa như `week_mon`, thiếu khoá). Kết quả: 459 câu trả lời trên 1.000, gồm 218 `invalid_query`, 64 `execute` lỗi `TypeError: unhashable type: 'dict'`, 133 `entity_not_linked` (model đặt tên nhóm hàng vào filter `mat_hang`). Lượt 8B v2 có 636 câu `ok`.
  - Lưu tại `data/derived/public_test_shards_v3_q35_9b/` (không nộp).
  - Chạy lại toàn bộ với `--structured response_format`: `data/derived/public_test_shards_v4_q35_9b_rf/`.
  - Cần sửa sau: (1) mặc định `--structured` không được là `guided_json` khi dùng vLLM ≥ 0.12; (2) `execute` không được văng `TypeError` khi model trả object ở chỗ cần chuỗi, mà phải ra `invalid_query` để vòng sửa xử lý.
- 2026-11-16: **lượt v4 (`--structured response_format`) dừng giữa chừng: cả 2 tunnel ngrok offline (`ERR_NGROK_3200`)** sau khoảng 50 phút. 259 câu tới được model, 633 câu lỗi `model_call` (shard 1 dừng ở câu 383/491). Chạy lại `run --shard N` sẽ tự hỏi lại các câu lỗi `model_call` và các câu chưa chạy.
  - Trên 259 câu đó, số câu `ok`: 9B v4 = 181, 9B v3 (guided, schema không ép) = 151, 8B v2 = 191. 193 câu v4 ra đáp án giống hệt v2.
  - Ép schema thật thì 9B hết lỗi cấu trúc (`model_output` 56 → 21, `linking` 27 → 0), nhưng chưa trả lời nhiều hơn 8B. Không có đáp án public nên không biết câu nào đúng hơn; bài nộp vẫn giữ 8B v2 (0,335) trừ khi lượt đủ 1.000 câu cho thấy khác biệt rõ.
- 2026-11-16: **quyết định (người dùng): bỏ lượt 9B, giữ Qwen3-8B.** Không chạy nốt 633 câu v4. Bài nộp public giữ `data/derived/public_test_shards_v2/merged_calibrated/submission.jsonl` (0,335). Ticket để lại cho sau 16/11.
