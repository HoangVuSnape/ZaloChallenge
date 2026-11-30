# scripts/experiments/answer_path/

Công cụ dev cho đường trả lời metric query ([ADR 0004](../../../docs/adr/0004_metric_query_ir_answer_path.md)). Chạy từ gốc repo dưới dạng module. Output nằm dưới `data/derived/` (git-ignored).

| File | Việc |
|---|---|
| `make_splits.py` | Tách train thành train / valid / test theo shop, khoá lại (seed 42, 43) |
| `make_type_splits.py` | Tách theo câu, cân bằng theo `type` của đáp án, khoá lại (seed 42, 43) |
| `pick_questions.py` | Chọn một bộ id nhỏ cố định (ví dụ 20 câu) để các lượt chạy so sánh hỏi đúng cùng câu |
| `compare_runs.py` | So sánh hai lượt `eval_train` theo từng id (ví dụ câu gốc với `normalized_question`) |
| `eval_train.py` | Chạy đúng `datamate.runtime.run` của `predict.sh` trên một split rồi chấm với `answers.jsonl` |
| `remote_model.py` | Client gọi model host qua HTTP kiểu OpenAI (chỉ dùng khi dev) |
| `label_train_queries.py`, `export_few_shot_pool.py`, `fit_calibrator.py` | Gán nhãn metric query (ticket 09), pool few-shot (10), calibrator (13) |

## 1. Split đã khoá

```bash
python -m scripts.experiments.answer_path.make_splits
```

Lệnh này tạo `data/derived/splits/seed42/{train,valid,test}/` và `seed43/...`. Mỗi folder có đúng cấu trúc `/data` mà `predict.sh` đọc. Danh sách shop của từng seed nằm ở `splits/seed<N>.json` và đã được commit; các file trong folder là chỉ đọc. Nếu folder bị sửa, lần chạy lại sẽ dừng và báo lỗi.

### Split cân bằng theo type

`make_splits` tách theo shop, nên các type hiếm rơi vào test hoàn toàn do may rủi: train chỉ có 19 câu `table` và 23 câu `boolean`. `make_type_splits` tách theo **từng câu**, phân tầng theo `type` của đáp án. Mỗi type có quota riêng cho test và valid: mặc định là 15%, nhưng ít nhất 5 câu, và train luôn giữ lại ít nhất 5 câu của type đó.

```bash
python -m scripts.experiments.answer_path.make_type_splits --stats        # in thống kê và quota, không ghi gì
python -m scripts.experiments.answer_path.make_type_splits                # seed 42, 43
python -m scripts.experiments.answer_path.make_type_splits --seeds 44 --test-quota table=8 boolean=8
```

| type | tổng | train | valid | test |
|---|---|---|---|---|
| number | 1884 | 1318 | 283 | 283 |
| percent | 578 | 404 | 87 | 87 |
| list | 193 | 135 | 29 | 29 |
| date | 145 | 101 | 22 | 22 |
| string | 88 | 62 | 13 | 13 |
| unanswerable | 70 | 50 | 10 | 10 |
| boolean | 23 | 13 | 5 | 5 |
| table | 19 | 9 | 5 | 5 |
| **tổng** | 3000 | 2092 | 454 | 454 |

- Output nằm ở `data/derived/splits/by_type/seed<N>/{train,valid,test}/`, cùng cấu trúc `/data` và cùng cơ chế khoá (chỉ đọc, `SPLIT.json`).
- Danh sách id câu của từng phần được lưu trong `splits/by_type/seed<N>.json` (commit lên git), kèm quota và tham số đã dùng. Seed nào đã khoá thì không bị bốc lại; nếu chạy lại với quota khác, script dừng và yêu cầu dùng seed khác.
- **Đánh đổi:** câu của một shop nằm rải ở cả ba phần, trong khi test thật là những shop chưa từng gặp. Vì vậy điểm trên split này có thể cao hơn thực tế một chút, ở chỗ nào model hay calibrator học theo shop. Muốn đo việc tổng quát sang shop mới thì dùng split theo shop ở trên. Few-shot pool vẫn phải dựng từ `train` của cùng split.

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

**Theo dõi tiến độ.** Terminal in mỗi dòng kèm giờ: shop nào đang dựng gold, câu thứ mấy trên tổng, câu đó đang ở bước nào (`step linking`, `step context`, `step model: ... waiting`, `step execute`), từng lượt HTTP (status, số giây, số token), kết quả từng câu (`failed_at`, đáp án, đáp án chuẩn). Nếu quá 30 giây không có dòng mới, terminal in `still waiting N s since: <bước cuối>`, nên biết ngay đang đứng ở đâu (đổi ngưỡng bằng `--stall-s`). `--verbose` in luôn cả prompt, output thô và SQL ra terminal.

**Output** nằm ở `data/derived/answer_path_eval/<run>/`:

| File | Nội dung |
|---|---|
| `run.log` | **Log đầy đủ toàn bộ quá trình**, không cắt bớt: mọi dòng terminal, cộng thêm ứng viên entity, kích thước context, từng prompt, output thô của model, metric query, SQL và kết quả, từng lượt HTTP và lượt thử lại, traceback lỗi, và chỗ dừng nếu bạn Ctrl+C. File được ghi liên tục trong lúc chạy, nên có thể mở ra xem giữa chừng |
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

### So sánh câu gốc với `normalized_question` trên cùng 20 câu

Bộ 20 id đã chọn sẵn và commit tại `question_sets/smoke20_by_type_seed42_test.txt`, lấy từ `by_type/seed42/test`. Bộ này phủ đủ 8 type và chỉ nằm trong 3 shop (biz_106, biz_109, biz_112), nên gold chỉ phải dựng 3 lần. 16/20 câu có `normalized_question` khác câu gốc.

Data đã được tách thành hai folder. Cả hai có cùng 20 id theo cùng thứ tự, cùng `answers.jsonl`, `rulebook.md`, `calendar.csv` và `data/` của 3 shop; chỉ khác chữ trong `questions.jsonl`:

| Folder | `question` trong `questions.jsonl` |
|---|---|
| `data/derived/splits/question_sets/smoke20_by_type_seed42_test/raw/` | Câu gốc |
| `data/derived/splits/question_sets/smoke20_by_type_seed42_test/normalized/` | `normalized_question` của cùng id, lấy từ `reference_questions/20261112T090019Z-1a14c438.../questions.jsonl` |

Dựng lại (hoặc kiểm tra) hai folder:

```bash
python -m scripts.experiments.answer_path.pick_questions --split data/derived/splits/by_type/seed42/test \
  --normalized data/derived/reference_questions/20261112T090019Z-1a14c438024c49e9b74050589b7391a2/questions.jsonl \
  --name smoke20_by_type_seed42_test
```

Chạy mỗi bản bằng cách trỏ `--split` vào folder tương ứng, rồi so sánh:

```bash
SET=data/derived/splits/question_sets/smoke20_by_type_seed42_test
python -m scripts.experiments.answer_path.eval_train --split $SET/raw --endpoint https://<ngrok-domain>/v1 --tag raw
python -m scripts.experiments.answer_path.eval_train --split $SET/normalized --endpoint https://<ngrok-domain>/v1 --tag normalized
python -m scripts.experiments.answer_path.compare_runs data/derived/answer_path_eval/<run>-raw data/derived/answer_path_eval/<run>-normalized
```

- Vì file id đã khoá, chạy lại script sẽ đọc đúng 20 id cũ và kiểm tra sha256 của hai folder; `--force` thì chọn lại từ đầu. Mỗi folder có `SPLIT.json` ghi `question_text` (`question` hay `normalized_question`) và split nguồn.
- Không cần tách sẵn thì `eval_train` cũng có `--ids <file>` (chạy đúng các id trong file) và `--normalized <questions.jsonl>` (thay `question` bằng `normalized_question` ngay lúc chạy, câu gốc giữ ở `question_raw` trong trace).
- `compare_runs` ghi `compare.md` và `compare.json` vào `data/derived/answer_path_eval/compare/<A>__vs__<B>/`. Nội dung gồm điểm và số đúng/sai/abstain của từng bản, bản nào thắng ở từng câu, điểm theo type, và một bảng theo id: chữ mỗi bản đọc, đáp án mỗi bản, đáp án chuẩn, `failed_at`, metric query giống hay khác.
- Muốn chọn bộ khác thì dùng `pick_questions.py --split ... --normalized ... --n 20 --name <tên>`. File đã có thì không bị ghi đè.
- **Lưu ý:** `normalized_question` trong file này do một model lớn viết lại offline. Lúc nộp bài, runtime không có sẵn bản này. Vì vậy bản 2 cho biết chuẩn hoá câu hỏi giúp được tối đa bao nhiêu, chưa phải điểm thật của hệ thống.

## 3. Chạy thử không cần model

Dùng server giả, câu nào cũng trả "doanh thu tháng này", để kiểm tra phần nối dây:

```bash
python -m scripts.experiments.tests.fake_openai_server --port 8765
python -m scripts.experiments.answer_path.eval_train --split data/derived/splits/seed42/test \
  --endpoint http://127.0.0.1:8765/v1 --business biz_130 --limit 20
```

Hầu hết câu sẽ sai, vì model giả chỉ biết một câu trả lời. Mục đích là xem file output và log được ghi đủ.
