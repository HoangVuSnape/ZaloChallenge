---
id: "14_log_va_sft_format"
title: "Format log khi chạy và format dữ liệu SFT"
category: "experiments"
status: "draft"
last_updated: "2026-11-15"
author: "Claude Code"
model: "Claude Opus 5.5"
role: "Coder"
source_ref: "Trả lời câu hỏi: format để lấy log khi chạy, để có dữ liệu train (answer-path 40)"
tags:
  - logging
  - sft
  - training-data
  - answer-path
---

# Format log khi chạy và format dữ liệu SFT

## Mục tiêu

Trả lời hai câu hỏi: khi chạy pipeline thì log nằm đâu, có những trường gì; và muốn có dữ liệu train (SFT) thì lấy file nào, theo format nào.

**Trả lời ngắn:** có. Mỗi câu hỏi có một file trace chứa **nguyên văn prompt** gửi model và **nguyên văn câu trả lời** của model. Script `build_sft_data.py` đọc log train và xuất thẳng ra JSONL dạng chat, sẵn cho TRL, LLaMA-Factory hay Unsloth.

## Luật bắt buộc

- **Chỉ dùng log của train** (`data/train/train`, có `answers.jsonl`). Không train trên public test hay private test, kể cả log của chúng (AGENTS.md, Rule 6).
- Chỉ lấy câu **đã kiểm là đúng**: chạy lại query ra đúng đáp án gold.
- Prompt lúc train phải giống prompt lúc nộp bài, và tắt thinking (`enable_thinking=False`).
- Không commit dữ liệu: mọi thứ dưới `data/` đã nằm trong `.gitignore`. Khi đóng gói, dữ liệu train thật được chép vào `training_code/data/` kèm `data_manifest.json`.

## 1. Log khi chạy nằm đâu

Mỗi lượt chạy (`train_shards`, `public_shards`, `eval_train`) tạo một thư mục `attempt-<thời điểm>`:

```text
<out>/shard1/result/attempt-20261115T114408Z/
├── run.log                         log chạy chi tiết: từng bước, thời gian gọi model, HTTP
├── progress.log                    tiến độ từng câu
├── fingerprint.json                cấu hình lượt chạy: model, endpoint, tham số, sha256 dữ liệu
├── traces/q_<id>.json              TRACE TỪNG CÂU (nguồn chính để làm SFT)
└── result/
    ├── submission.jsonl            đáp án, ghi ngay khi có
    └── logs/question_logs.jsonl    mỗi câu một dòng (bản rút gọn)
```

Log train đầy đủ hiện có: lượt Qwen3-8B trên 3.000 câu train, gồm `data/derived/train_shards/shard*/result/attempt-*/traces/` (4.257 file trace, có câu chạy lại nhiều lần) và bản gộp `data/derived/train_shards/merged/logs/question_logs.jsonl`.

## 2. Format trace một câu (`traces/q_<id>.json`)

| Trường | Kiểu | Nội dung |
|---|---|---|
| `id`, `business_id`, `question`, `as_of_date` | str | câu hỏi và shop |
| `failed_at` | str | `answered` hoặc bước làm câu đó abstain |
| `submitted` | object | đáp án đã nộp `{id, type, answer}` |
| `reference`, `points` | object, int | đáp án gold và điểm (+1 / 0 / −1); chỉ có khi chạy trên train |
| `timings_ms` | object | thời gian từng bước: linking, context, model, execute… |
| `steps.linking.candidates` | list | thực thể tìm được trong câu |
| `steps.context` | object | số token, các phần bị cắt, few-shot đã dùng |
| **`steps.model.calls[]`** | list | **mỗi lượt gọi model** (lượt sửa của ticket 19 là một phần tử nữa) |
| `steps.model.calls[].prompt` | str | **toàn văn prompt** (khoảng 3.000–4.000 token) |
| `steps.model.calls[].output` | str | **JSON model trả về** |
| `steps.model.calls[].schema` | object | JSON schema ép đầu ra |
| `steps.model.calls[].mean_logprob` | float | độ tự tin của model |
| `steps.model.calls[].http` | list | request và response thô của endpoint (có logprob từng token) |
| `steps.metric_query` | object | query đã parse và kiểm |
| `steps.execute` | object | khoảng thời gian, SQL đã chạy, kết quả |
| `steps.calibrator` | object | xác suất đúng `p` và các tín hiệu |

## 3. Format `question_logs.jsonl` (mỗi câu một dòng)

| Trường | Nội dung |
|---|---|
| `id`, `business_id`, `question`, `as_of_date` | câu hỏi |
| `model_output` | JSON thô model trả về |
| `thinking` | trường `reasoning` trong JSON (thinking mode tắt) |
| `metric_query` | query đã parse |
| `code`, `output` | SQL đã chạy và kết quả |
| `stage`, `reason_kind`, `reason` | câu dừng ở bước nào và vì sao (`ok`, `model_output`, `gate`, `calibrator`…) |
| `answer`, `answer_raw` | đáp án nộp; `answer_raw` là đáp án trước khi calibrator chặn |
| `signals`, `calibrated_p` | tín hiệu cho calibrator (`link_score`, `mean_logprob`, `few_shot_top`…) |
| `context`, `timings_ms`, `elapsed_ms`, `model` | số token, thời gian, model và endpoint |

## 4. Format dữ liệu SFT

JSONL, **mỗi dòng một mẫu chat**:

```json
{"messages": [
   {"role": "user", "content": "<toàn văn prompt>"},
   {"role": "assistant", "content": "{\"reasoning\":\"...\",\"output\":\"value\",\"measure\":\"so_don\",\"filters\":[],\"value_filters\":[],\"time\":{\"kind\":\"quarter\",\"quarter\":4,\"year\":2025},\"group_by\":null,\"k\":null,\"compare\":null,\"having\":null,\"trend\":null,\"unmapped\":[]}"}
 ],
 "id": "q_...", "business_id": "biz_101", "split": "train",
 "source": "self_verified", "score": 1, "mean_logprob": -0.07, "output": "value", "prompt_tokens": 3220}
```

| Trường | Ý nghĩa |
|---|---|
| `messages[0]` (user) | prompt **dựng lại bằng code hiện tại**: catalog của shop, các điều luật liên quan, 4 few-shot không lấy từ shop đang hỏi, câu hỏi. Không có system message, giống lúc chạy thật. |
| `messages[1]` (assistant) | chuỗi JSON metric query, đủ 12 khoá theo thứ tự `reasoning, output, measure, filters, value_filters, time, group_by, k, compare, having, trend, unmapped`. `reasoning` dưới 600 ký tự. Không có `<think>`. Câu `unanswerable` đúng thì có dạng `{"reasoning","output":"unanswerable","needs":[...]}`. |
| `split` | `train` / `valid` / `test`, **chia theo shop** theo `scripts/experiments/answer_path/splits/seed42.json` |
| `source` | `self_verified`: nhãn lấy từ chính lượt chạy, đã kiểm lại. Sau này có thêm `teacher_verified` cho câu do model lớn sinh nhãn và đã kiểm. |
| `score`, `mean_logprob`, `output`, `prompt_tokens` | để lọc và thống kê |

Khi train: dùng chat template của Qwen3 với `enable_thinking=False`, chỉ tính loss trên phần assistant.

## 5. Cách xuất

```bash
uv run python -m scripts.experiments.answer_path.build_sft_data
```

Không gọi model. Script đọc log train, chạy lại từng query trên dữ liệu gold bằng code hiện tại, và chỉ giữ câu vẫn ra đúng đáp án. Mất khoảng 15 phút cho 30 shop vì phải dựng gold từng shop.

Đầu ra nằm ở `data/derived/sft/<thời điểm>-seed42/`:

| File | Nội dung |
|---|---|
| `train.jsonl`, `valid.jsonl`, `test.jsonl` | các mẫu SFT |
| `dropped.jsonl` | câu bị loại và lý do |
| `manifest.json` | số mẫu theo phần và theo `output`, sha256 nguồn và từng file |

Tuỳ chọn:
- `--business biz_101 biz_110 --out data/derived/sft/smoke`: chạy thử vài shop.
- `--run <thư mục merged khác>`: lấy từ lượt chạy khác.
- `--seed 43`: dùng split khoá khác.

**Lượt xuất ngày 15/11** từ lượt Qwen3-8B 3.000 câu, nằm ở `data/derived/sft/20261115T115825Z-seed42/`:

| Phần | Số mẫu | Chia theo `output` |
|---|---|---|
| train | 1.786 | value 1.264, compare 166, argmax 162, top_k 70, share_of_total 67, unanswerable 24, is_monotonic 16, series 13, having_count 4 |
| valid | 338 | value 253, argmax 22, top_k 22, compare 22, share_of_total 19 |
| test | 302 | value 214, compare 31, argmax 21, share_of_total 20, top_k 8, having_count 3, unanswerable 3, is_monotonic 1, series 1 |
| **Tổng** | **2.426** | |

Bị loại 574 câu: 558 câu lượt chạy trả lời sai hoặc abstain; 16 câu chạy lại bằng code hiện tại không còn ra đúng gold. Số mẫu (2.426) nhiều hơn số câu đúng của bài nộp (2.396) vì có tính cả đáp án đúng mà calibrator đã chặn (`answer_raw`).

Lệch phân bố cần biết: `value` chiếm khoảng 70%; `unsold_count` chưa có mẫu nào, vì lượt 8B chạy trước khi có output này.

## 6. Còn thiếu

- **Khoảng 600 câu lượt chạy làm sai hoặc abstain chưa có nhãn.** Đây là nhóm SFT giúp nhiều nhất. Theo ticket 40, cần cho model lớn (teacher) sinh **metric query** với cùng prompt, chạy qua compiler, chỉ giữ câu ra đúng gold, và lưu nguyên prompt cùng phản hồi API vào `training_code/logs/`.
- **Rủi ro overfit:** dữ liệu chỉ có 30 shop, còn private test có ngành mới. Phải đánh giá trên các shop của `valid`/`test` với `eval_train` trước khi thay model.

Chi tiết: `.scratch/answer-path/issues/40-sft-dataset-metric-query.md`.

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Claude Code (Claude Opus 5.5)** vào ngày 2026-11-15.
