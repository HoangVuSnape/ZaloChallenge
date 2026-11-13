# scripts/experiments/answer_path/

Công cụ dev cho đường trả lời metric query ([ADR 0004](../../../docs/adr/0004_metric_query_ir_answer_path.md)). Chạy từ gốc repo dưới dạng module. Output nằm dưới `data/derived/` (git-ignored).

| File | Việc |
|---|---|
| `make_splits.py` | Tách train thành train / valid / test theo shop, khoá lại (seed 42, 43) |
| `eval_train.py` | Chạy đúng `datamate.runtime.run` của `predict.sh` trên một split rồi chấm với `answers.jsonl` |
| `remote_model.py` | Client gọi model host qua HTTP kiểu OpenAI (chỉ dùng khi dev) |
| `label_train_queries.py`, `export_few_shot_pool.py`, `fit_calibrator.py` | Gán nhãn metric query (ticket 09), pool few-shot (10), calibrator (13) |

## 1. Split đã khoá

```bash
python -m scripts.experiments.answer_path.make_splits
```

Lệnh này tạo `data/derived/splits/seed42/{train,valid,test}/` và `seed43/...`. Mỗi folder có đúng cấu trúc `/data` mà `predict.sh` đọc. Danh sách shop của từng seed nằm ở `splits/seed<N>.json` và đã được commit; các file trong folder là chỉ đọc. Nếu folder bị sửa, lần chạy lại sẽ dừng và báo lỗi.

## 2. Chạy thử với model host (ví dụ Qwen3-8B trên Kaggle)

Model chỉ nhận prompt và JSON schema của từng câu. Gold, DuckDB, SQL và việc chấm điểm đều chạy trên máy local.

**Phía server:** notebook `scripts/experiments/model_comparison/kaggle/02_host_qwen3_8b_ngrok.ipynb` (vLLM 0.9.2 trên T4 x2, phục vụ tên model `qwen3-8b`, tunnel ngrok tĩnh). Cách bật xem README trong thư mục đó.

**Phía local:** đặt `VLLM_API_KEY=...` trong `.env` ở gốc repo (file này đã được git-ignore; biến môi trường sẽ được ưu tiên nếu có), rồi chạy:

```bash
python -m scripts.experiments.answer_path.eval_train \
  --split data/derived/splits/seed42/test \
  --endpoint https://<ngrok-domain>/v1
```

Trước khi bắt đầu, script gọi `GET /v1/models` một lần. Nếu tunnel offline (`ERR_NGROK_3200`), key sai (401) hoặc server không phục vụ tên model mặc định `qwen3-8b` (đổi bằng `--endpoint-model`), script dừng ngay và báo lý do. Như vậy cả split không bị abstain hàng loạt chỉ vì lỗi kết nối.

Các tuỳ chọn hay dùng:

| Tuỳ chọn | Ý nghĩa |
|---|---|
| `--business biz_130 --limit 20` | Chạy thử một phần nhỏ trước |
| `--structured guided_json` | Mặc định, cho vLLM. Server khác thì dùng `response_format`; vLLM mới thì dùng `structured_outputs`; `none` là không ràng buộc |
| `--no-logprobs` | Dùng khi server từ chối `logprobs: true` |
| `--k 3 --concurrency 3` | Self-consistency: 3 request mỗi câu, gửi song song |
| `--few-shot-pool <pool.jsonl>` | Pool few-shot. Phải dựng **chỉ từ split train** (`export_few_shot_pool --split data/derived/splits/seed42/train`) để không lộ câu của valid/test |

Mỗi request: một message `user` (prompt ~2 000 token), `temperature 0`, `seed 0`, `chat_template_kwargs.enable_thinking=false`, kèm schema. Lỗi mạng và các mã 408/429/5xx được thử lại tối đa 3 lần; lỗi khác thì câu đó abstain và câu sau vẫn chạy.

**Output** nằm ở `data/derived/answer_path_eval/<run>/`:

| File | Nội dung |
|---|---|
| `stage_report.json` | **Xem file này trước.** Đếm số câu theo `failed_at` (kèm danh sách id), theo `reason_kind` và theo kiểu đáp án; thời gian trung bình mỗi bước (`linking`, `context`, `model`, `execute`). Vẫn được ghi kể cả khi run bị dừng giữa chừng |
| `traces/<id>.json` | Toàn bộ một câu: câu hỏi, `failed_at`, đáp án nộp và đáp án chuẩn; ứng viên entity; context (token, phần bị cắt, few-shot); **prompt, schema và output thô của model**, kèm các lượt HTTP (status, số lần thử lại, response thô); `thinking`; metric query; khoảng thời gian; SQL; kết quả thô; tín hiệu calibrator; thời gian từng bước |
| `metrics.json` | PA, số đúng/sai/abstain, abstain theo lý do, giây/câu, `failed_at`. Dùng phần `all`; phần `holdout` là holdout cũ của Phase 1 |
| `progress.log` | Tiến độ theo shop, và mọi câu không đúng ngay khi vừa chạy xong |
| `questions.jsonl` | Một dòng mỗi câu: điểm, `stage`, `timings_ms` (đầu vào của `fit_calibrator`) |
| `result/` | `submission.jsonl` và `logs/question_logs.jsonl`, đúng như `predict.sh` ghi |
| `fingerprint.json` | Model, endpoint, tham số, split, sha256 của catalog |

**`failed_at`: câu hỏng ở bước nào**

| Giá trị | Nghĩa | Xem trong trace |
|---|---|---|
| `ok` | Đúng | |
| `wrong_answer` | Có đáp án nhưng sai | `metric_query` (model chọn sai measure/filter/thời gian?), `execute.sql` và `output` (gold hay luật sai?) |
| `wrong_unanswerable` | Trả `unanswerable` sai, hoặc ngược lại | `metric_query`, `reason` |
| `linking` | Entity không link được hoặc mơ hồ | `steps.linking.candidates` |
| `model_call` | Request lên model lỗi (mạng, timeout, HTTP) | `steps.model.calls[].http` |
| `model_output` | Model trả JSON / query / mốc thời gian không hợp lệ | `steps.model.calls[].output`, `reason` |
| `rulebook` | Luật trong rulebook bị đổi hoặc thiếu | `reason` |
| `absence` | Chưa xác lập được là dữ liệu thiếu | `reason` |
| `execute` | SQL lỗi, kết quả rỗng, ngoài khoảng dữ liệu... | `execute.sql`, `reason` |
| `gold_build` | Không dựng được gold của shop | `reason` |
| `calibrator` | Calibrator chặn vì P(đúng) thấp | `steps.calibrator`, `answer_before_calibrator` |
| `deadline` | Hết thời gian | |

## 3. Chạy thử không cần model

Dùng server giả, câu nào cũng trả "doanh thu tháng này", để kiểm tra phần nối dây:

```bash
python -m scripts.experiments.tests.fake_openai_server --port 8765
python -m scripts.experiments.answer_path.eval_train --split data/derived/splits/seed42/test \
  --endpoint http://127.0.0.1:8765/v1 --business biz_130 --limit 20
```

Hầu hết câu sẽ sai, vì model giả chỉ biết một câu trả lời. Mục đích là xem file output và log được ghi đủ.
