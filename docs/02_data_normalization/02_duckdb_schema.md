---
id: "02_duckdb_schema"
title: "DuckDB Schema — Canonical model và bốn guard thực thi"
category: "data_normalization"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Data Engineer"
source_ref: "EntSQL 2606.03363; sqlsure; GROUND 2608.26157; src/validators.py"
tags:
  - duckdb
  - canonical-schema
  - fan-out
  - validators
---

# DuckDB Schema — Canonical model và bốn guard thực thi

## 1. Mục tiêu (Objective)

Đặc tả **tầng 2 (Canonicalize)** — biến mọi `.xlsx/.csv/.sqlite` thành một schema DuckDB duy nhất — và **tầng 6 (Execute & Guard)** — bốn kiểm tra deterministic chặn các lỗi làm mất điểm oan.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

- Nhiều định dạng đầu vào cho cùng một doanh nghiệp: `.xlsx`, `.csv`, `.sqlite`.
- Model chỉ thấy **schema card**, không thấy file gốc.
- Fan-out là lỗi phổ biến **ở cả hệ thống SOTA**: `sqlsure` tìm được lỗi thật trong kết quả BIRD/Spider đã công bố.
- Phân bố lỗi của EntSQL (tr.7): `WRONG_FILTER` **54.6%**, `WRONG_SCOPE` 14.4%, `WRONG_AGGR` 10.0% → thứ tự ưu tiên guard: filter → scope → aggregate.
- Kiến trúc "view có ràng buộc + validator + abstain" đã có bằng chứng với **0 hallucination đo được** trên 6 nhóm lỗi (GROUND, arXiv:2608.26157).

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Quy tắc canonical schema

| Quy tắc | Lý do |
|---|---|
| **Một bảng mỗi sheet** | Cách ly lỗi theo đơn vị tự nhiên của dữ liệu |
| Tên cột = **header path** đã chuẩn hoá | `Doanh thu › Năm 2024 › Q1` — giữ ngữ nghĩa tầng |
| Giữ thêm `__header_vi` chứa **bản gốc có dấu** | Model cần nhãn tiếng Việt đúng để grounding |
| Dòng tổng **không xoá**, chuyển sang `<sheet>__totals` | Đôi khi chính dòng tổng là đáp án |
| Bảng rộng dạng chuỗi thời gian → unpivot thành `(entity, period, value, metric)` | `SUM` theo thời gian chỉ đúng sau unpivot |
| Kiểu số suy theo **cột** (`infer_numeric_style`) | Xem `01_cell_formatting_vn.md` §3.2 |
| Cột `identifier_like` giữ `VARCHAR` | Chống mất `0` đầu |
| `.sqlite` → `ATTACH` rồi `CREATE TABLE AS SELECT` | Không cần convert file, giữ nguyên FK |

### 3.2. Bốn guard

```mermaid
flowchart TD
    S["SQL candidate"] --> P["parse: sqlglot<br/>whitelist SELECT-only"]
    P -->|fail| X["sql_error"]
    P --> G1["1. fanout_check"]
    G1 --> G2["2. default_filter_check"]
    G2 --> G3["3. shape_check"]
    G3 --> G4["4. cross_path_check + magnitude_conflict"]
    G4 --> R["(Validation, value)"]
```

**(1) `fanout_check`** — với mỗi `JOIN`, kiểm tra khoá nối có duy nhất không:

```sql
SELECT COUNT(*) AS n, COUNT(DISTINCT key) AS nk FROM right_table
```

Nếu `n > nk` → mọi `SUM` phía trái bị **thổi phồng**. Đây là lỗi nguy hiểm nhất vì kết quả vẫn "trông hợp lý". Đã quan sát trên demo: `payments.order_id is not unique: 4 rows / 2 keys, up to x3 on one key`. Sau khi viết lại bằng CTE dedupe: trả `600`, không còn flag.

**(2) `default_filter_check`** — metric có mặt trong SQL thì predicate bắt buộc của Rule Card phải có mặt. Thiếu một filter mặc định = `WRONG_FILTER`, chiếm **54.6%** lỗi trên enterprise text-to-SQL.

**(3) `shape_check`** — câu hỏi scalar mà:
- **0 dòng** → `empty_scalar` (thường là sai filter — đã bắt được trên demo: NULL trả về từ một filter rỗng, trông y như "không có dữ liệu")
- **nhiều dòng** → thiếu `GROUP BY` hoặc trả cả bảng

**(4) `cross_path_check` + `magnitude_conflict`** — so SQL với đường Pandas:
- lệch > 30% → `path_mismatch` (nghi ngờ)
- lệch ≥ 1000× → `unit_conflict` (nhầm đơn vị)

### 3.3. Ngữ nghĩa `Validation` trả về

```text
Validation(ok: bool, flags: list[str], detail: dict)
```

`flags` được đẩy thẳng vào feature của calibrator (`02_abstain_framework.md` §3.3). Một số flag là **hard flag** — chặn trước khi xét $c$/$u$:

| Hard flag | Vì sao chặn ngay |
|---|---|
| `fanout_unresolved` | Không sửa được thì mọi `SUM` sai |
| `unit_conflict` | Sai 1000× → chắc chắn −1 |
| `lunar_miss` | Lệch tới 1 tháng |
| `sql_error` sau repair | Không có giá trị để trả |

### 3.4. Whitelist SQL

`sqlglot` parse → từ chối mọi statement không phải `SELECT` (hoặc `WITH ... SELECT`). Chặn `INSERT`/`UPDATE`/`ATTACH`/`COPY` để không bao giờ chạm `/data` ở chế độ ghi. Đây là guard bảo mật **và** guard ổn định.

## 4. Code mẫu (Implementation)

```python
from src.validators import validate
v, value = validate(con, sql, metric="doanh_thu", route="flat_sql")
if not v.ok:
    ...
```

Demo đã chạy:

```text
fan-out detected: payments.order_id is not unique: 4 rows / 2 keys, up to x3 on one key
fixed CTE query -> 600, flags = []
empty_scalar ok / missing_default_filter ok / unit_conflict ok / path_mismatch ok
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Fan-out không phát hiện | `SUM` gấp bội, trông hợp lý | `fanout_check` trên mọi join key |
| Dòng tổng lọt vào `SUM` | Gấp đôi doanh thu | Tách `__totals` + `additivity_check` |
| `NULL` vs 0 dòng | Trả `null` cho câu có đáp án | `empty_scalar` phân biệt hai ca |
| Nhầm đơn vị (×1000) | Chuyển +1 thành −1 | `magnitude_conflict` ở ngưỡng 1000× |
| `SELECT *` trên bảng lớn | Chậm, và model không đọc được | Whitelist + giới hạn cột trả về |
| Hai sheet cùng tên sau normalize | Ghi đè bảng | Suffix `__<idx>` |
| Timezone trong `TIMESTAMP` | Lệch 1 ngày ở biên | Lưu `DATE` khi độ phân giải là ngày |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] Demo `validators.py` pass: fan-out bắt được, CTE dedupe trả đúng `600` với `flags = []`.
- [ ] `empty_scalar` phân biệt được "0 dòng" và "1 dòng NULL".
- [ ] `missing_default_filter` bắt được SQL thiếu predicate của metric.
- [ ] `unit_conflict` chỉ bật ở lệch ≥ 1000×, không bật ở lệch 1.5×.
- [ ] Mọi statement không phải SELECT bị từ chối trước khi chạm DB.
- [ ] Chạy lại toàn bộ trên bản copy read-only: xác nhận không có file nào bị modify trong `/data`.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
