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
- [ ] **Chạy thật trên Kaggle T4 x2** và ghi kết quả vào Comments: server có lên không, lỗi gì, VRAM, s/câu trên ~50 câu train.
- [ ] Nếu chạy được: so PA với Qwen3-8B trên cùng tập train; ghi vào `models/manifest.toml` nếu quyết định dùng.

## Ước lượng có host được không (trước khi chạy)

- **VRAM: đủ.** Mỗi T4 ~15 GB × 0,90 = 13,6 GB. Weights fp16 chia 2 ≈ 9,7 GB/GPU. KV chỉ có 8 lớp full attention, 4 KV head × 256: 32 KB/token (16 KB/GPU), 16k token ≈ 256 MB/GPU. Trạng thái GDN fp32 ≈ 50 MB/chuỗi (25 MB/GPU). Còn ~2 GB cache sau activation/CUDA graph: đủ ~8 chuỗi 16k song song, dư cho prompt ~4k.
- **Rủi ro chính: kernel trên Turing (sm_75), chưa ai xác nhận.** (1) Kernel Gated DeltaNet (Triton/FLA) chạy fp16 trên T4: có thể vượt 64 KB shared memory hoặc ra NaN. (2) Attention head_dim 256 trên backend Triton của V1 (đã có báo lỗi shared memory với head_dim 512). (3) Wheel vLLM 0.17 cần driver CUDA đủ mới; notebook cài bằng `uv --torch-backend=auto`.
- **Đánh giá: ~50–60% lên được ngay; nếu lỗi kernel thì phương án là `--enforce-eager`, đổi attention backend, hoặc bỏ T4 (Qwen3.5-4B / llama.cpp GGUF).**

## Comments

- 2026-11-15: mở ticket, viết notebook 03 (chưa chạy trên Kaggle).
