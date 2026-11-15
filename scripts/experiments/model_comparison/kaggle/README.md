# Kaggle: host Qwen3-8B qua ngrok

Dev-only. Dùng để thử model trong lúc phát triển, **không** phải đường inference khi nộp bài (bài nộp chạy offline trong Docker).

| Notebook | Settings | Chạy khi nào |
|---|---|---|
| `01_upload_qwen3_8b_to_kaggle_dataset.ipynb` | Accelerator **None**, Internet **On** | Một lần. Tải từ HF, đẩy lên Kaggle Dataset private. |
| `02_host_qwen3_8b_ngrok.ipynb` | **GPU T4 x2**, Internet **On**, Add Input dataset ở bước 01 | Mỗi lần cần server. |
| `03_host_qwen3_5_9b_ngrok.ipynb` | **GPU T4 x2**, Internet **On**, Add Input dataset ở bước 05 (không có thì tự tải từ HF) | Thử Qwen3.5-9B. **Chưa chạy thật trên T4**; xem mục dưới. |
| `05_upload_qwen3_5_9b_to_kaggle_dataset.ipynb` | Accelerator **None**, Internet **On** | Một lần. Đẩy Qwen3.5-9B (~19 GB, cùng sha với 03) lên dataset private `<username>/qwen3-5-9b`. |

## Qwen3.5-9B (notebook 03, thử nghiệm)

Ticket: `.scratch/answer-path/issues/47-host-qwen3-5-9b-kaggle.md`. Qwen3.5-9B (9,65B tham số, Apache-2.0, HF sha `c2022362…`) có kiến trúc lai Gated DeltaNet + attention nên cần **vLLM ≥ 0.17 (engine V1)**; notebook 02 (vLLM 0.9.2, V0) không load được.

- Tự tải weights từ HF vào `/tmp` (ghim `HF_REVISION`), hoặc dùng dataset Kaggle nào có `model_type == "qwen3_5"`.
- VRAM đủ trên T4 x2 (~9,7 GB weights/GPU). Rủi ro là kernel Triton trên Turing (sm_75) và fp16; cuối notebook có bảng *Nếu lỗi*.
- Dùng chung `NGROK_DOMAIN` với 02 thì chỉ chạy một trong hai cùng lúc.
- Gọi từ máy team: `eval_train ... --endpoint-model qwen3.5-9b --structured structured_outputs` (vLLM mới dùng `structured_outputs` thay `guided_json`; ô test in ra mode đúng).

## Secrets (Add-ons → Secrets, bật cho từng notebook)

| Tên | Lấy ở đâu | Dùng ở |
|---|---|---|
| `KAGGLE_USERNAME`, `KAGGLE_KEY` | kaggle.com → Settings → API → *Create New Token* (file `kaggle.json`) | 01 |
| `HF_TOKEN` (tùy chọn) | huggingface.co → Settings → Access Tokens | 01 |
| `NGROK_TOKEN` | dashboard.ngrok.com → *Your Authtoken* | 02 |
| `NGROK_DOMAIN` | dashboard.ngrok.com → *Domains* → domain tĩnh miễn phí | 02 |
| `VLLM_API_KEY` | tự đặt chuỗi ngẫu nhiên, gửi riêng cho team | 02 |

Không commit các giá trị này.

## Đẩy model lên Kaggle Dataset

1. Tạo notebook mới trên Kaggle → *File → Import Notebook* → chọn file `01_...ipynb`.
2. Bật Internet, thêm secrets, *Run All*. Notebook tải ~16 GB về `/tmp` bằng `hf_transfer` rồi `kagglehub.dataset_upload` lên `<username>/qwen3-8b`. Mọi thứ chạy trong mạng của Kaggle nên chỉ mất vài phút, không tốn băng thông nhà bạn.
3. Đợi trang dataset xử lý xong. Chia sẻ cho team: dataset → *Settings → Sharing*.
4. File `PROVENANCE.json` trong dataset ghi commit sha của HF, dùng để điền `models/manifest.toml`.

Cách nhanh hơn nữa: tìm Qwen3 trên **Kaggle Models** (tab *Models*, gõ "Qwen3"). Nếu đã có bản Transformers 8B chính chủ thì *Add Input* thẳng, khỏi cần bước 01. Notebook 02 tự tìm thư mục có `config.json` + `*.safetensors` trong `/kaggle/input`.

## Host

1. Import `02_...ipynb`, chọn GPU T4 x2, Add Input dataset, bật secrets.
2. Chạy thử: *Run All* (interactive). Mất vài phút cài vLLM và load model.
3. Chạy lâu: *Save Version → Save & Run All (Commit)*. Server sống tới ~11.5 giờ, không cần mở tab.

Team gọi:

```python
from openai import OpenAI
client = OpenAI(base_url="https://<NGROK_DOMAIN>/v1", api_key="<VLLM_API_KEY>",
                default_headers={"ngrok-skip-browser-warning": "1"})
r = client.chat.completions.create(
    model="qwen3-8b", temperature=0, max_tokens=1024,
    messages=[{"role": "user", "content": "..."}],
    # True bật thinking; server không có reasoning parser nên phần <think>...</think> nằm trong content
    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
)
```

## Lỗi hay gặp

- **Mọi câu `model_output (invalid_query)`, output là markdown ```` ```json ```` không đúng schema**: server đang bật `--reasoning-parser`. Với vLLM 0.9.x, schema chỉ được ép sau `</think>`, mà khi `enable_thinking=false` model không sinh thẻ đó. Notebook 02 không còn bật parser này; đừng thêm lại.
- **CPU ~100%, GPU 0%, client `TimeoutError` rồi retry; `vllm.log` có `xgrammar does not support ... Falling back`**: vLLM đã chuyển sang outlines, backend này biên dịch schema trên một luồng CPU. Notebook ép `--guided-decoding-backend xgrammar` (kèm `--guided-decoding-disable-fallback` nếu bản vLLM có flag này), và code đã bỏ các keyword xgrammar không hỗ trợ khỏi schema (`decoding_schema`). Ô test của notebook báo lỗi nếu log còn dòng `Falling back`.

- **OOM khi load**: giảm `MAX_MODEL_LEN` (16384 → 8192) hoặc `GPU_MEM_UTIL`.
- **vLLM báo GPU không hỗ trợ**: T4 là compute capability 7.5. Notebook ghim `vllm==0.9.2` và `VLLM_USE_V1=0`; bản vLLM mới hơn có thể đã bỏ Turing.
- **`No matching distribution found for vllm==0.9.2`**: kernel Kaggle là Python 3.13, vLLM 0.9.x chỉ có wheel cho <3.13. Notebook cài vLLM vào venv Python 3.12 ở `/tmp/vllm-env` bằng `uv` và chạy server bằng python của venv đó.
- **ngrok `ERR_NGROK_108`** (đã có agent online): bản free chỉ 1 agent; tắt session cũ trước.
- **Gọi API bị 401**: sai `VLLM_API_KEY`.
- **502 / offline**: session Kaggle đã chết; URL vẫn giữ, chạy lại notebook là sống lại.
