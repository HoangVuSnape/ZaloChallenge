# Cách đọc một run của `eval_train`

Tài liệu này dành cho việc đọc kết quả của một lần chạy `eval_train` (answer-path). Các đường dẫn đều tính từ thư mục gốc repo.

> Agent Attribution: tài liệu này được viết bởi Claude (Anthropic), theo yêu cầu của người dùng.

## 1. Chạy ở đâu, tên thư mục là gì

Mỗi lần chạy tạo một thư mục trong `data/derived/answer_path_eval/`, tên có dạng:

```
<UTC-timestamp>-<hash>-<tag>
```

Ví dụ: `20261113T053219Z-c00d33db-normalized-cmpfix`. `<tag>` là giá trị của `--tag` (thường là `raw`, `normalized`, hoặc tên thử nghiệm).

## 2. Một thư mục run có những gì

```
<run>/
├── metrics.json        tổng hợp điểm (đọc file này trước)
├── stage_report.json   đếm câu theo bước lỗi, kèm danh sách id
├── progress.log        tóm tắt, một dòng cho mỗi câu
├── run.log             log đầy đủ của tiến trình chạy
├── fingerprint.json    cấu hình model, endpoint, seed, ...
├── questions.jsonl     các câu hỏi đã chạy
├── traces/
│   └── <question_id>.json   chi tiết từng bước của một câu
└── result/
    ├── submission.jsonl     đáp án theo đúng định dạng nộp
    └── logs/
        ├── question_logs.jsonl   log một dòng cho mỗi câu (có SQL và output)
        └── run.json              tóm tắt run (thời gian, cài đặt, số shop)
```

Run đang chạy dở sẽ có `progress.log` và `traces/` nhưng chưa có `metrics.json` và `stage_report.json`. **Run xong khi có `metrics.json`.**

## 3. Đọc theo thứ tự nào

1. **`metrics.json`**: xem điểm.
   - `all.correct`, `all.wrong`, `all.abstain`: số câu đúng, sai, bỏ qua.
   - `all.pa`: điểm theo cách tính của cuộc thi (đúng = +1, sai = −1, bỏ = 0).
   - `non_holdout` và `holdout`: tách riêng theo tập holdout.
   - `all.seconds_per_question`: thời gian trung bình mỗi câu.
2. **`stage_report.json`**: xem câu nào lỗi ở bước nào.
3. **`progress.log`**: đọc nhanh từng câu, mỗi dòng có dạng
   ```
   4/20 q_xxx ok | got 6.8 | ref 6.8
   ```
4. **`traces/<id>.json`**: xem chi tiết một câu cụ thể.
5. **`result/logs/question_logs.jsonl`**: xem SQL và output DuckDB.

## 4. Các trường trong từng file

### `metrics.json`

| Trường | Ý nghĩa |
|---|---|
| `all`, `non_holdout`, `holdout` | Điểm theo tập câu. Mỗi tập có `questions`, `pa`, `correct`, `wrong`, `abstain`, `answer_rate`, `abstain_by_reason`, `unanswerable` (`right`, `wrong`), `seconds_per_question`. |
| `model_load_s` | Thời gian load model. |
| `run` | Tham chiếu tới thư mục run. |
| `failed_at` | Số câu theo từng bước lỗi (cùng nội dung với `stage_report.json`). |
| `mean_ms_per_step` | Thời gian trung bình của từng bước. |

### `stage_report.json`

| Trường | Ý nghĩa |
|---|---|
| `questions` | Tổng số câu. |
| `failed_at` | Với mỗi bước: `count` và `ids` (danh sách id). |
| `reason_kind` | Lý do bỏ qua (abstain), đếm theo loại. |
| `by_answer_type` | Kết quả theo loại đáp án (`number`, `percent`, `table`, ...). |
| `mean_ms_per_step` | Thời gian trung bình của từng bước. |
| `traces` | Đường dẫn tới các file trace. |

### `progress.log`

Mỗi câu một dòng: `i/N <id> <ok|lỗi> | got <đáp án> | ref <đáp án đúng>`. Cuối file có đường dẫn tới thư mục run.

### `traces/<id>.json`

| Trường | Ý nghĩa |
|---|---|
| `id`, `business_id` | Mã câu và mã shop. |
| `question`, `question_raw` | Câu đã đưa vào model; `question_raw` là câu gốc (khi dùng `--normalized`). |
| `as_of_date` | Ngày mốc của câu hỏi. |
| `failed_at` | Bước lỗi (xem mục 5). |
| `points` | +1 đúng, −1 sai, 0 bỏ qua. |
| `submitted` | Đáp án đã nộp. |
| `reference` | Đáp án đúng (có `alias`). |
| `answer_before_calibrator` | Đáp án trước khi calibrator áp dụng (nếu có). |
| `reason`, `reason_kind` | Lý do nếu bỏ qua hoặc lỗi. |
| `timings_ms` | Thời gian: `linking`, `context`, `model`, `execute`, `shop_build`, `total`. |
| `steps` | Chi tiết từng bước, gồm các lần gọi model (prompt, output thô, độ dài) và mục `execute` (SQL và output DuckDB). |

### `result/logs/question_logs.jsonl`

Mỗi dòng là một câu:

| Trường | Ý nghĩa |
|---|---|
| `id`, `question`, `as_of_date`, `business_id` | Thông tin câu hỏi. |
| `thinking` | Nội dung suy luận của model (nếu có, không cắt). |
| `metric_query` | Truy vấn JSON model đã sinh. |
| `code` | **SQL DuckDB đã chạy** (nhiều câu SQL nối bằng `;\n`). |
| `output` | **Giá trị thô DuckDB trả về** (trước khi định dạng). |
| `time_range` | Khoảng thời gian đã dùng. |
| `reason` | Lý do bỏ qua hoặc lỗi. |
| `stage` | Bước lỗi (xem mục 5). |
| `reason_kind` | Loại lý do. |
| `answer` | Đáp án cuối cùng. |
| `elapsed_ms`, `timings_ms`, `shop_build_ms` | Thời gian. |
| `entity_candidates`, `signals`, `context`, `model_output` | Dữ liệu trung gian của từng bước. |
| `model` | Thông tin model. |

Khi câu không chạy được SQL (model trả `unanswerable`, JSON lỗi, ...), `code` và `output` là `null`.

### `result/logs/run.json`

`started_utc`, `model`, `settings`, `few_shot_pool` (số ví dụ), `calibrator`, `questions`, `shops` (trạng thái từng shop), `answers` (số đáp án), `elapsed_s`.

### `result/submission.jsonl`

Mỗi dòng: `{"id": ..., "type": ..., "answer": ...}`. Đây là file nộp, đúng định dạng cuộc thi.

## 5. Bước lỗi (`failed_at` / `stage`) nghĩa là gì

| Giá trị | Nghĩa | Cần xem gì |
|---|---|---|
| `ok` | Đúng. | Không cần xem. |
| `wrong_answer` | Tính ra đáp án nhưng khác đáp án đúng. | So `metric_query` và `code`/`output` với `reference`. |
| `wrong_unanswerable` | Trả `unanswerable` khi đáp án đúng có giá trị, hoặc ngược lại. | Xem `metric_query` và `reason`. |
| `linking` | Không nối được thực thể (khách, sản phẩm) trong câu hỏi. | `entity_candidates`. |
| `model_call` | Request tới model bị lỗi. | `steps` (lỗi HTTP) và `run.log`. |
| `model_output` | Model trả JSON hoặc truy vấn không hợp lệ. | `model_output`, `thinking`. |
| `execute` | Truy vấn không chạy được (cột, khoảng thời gian, ...). | `reason`, `code`. |
| `gold_build` | Không dựng được dữ liệu của shop. | `run.log`, `reason`. |
| `deadline` | Hết thời gian. | `run.json`. |
| `rulebook`, `absence`, `calibrator` | Bị bỏ qua vì luật, thiếu dữ liệu, hoặc calibrator. | `reason`, `reason_kind`. |

## 6. Cách tìm câu lỗi nhanh

- Xem danh sách lỗi theo bước: mở `stage_report.json`, tìm mục `failed_at`.
- Xem một câu cụ thể: mở `traces/<id>.json`.
- Xem SQL của một câu: tìm dòng có `"id": "<id>"` trong `result/logs/question_logs.jsonl`, hoặc mở mục `steps[].execute` trong `traces/<id>.json`.
- Lọc nhanh bằng PowerShell hoặc bash:
  ```bash
  grep -n '"failed_at": "wrong_answer"' data/derived/answer_path_eval/<run>/traces/*.json
  ```

## 7. Chạy lại

Lệnh chạy được lấy từ phần trước của run. Ví dụ smoke20 bản raw:

```bash
uv run python -m scripts.experiments.answer_path.eval_train \
  --split data/derived/splits/question_sets/smoke20_by_type_seed42_test/raw \
  --endpoint https://sublacustrine-preexceptionally-thora.ngrok-free.dev/v1 \
  --few-shot-pool data/derived/answer_path_labels/20261112T135400Z-2873d262/few_shot_pool.jsonl \
  --tag raw-debt
```

Bản normalized: đổi `raw` thành `normalized` trong `--split` và `--tag normalized-debt`.

Các tham số hữu ích:

| Tham số | Dùng để |
|---|---|
| `--endpoint <url>` | Chạy bằng model trên endpoint (Kaggle). Không có thì chạy model local. |
| `--few-shot-pool <file>` | Pool ví dụ few-shot. Nếu thiếu, script báo cảnh báo. |
| `--ids <file>` | Chỉ chạy các id trong file, mỗi dòng một id, dòng bắt đầu bằng `#` là chú thích. |
| `--limit N` | Chỉ chạy N câu đầu. |
| `--business biz_106 biz_109` | Chỉ chạy các shop này. |
| `--tag <tên>` | Hậu tố tên thư mục run. |
| `--out <thư mục>` | Đổi thư mục gốc chứa các run (mặc định `data/derived/answer_path_eval`). |
| `--concurrency N` | Số request song song với endpoint (mặc định 4). |

### Kiểm tra endpoint trước khi chạy

```bash
set -a; . ./.env; set +a
curl -s -o /dev/null -w "%{http_code}\n" -H "Authorization: Bearer $VLLM_API_KEY" https://sublacustrine-preexceptionally-thora.ngrok-free.dev/v1/models
```

Kết quả `200` là endpoint đang chạy. Nếu thấy `ERR_NGROK_3200` thì notebook Kaggle đang tắt.

### Khi chạy bị ngắt giữa chừng

- Script **không có `--resume`**. Chạy lại vào cùng thư mục sẽ ghi đè `submission.jsonl` và `question_logs.jsonl`.
- Muốn chạy lại chỉ các câu lỗi: lấy id từ `stage_report.json` (mục `failed_at`), ghi vào file, rồi thêm `--ids <file>` với `--tag` mới.
- Run mới chỉ có các câu đó. Muốn có điểm đầy đủ, ghép `submission.jsonl` của hai run lại và chấm lại.

## 8. Lỗi thường gặp khi đọc run

- Không có `metrics.json`: run chưa xong hoặc đã bị ngắt. Xem cuối `progress.log` và `run.log`.
- `output` là `null` trong `question_logs.jsonl`: câu không chạy được SQL. Xem `reason` và `stage`.
- Có `progress.log` nhưng không có `traces/`: run bị ngắt rất sớm.
- `ERR_NGROK_3200` trong `run.log`: endpoint tắt giữa chừng.
