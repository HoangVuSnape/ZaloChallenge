---
id: "09_phase_1_reference_generation"
title: "Phase 1 development reference generation"
category: "experiments"
status: "development"
last_updated: "2026-11-09"
author: "OpenAI Codex"
model: "openai-codex/gpt-6.1-terra"
role: "Implementation engineer"
tags: [phase-1, normalization, provenance, train-only]
---

# Hướng dẫn tạo câu hỏi chuẩn hóa tham chiếu

Script `scripts/experiments/question_preprocessing/reference_questions.py` đọc câu hỏi train, gửi từng câu đủ điều kiện tới OpenRouter và lưu đề xuất chuẩn hóa để người trong nhóm đối chiếu, duyệt. Đây là **công cụ phát triển chạy online**, không phải pipeline inference trong Docker. Các đề xuất mặc định là `unreviewed`, chưa phải nhãn đã được duyệt.

Pipeline dùng LangChain để ghép prompt và parse response theo schema Pydantic, sau đó kiểm tra các span so với câu gốc. Validation diễn ra **sau** khi model trả lời, không phải structured decoding bắt buộc từ provider; response không hợp lệ không được commit thành đề xuất. LangChain tracing được tắt cho các prompt này.

> [!WARNING] **Phạm vi dữ liệu**
> - Chỉ tạo đề xuất từ câu hỏi train của business development; không dùng câu hỏi public/private test hoặc `answers.jsonl`.
> - Không gửi hoặc duyệt câu hỏi của sáu business holdout. Danh sách và lý do nằm trong [holdout manifest](08_phase_1_evaluation_holdout.md). `sequential` tự bỏ qua; `business` từ chối nếu chọn nhầm holdout.
> - Câu hỏi được gửi tới OpenRouter và provider được chọn. Provider miễn phí có thể lưu hoặc sử dụng prompt/response để huấn luyện; kiểm tra chính sách dữ liệu trước khi chạy.
> - Không commit dữ liệu, output, prompt, response hoặc API key. Dữ liệu dưới `data/phase1_reference_questions/` được git-ignore.

## 1. Chuẩn bị

Chạy các lệnh từ thư mục gốc repository. Cần có `uv`, môi trường Python phù hợp với `pyproject.toml`, dữ liệu `data/train/train/questions.jsonl` đúng phiên bản đã chốt, kết nối mạng và OpenRouter API key.

```bash
uv sync --group dev
```

Đặt `OPENROUTER_API_KEY` trong file `.env` cục bộ; không đưa giá trị key vào tài liệu, commit hoặc log. Ví dụ bên dưới dùng `uv run --env-file .env` để nạp biến vào tiến trình. Script không tự đọc `.env`. Nếu key đã có trong environment, có thể bỏ `--env-file .env`.

Xem đầy đủ các option:

```bash
uv run python -m scripts.experiments.question_preprocessing.reference_questions --help
```

## 2. Chạy thử một tập mẫu

Lệnh sau chọn 10 câu từ toàn bộ tập development, dùng danh sách fallback mặc định và ghi file đối chiếu `sample_10.jsonl`:

```bash
uv run --env-file .env python -m scripts.experiments.question_preprocessing.reference_questions \
  --mode sequential --fallback \
  --sample 10 --seed 42 --output-file sample_10.jsonl
```

Khi bắt đầu, script in `Run directory: ...`; **lưu lại đường dẫn này** để xem kết quả hoặc chạy tiếp. Mỗi câu được xử lý tuần tự và script in tiến độ dạng `1/10`, `2/10`...

`--sample 10` chọn đúng 10 câu sau khi lọc business và holdout. Cùng dữ liệu, kích thước và seed sẽ chọn cùng tập câu; các câu được xử lý theo thứ tự file gốc, không theo thứ tự ngẫu nhiên. Seed mặc định là `0`; số mẫu phải dương và không lớn hơn số câu đủ điều kiện.

Muốn xử lý **10 câu đầu tiên** thay vì lấy mẫu, dùng `--limit 10`. Không dùng `--sample` và `--limit` cùng lúc.

## 3. Chọn phạm vi và model

### Toàn bộ development hoặc business cụ thể

```bash
# Toàn bộ câu development theo thứ tự file gốc.
uv run --env-file .env python -m scripts.experiments.question_preprocessing.reference_questions \
  --mode sequential --fallback

# Chỉ câu thuộc các business được chọn, vẫn theo thứ tự file gốc.
uv run --env-file .env python -m scripts.experiments.question_preprocessing.reference_questions \
  --mode business --businesses biz_101 biz_102 --fallback --limit 3
```

Có thể dùng `--sample N --seed S` với cả hai chế độ. Ở chế độ `business`, việc lấy mẫu diễn ra sau khi lọc business; nếu chỉ định business holdout, script dừng trước khi gọi model.

### Một model hoặc danh sách fallback

Chọn **một** trong ba option:

| Option | Hành vi |
|---|---|
| `--model MODEL` | Chỉ gọi model được chỉ định; không tự chuyển sang model khác. |
| `--fallback` | Thử lần lượt danh sách mặc định: `liquid/lfm-3-1.7b:free`, `liquid/lfm-2.5-2.6b:free`, `nvidia/nemotron-3.5-super-vl:free`. |
| `--models MODEL1 MODEL2 ...` | Thử các model được chỉ định theo đúng thứ tự. |

Ví dụ cấu hình danh sách riêng:

```bash
uv run --env-file .env python -m scripts.experiments.question_preprocessing.reference_questions \
  --mode sequential --sample 10 --seed 42 \
  --models liquid/lfm-3-1.7b:free nvidia/nemotron-3.5-super-vl:free \
  --output-file sample_10.jsonl
```

Chỉ dùng selector miễn phí `:free` hoặc `openrouter/free`; không cấu hình fallback trả phí. `openrouter/free` chọn model động, vì vậy dùng selector cụ thể khi cần kiểm soát model. Model miễn phí có thể hết quota hoặc ngừng cung cấp. Lỗi khả dụng, 429, lỗi mạng hoặc output không hợp lệ có thể chuyển sang model tiếp theo; lỗi xác thực/quyền dừng run.

## 4. Đọc và đối chiếu kết quả

Trong thư mục run, các file quan trọng gồm:

| File | Mục đích |
|---|---|
| `questions.jsonl`, hoặc tên từ `--output-file` | File đối chiếu: giữ `id`, `business_id`, `question`, `as_of_date`; thêm `normalized_question`. |
| `records.jsonl` | Checkpoint và record chi tiết: câu gốc, đề xuất, phương án khác, span chưa rõ, provenance và trạng thái review. |
| `run.json` | Cấu hình, kích thước mẫu, seed, fingerprint tập chọn, danh sách model, trạng thái và tiến độ. |
| `system.txt`, `*.prompt.txt`, `*.request.json`, `*.response.json` | Hướng dẫn và request/response gốc cho từng lần thử; request đã lưu không chứa API key. |
| `*.attempt-NNNN.json` | Model, thứ tự và trạng thái từng lần thử; có HTTP status khi nhận được. |

Mỗi dòng trong file đối chiếu là một JSON object. Ví dụ **dữ liệu giả**, không phải câu hỏi của cuộc thi:

```json
{"id":"q_example","business_id":"biz_999","question":"co bao nhieu don?","as_of_date":"2026-01-01","normalized_question":"có bao nhiêu đơn?"}
```

Để đọc file, thay đường dẫn bằng run thực tế:

```bash
RUN_DIR="data/phase1_reference_questions/<run-id>"
cat "$RUN_DIR/sample_10.jsonl"
```

Tên output mặc định là `questions.jsonl`. Với `--output-file`, chỉ dùng tên file ASCII đơn giản kết thúc bằng `.jsonl`, tối đa 200 ký tự; không dùng đường dẫn hoặc tên dành riêng `records.jsonl`. Output được đặt **trong thư mục run**, không ghi ra vị trí tùy ý.

Nếu `normalized_question` là `null`, xem `alternatives` và `unresolved` trong record tương ứng. Kiểm tra người thật vẫn bắt buộc: JSON hợp lệ không bảo đảm câu sửa đúng nghĩa, tên, mã hoặc số. Không dùng record `unreviewed` làm nhãn đã duyệt.

## 5. Xem tiến độ và tiếp tục

Thay `<run-id>` bằng tên thư mục đã lưu từ dòng `Run directory:`:

```bash
RUN_DIR="data/phase1_reference_questions/<run-id>"
uv run python -m scripts.experiments.question_preprocessing.reference_questions --status "$RUN_DIR"
uv run --env-file .env python -m scripts.experiments.question_preprocessing.reference_questions --resume "$RUN_DIR"
```

`--status` không gọi model và không cần key. `--resume` dùng cấu hình đã lưu; không truyền thêm `--model`, `--sample`, `--output-file` hoặc option cấu hình khác. Nếu run đã hoàn tất, resume không gọi lại model.

### Chạy từng đợt để review rồi mới tiếp tục

`--batch N` dừng sau N record **mới** của lần chạy đó. Khác `--limit`/`--sample`, `--batch` không thuộc cấu hình run nên có thể đổi ở mỗi lần `--resume`, và run vẫn nhắm tới **toàn bộ** tập đã chọn, theo đúng thứ tự file gốc.

```bash
# Đợt 1: 20 câu đầu tiên, rồi dừng ("paused 20/N").
uv run --env-file .env python -m scripts.experiments.question_preprocessing.reference_questions \
  --mode sequential --fallback --batch 20

# Review "$RUN_DIR/questions.jsonl"; nếu ổn, chạy tiếp 100 câu nữa (hoặc bỏ --batch để chạy tới hết).
uv run --env-file .env python -m scripts.experiments.question_preprocessing.reference_questions \
  --resume "$RUN_DIR" --batch 100
```

Nếu prompt hoặc script phải đổi sau khi review đợt đầu, run cũ không resume được (fingerprint); khởi tạo run mới. `--batch` không dùng được với `--status`.

| Trạng thái | Cần làm gì |
|---|---|
| `incomplete X/Y` | Chạy `--resume` khi sẵn sàng; tiếp tục từ câu chưa commit. |
| `repair-needed X/Y` | Chạy `--resume` để dựng lại file đối chiếu từ checkpoint. |
| `complete X/Y` | Đã ghi đủ record và file đối chiếu; tiếp tục bước review. |

`records.jsonl` là checkpoint; không tự sửa, xóa hoặc đổi tên các file của run. Resume kiểm tra fingerprint dữ liệu, manifest, script, prompt và phiên bản LangChain/Pydantic. Nếu chúng thay đổi, hoặc run được tạo bằng định dạng cũ, script từ chối resume để tránh trộn cấu hình. Giữ nguyên môi trường/script ban đầu nếu cần tiếp tục run đó. Lock ngăn hai tiến trình cùng truy cập một run; `--status` cũng cần chờ tiến trình đang chạy dừng.

Nếu dừng sau khi provider đã trả lời nhưng trước khi record được commit, câu đang xử lý có thể được gửi lại. Các câu đã commit không được gọi lại.

## 6. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Thiếu `OPENROUTER_API_KEY`, HTTP 401/403 | Kiểm tra key/quyền và cách nạp `.env`; không in hoặc chia sẻ key. Sau đó resume run nếu đã có thư mục run. |
| HTTP 429, model không khả dụng hoặc output sai cấu trúc | Kiểm tra file `*.attempt-NNNN.json` và response trong run. Fallback thử model kế tiếp; nếu tất cả thất bại, chờ quota hoặc xử lý nguyên nhân rồi resume. Danh sách model đã lưu không đổi khi resume. |
| `sample size ... larger than ... eligible question count` | Giảm `--sample` hoặc kiểm tra business được chọn; không nới holdout. Chạy một run mới. |
| `input, manifest, prompt or configuration changed` hoặc run cũ không tương thích | Không ép resume hay sửa checkpoint. Khôi phục đúng phiên bản đã dùng hoặc tạo run mới và ghi nhận sự khác biệt. |
| `run is already locked` | Đảm bảo tiến trình đang giữ run đã dừng trước khi thử lại; không chạy đồng thời hai worker trên cùng run. |

Hướng dẫn này mô tả tạo đề xuất, không thay thế quy trình review tại đặc tả [§3.15](../02_data_normalization/01_phase_1_preprocessing_spec.md).

## Observed development runs

The local artifacts for the exploratory runs described below were deleted during cleanup; these notes are historical and the runs cannot be resumed or independently inspected from this workspace.

OpenRouter smoke checks produced one unreviewed development record with `liquid/lfm-3-1.7b:free` and one through `openrouter/free` (which reported `nvidia/nemotron-3.5-super-vl:free`). Another LFM attempt returned invalid span offsets and was rejected. These checks establish routing and structural behavior, not normalization quality.

Two isolated GPT-5.6 Luna (`low`) runs produced three unreviewed records each, for `biz_101` and `biz_102`. Their source text, offsets, captured instructions and model selector were checked; these runs predate the explicit completion marker. Later runs produced one unreviewed record each for `biz_103` and `biz_108` with completion markers. These are initial samples, not the complete development corpus. Local smoke runs used Bun 1.3.12, below the SDK's declared minimum; rerun with a supported Bun version for a supported environment.

## Earlier diagnostic run

The first exploratory CLI run at `20261109T140158Z-0e7db9c63d794826b2629742b01d00ab` used GPT-6 Luna and produced one proposal, but is **not a valid reference run**: OMP CLI adds generated instructions not captured by its `--system-prompt` file. Do not use that record for training or evaluation. Four subsequent CLI attempts failed with provider rate limits. The local OMP memory backend was `off`; no holdout exposure was observed, but the initial CLI setup did not guarantee isolation under other configurations.

> [!INFO] **Agent Attribution**
> Prepared by **OpenAI Codex (openai-codex/gpt-6.1-terra)** on 2026-11-09.
