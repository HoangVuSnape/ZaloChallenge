---
id: "01_experiment_log"
title: "Experiment Log — E0 đến E6 và các lần chạy đã thực hiện"
category: "experiments"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Evaluation Designer"
source_ref: "src/*.py self-test; 2604.12491; 2608.25761"
tags:
  - experiment-log
  - ablation
  - results
---

# Experiment Log — E0 đến E6 và các lần chạy đã thực hiện

## 1. Mục tiêu (Objective)

Ghi lại **những gì đã thực sự chạy** (không phải những gì đã viết), kèm điều kiện tái lập, và đặc tả bảy ablation cần chạy trên dev set trước khi chốt cấu hình.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

- Mọi kết quả phải kèm **bootstrap CI 95%**, không báo điểm đơn. Với 2.000 câu, sai số chuẩn của PA cỡ 1–2 điểm — cùng cỡ với hầu hết ablation ta muốn tin.
- `threshold_diagnostic` là **công cụ chẩn đoán**, không phải nguồn ngưỡng. Vì payoff tuyến tính, một calibrator đúng đặc tả **phải** đạt cực đại quanh 0.5. Cực đại ở 0.75 là bằng chứng calibrator sai, không phải bằng chứng ngưỡng đúng.
- Đo **riêng** tập con `unanswerable`. PA tổng có thể che hoàn toàn việc phát `unanswerable` bừa: nếu chỉ 8% câu là unanswerable, phát bừa cho 20% chỉ làm PA giảm ~2 điểm, trông như nhiễu.

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Bảy ablation bắt buộc

| ID | Câu hỏi cần trả lời | Cách đo | Trạng thái |
|---|---|---|---|
| **E0** | Nếu cho model bảng canonicalize hoàn hảo, trần là bao nhiêu? | Chạy tầng 5–6 trên **gold canonical table** | chưa chạy |
| **E1** | Giá của census là bao nhiêu? | PA(E0) − PA(bỏ tầng 1–2, dùng `read_excel`) | chưa chạy |
| **E2** | Rule-as-view vs README trong prompt? | PA trên tập con có metric trong Rule Card | chưa chạy |
| **E3** | Grammar constraint đáng giá bao nhiêu? | Tỉ lệ SQL parse được + PA, bật/tắt | chưa chạy |
| **E4** | Beam vs sample+vote ở cùng ngân sách token? | PA + latency | chưa chạy |
| **E5** | Platt vs temperature vs không hiệu chỉnh? | ECE, AUROC, PA cuối | chưa chạy |
| **E6** | Từng guard chặn được bao nhiêu câu −1? | PA, và số câu −1 mà guard đã chặn | chưa chạy |

### 3.2. Bảng kết quả (điền khi có số)

| ID | Cấu hình | PA | CI 95% | Δ so baseline | Ghi chú |
|---|---|---:|---|---:|---|
| — | baseline: greedy, không guard, luôn trả lời | ? | ? | — | trần "không abstain" |
| — | baseline: luôn abstain | 0.000 | — | — | sàn tuyệt đối |
| E0 | | ? | ? | ? | |
| E1 | | ? | ? | ? | |
| E2 | | ? | ? | ? | |
| E3 | | ? | ? | ? | |
| E4 | | ? | ? | ? | |
| E5 | | ? | ? | ? | |
| E6 | | ? | ? | ? | |

### 3.3. Những lần chạy **đã thực hiện** (self-test, synthetic)

Đây là các lần chạy thật trên máy, nhưng trên **fixture tự sinh**, không phải dữ liệu thi. Chúng xác nhận code chạy đúng logic, **không** xác nhận hiệu năng.

**R1 — `src/vn_normalize.py` self-test**

```text
vn_normalize: all self-tests passed
```

Phạm vi: ~20 ca số/ngày/tuần. Bao gồm `1.234` vs `1.234,5`, `(1.234)` âm, `500k`, `1,5 tr`, Excel serial, `T3/2024`, `Q3/2024`, `calendar` vs `rolling7`.

**R2 — `src/abstention.py` demo synthetic**

```text
always-answer PA 0.2333  vs  policy 0.41 [0.313, 0.497]
coverage 0.873
actions {answer: 262, unanswerable: 19, abstain: 19}
best single threshold = 0.5
answer_coef {'agree': 0.8845, ...}
diag: n_dev 500, n_answerable_fit 469, base_rate_correct 0.695, base_rate_unanswerable 0.074
precision {answer: 0.706, unanswerable: 0.895, abstain: 0.0}
```

Hai kết quả đáng chú ý:

- **`best single threshold = 0.5`** — khớp đúng lý thuyết ở `02_abstain_framework.md` §3.1. Đây là **test hồi quy** cho calibrator: nếu lần chạy sau cho cực đại ở 0.7–0.8, có gì đó đã hỏng.
- **policy thắng always-answer 0.41 vs 0.2333**, nhưng CI `[0.313, 0.497]` **chồng lấn biên 0.5** — nghĩa là trên dữ liệu thật cần xác nhận lại, không được coi là đã chứng minh.

**R3 — `src/cell_structure.py --self-test`**

```text
fixture 4 tầng : H=4, d=0.30, title_rows=[0,1], unit_multiplier=1000000.0,
                 paths 'Năm 2024 › Q1' … 'Ghi chú', data_rows=3, total_rows=[7],
                 route=structure_preserving
fixture CRM    : H=1, route=flat_sql_annotated,
                 'Điện thoại' coerce_numeric=False / identifier_like=True,
                 'Công nợ' mixed_annotation=True
fixture sạch   : route=flat_sql, 'Tỷ lệ chiết khấu' unit_multiplier=1.0
```

**R4 — `src/validators.py` demo (DuckDB in-memory)**

```text
fan-out detected: payments.order_id is not unique: 4 rows / 2 keys, up to x3 on one key
fixed CTE query -> 600, flags = []
empty_scalar / missing_default_filter / unit_conflict / path_mismatch : assert OK
```

Ý nghĩa của R4: guard không chỉ "tồn tại trên giấy". Nó bắt được một fan-out thật (4 dòng / 2 khoá, thổi phồng ×3) và trả về giá trị đúng sau khi viết lại bằng CTE dedupe.

### 3.4. Điều kiện tái lập

| Yếu tố | Giá trị |
|---|---|
| OS | Windows 11 |
| Python | 3.12.15 |
| Thư viện | `openpyxl` 3.1.5, `duckdb` 2.0.0, `sqlglot` 30.27.0 |
| Ngày chạy | 2026-11-03 |
| Dữ liệu | fixture tự sinh, **không** phải dữ liệu thi |
| Model | không dùng (toàn bộ là pure Python) |

## 4. Code mẫu (Implementation)

```bash
python src/vn_normalize.py        # R1
python src/abstention.py          # R2
python src/cell_structure.py --self-test   # R3
python src/validators.py          # R4
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Coi self-test synthetic là bằng chứng hiệu năng | Tự tin sai, chốt cấu hình sớm | Mọi kết quả synthetic ghi rõ "fixture tự sinh" |
| Báo PA không kèm CI | Tin vào ablation là nhiễu | `bootstrap_pa` bắt buộc |
| Chỉ đo PA tổng | Không thấy nhánh unanswerable hỏng | Báo cáo riêng |
| Ablation chạy trên dev set nhỏ | CI ±5 điểm, không phân biệt được | ≥ 600 câu, lý tưởng 2.000 |
| Ngưỡng fit quá sát dev | Không transfer sang test | Dùng 0.5 lý thuyết nếu dev không đại diện |
| Trộn dev và test theo SME | Rule Card transfer giả tạo | Tách SME |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] Cả 4 self-test/demo chạy lại được trên máy sạch, kết quả khớp §3.3.
- [ ] R2 cho `best single threshold` trong khoảng 0.48–0.52.
- [ ] Mỗi dòng ở bảng §3.2 có CI 95%.
- [ ] E0–E6 đều có trạng thái `chưa chạy` / `đang chạy` / `xong` được cập nhật trung thực.
- [ ] Không có kết quả nào bị ghi mà không kèm điều kiện tái lập.
- [ ] Có dòng baseline "luôn abstain" = 0.000 để mọi so sánh có mốc.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03. Các lần chạy R1–R4 được thực hiện trên fixture tự sinh, không phải dữ liệu thi.
