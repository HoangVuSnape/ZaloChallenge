---
id: "03_gold_cleaning_readme"
title: "README: cài đặt, test và sinh dữ liệu gold"
category: "runbook"
status: "approved"
last_updated: "2026-11-12"
author: "Copilot"
model: "Copilot SDK in VS Code"
role: "Developer Documentation"
tags:
  - gold-cleaning
  - testing
  - data-pipeline
---

# README: cài đặt, test và sinh dữ liệu gold

Tài liệu này hướng dẫn chạy pipeline dữ liệu **silver → binding → gold → cube**, kiểm tra invariant và chạy test cho effort `gold-cleaning`.

Các lệnh được chạy từ **thư mục gốc repository**. Dữ liệu đầu vào phải có sẵn tại `data/raw/train/` và/hoặc `data/raw/public_test/`.

## 1. Cài môi trường

Yêu cầu:

- Python 3.12;
- [uv](https://docs.astral.sh/uv/);
- dữ liệu local trong `data/raw/`.

Đồng bộ cả dependency runtime và development:

```bash
uv sync
```

Kiểm tra interpreter và package:

```bash
uv run python --version
uv run python -c "import duckdb, polars; print('dependencies: ok')"
```

Nếu không dùng `uv`, có thể cài dependency từ file được sinh sẵn:

```bash
python -m pip install -r requirements.txt
```

Tuy nhiên, workflow chuẩn của repository là `uv sync` và `uv run`.

## 2. Chạy test

### Test toàn repository

```bash
uv run python -m unittest discover -s tests -t .
```

### Test riêng gold và pipeline

Chạy các test chính của lớp gold:

```bash
uv run python -m unittest \
  tests.test_gold_binding \
  tests.test_gold_cubes \
  tests.test_cleaning_invariants \
  tests.test_invariant_gate
```

Nếu shell không hỗ trợ dấu `\` để nối dòng, dùng một dòng:

```bash
uv run python -m unittest tests.test_gold_binding tests.test_gold_cubes tests.test_cleaning_invariants tests.test_invariant_gate
```

Chạy test của các script experiment:

```bash
uv run python -m unittest discover -s scripts/experiments/tests
```

Kiểm tra type cho `src/` và `tests/`:

```bash
uv run basedpyright --level error
```

Một số test local sẽ tự skip nếu không có dữ liệu trong `data/raw/`.

## 3. Sinh dữ liệu gold và báo cáo audit

Lệnh dưới đây chạy toàn bộ SME của một split qua:

1. ingestion và tạo silver;
2. binding cột vào concept;
3. dựng bảng gold;
4. dựng `cube_sales`;
5. kiểm tra template question trên train nếu có `answers.jsonl`.

### Train

```bash
uv run python -m scripts.experiments.business_data.audit_all_smes \
  --split train
```

### Public test

```bash
uv run python -m scripts.experiments.business_data.audit_all_smes \
  --split public_test
```

Chỉ chạy một số SME và đặt tên run cố định:

```bash
uv run python -m scripts.experiments.business_data.audit_all_smes \
  --split train \
  --only biz_105 biz_110 \
  --run local-check
```

Output được ghi vào:

```text
data/derived/pipeline_audit/<run>/<split>.gold.json
data/derived/pipeline_audit/<run>/<split>.gold.md
data/derived/pipeline_audit/<run>/bindings/
```

`<run>` mặc định là timestamp. Đây là dữ liệu sinh lại được; không ghi vào `data/raw/` và không commit output audit vào repository.

## 4. Chạy invariant gate

Invariant gate dùng oracle độc lập để kiểm tra các bất biến của gold trên các split local.

Chạy báo cáo:

```bash
uv run python -m scripts.experiments.business_data.invariant_gate
```

Output:

```text
data/derived/invariant_gate/<run>/gate.json
```

Chỉ cập nhật baseline sau khi đã xác minh lỗi là thay đổi có chủ đích và ngưỡng chỉ được đánh giá trên train:

```bash
uv run python -m scripts.experiments.business_data.invariant_gate \
  --update-baseline
```

Không dùng `--update-baseline` để che một regression chưa điều tra. Baseline nằm tại `tests/fixtures/invariant_gate_baseline.json`.

## 5. Đo thời gian sinh gold

Đo từng pha ingestion, load silver, binding, gold và cube trên một kết nối DuckDB mới cho mỗi SME:

```bash
uv run python -m scripts.experiments.business_data.time_gold_build \
  train public_test
```

Kết quả:

```text
data/derived/gold_timing/train.json
data/derived/gold_timing/public_test.json
```

## 6. Ghi pipeline mới thành file DuckDB

Pipeline audit mặc định dùng DuckDB in-memory. Nếu cần lưu kết quả để mở lại bằng
DuckDB/DBeaver, chạy:

```powershell
uv run python -m scripts.experiments.business_data.materialize_gold_duckdb train public_test
```

Output:

```text
data/duckdb/train/biz_*.duckdb
data/duckdb/test/biz_*.duckdb
```

`public_test` được đổi tên thành thư mục `test` theo layout mong muốn. Mỗi file
được dựng lại từ pipeline mới và chứa các bảng gold khả dụng (`gold_order`,
`gold_order_line`, `gold_product`, `gold_customer`), các cube tương ứng và bảng
`_datamate_metadata`. File cùng tên sẽ bị ghi đè; file SME khác không bị xóa.

## 7. Kiểm tra nhanh sau khi chạy

PowerShell:

```powershell
Get-ChildItem data\derived\pipeline_audit -Recurse
Get-ChildItem data\derived\invariant_gate -Recurse
Get-ChildItem data\derived\gold_timing
```

Linux/macOS:

```bash
find data/derived/pipeline_audit data/derived/invariant_gate data/derived/gold_timing -type f
```

Khi đọc kết quả, cần kiểm tra:

- không có `CRASH` trong audit;
- các cờ invariant mới là `0` hoặc đã được giải thích;
- `check_score` trên train không giảm ngoài thay đổi đã biết;
- file JSON/Markdown được tạo đúng dưới `data/derived/`.

## 7. Lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `split folder not found` | Kiểm tra split có dạng `data/raw/<split>/data/` và chạy lệnh từ repository root. |
| `ModuleNotFoundError: datamate` | Chạy `uv sync`, sau đó dùng `uv run python -m ...`; không chạy file script bằng đường dẫn tương đối. |
| Test chậm hoặc timeout | Chạy test module cụ thể trước; invariant gate trên toàn bộ 44 SME có thể mất nhiều phút. |
| Audit có `CRASH` | Đọc `*.gold.json` và log stderr, sau đó chạy lại với `--only <sme>` để cô lập SME. |
| Muốn chạy lại sạch | Xóa đúng thư mục run trong `data/derived/` rồi chạy lại; không xóa `data/raw/`. |

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Copilot (Copilot SDK in VS Code)** vào ngày 2026-11-12, dựa trên CLI và output path của các script `gold-cleaning` hiện có.
