---
id: "02_abstain_framework"
title: "Abstain Framework — Payoff, Calibration và Quyết định"
category: "architecture"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Researcher / Decision Theory"
source_ref: "Evaluation.md; 2604.12491; 2610.13821; 2608.05064; 2610.29657"
tags:
  - abstention
  - calibration
  - expected-value
  - platt-scaling
---

# Abstain Framework — Payoff, Calibration và Quyết định

## 1. Mục tiêu (Objective)

Mã hoá đúng bài toán quyết định dưới thang điểm **PA = (correct − wrong)/N** thành một quy tắc chọn hành động `{answer, unanswerable, abstain}`, và quy định cách sinh hai xác suất $c$ (đúng) và $u$ (không trả lời được) đủ tin cậy để dùng.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

Từ `docs/00_reviews/Evaluation.md`:

- `abstain` (hoặc thiếu dòng) = **0**.
- Trả lời sai = **−1**.
- Trả lời **câu unanswerable** = **−1** (dù giá trị đúng đến đâu).
- Đúng = +1, không có partial credit.
- Điều kiện đúng: **type khớp** *và* value khớp.

Hệ quả: đây là bài tối đa hoá kỳ vọng **có dấu**, không phải accuracy. Ngưỡng tối ưu vì thế **không** phải 0.8–0.9 như lời khuyên selective-prediction thông thường.

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Bài toán quyết định

Đặt:

- $c = P(\text{giá trị phát ra đúng chính xác, cả type lẫn value})$
- $u = P(\text{câu hỏi thật sự không trả lời được})$

$$
\mathbb{E}[\text{answer}] = c - \big((1-u) - c\big) = 2c - (1-u)
$$

$$
\mathbb{E}[\text{unanswerable}] = 2u - 1
\qquad
\mathbb{E}[\text{abstain}] = 0
$$

$$
\text{quyết định} = \arg\max\big(0,\; 2c-(1-u),\; 2u-1\big)
$$

Ba hệ quả:

1. Khi $u = 0$: ngưỡng là $c > 0.5$ — **không phải 0.8**. Ở $c = 0.6$ bạn kỳ vọng $+0.2$/câu; abstain cho 0. Từ chối ở $c = 0.6$ là **mất điểm có hệ thống**.
2. Khi $u > 0$: ngưỡng trả lời **thấp hơn** ($2c > 1-u$), vì có thêm khối xác suất "câu này không có đáp án".
3. Ngưỡng phát `unanswerable` **chỉ phụ thuộc $u$**: đúng $0.5$, không liên quan tới việc bạn chắc đến đâu về schema.

```mermaid
flowchart LR
    F["flags từ tầng 6"] --> H{"hard flag?<br/>fanout / unit_conflict / lunar_miss"}
    H -->|có| A["abstain"]
    H -->|không| P["Platt(c), Platt(u)"]
    P --> D{"argmax(0, 2c-(1-u), 2u-1)"}
    D -->|answer| R["Serialize"]
    D -->|unanswerable| U["type=unanswerable"]
    D -->|abstain| A
```

### 3.2. Vì sao prior thấp làm nhánh `unanswerable` gần như bất khả thi

Nếu tỉ lệ unanswerable trong dev là 8%:

- prior odds $= 0.08 / 0.92 \approx 0.087$
- cần posterior odds $> 1$ ⇒ **LR > ~11.5**

(Demo synthetic của `src/abstention.py` dùng base rate **7.4%** ⇒ prior odds $\approx 0.080$ ⇒ cần **LR ≈ 12.5** — cùng bậc, nên ngưỡng ~12 là con số dùng được.)

Một bộ phân loại "trông có vẻ tốt" (LR 2–4) **không bao giờ** vượt 0.5 vì prior quá thấp. Muốn phát `unanswerable` có lãi, tín hiệu phải **rất mạnh**, và tín hiệu mạnh nhất là **cấu trúc**:

| Tín hiệu cấu trúc | LR ước lượng |
|---|---|
| Câu hỏi nhắc cột/metric không tồn tại ở bất kỳ bảng nào | 20–50 *(suy luận)* |
| Nhắc entity không có trong bất kỳ bảng entity nào | 20–50 *(suy luận)* |
| Đòi grain không tồn tại (cần cấp nhân viên, chỉ có cấp phòng ban) | 10–30 *(suy luận)* |
| Kỳ so sánh nằm ngoài range dữ liệu / ngoài `as_of_date` | 10–20 *(suy luận)* |
| Model "cảm thấy" câu hỏi vô lý | 1–2 |

Cơ sở cho bảng này: `docs/01_architecture/03_knowledge_graph_layer.md` §5.

### 3.3. Feature cho calibrator

| Feature | Ý nghĩa | Nguồn |
|---|---|---|
| `agree` | Tỉ lệ beam/candidate cho cùng một giá trị cuối | Tầng 5 |
| `type_agree` | Các candidate đồng ý về `type` | Tầng 5 |
| `n_distinct` | Số giá trị khác nhau trong phân bố | Tầng 5 |
| `modal_count` | Số phiếu cho giá trị phổ biến nhất | Tầng 5 |
| `n` | Số candidate | Tầng 5 |
| `has_value` | Có giá trị (khác rỗng/NULL) | Tầng 6 |
| `flags` | Bitmask guard | Tầng 6 |

Hai bộ Platt **riêng biệt**: $c$ fit trên tập **đã trả lời**, $u$ fit trên **toàn tập**. Trộn chúng là lỗi phổ biến và làm $c$ bị chặn dưới một cách giả tạo.

### 3.4. Calibration: dùng Platt, không dùng temperature

Certified deferral (arXiv:2608.05064) cho thấy **Platt scaling cần hơn temperature scaling** trên đúng bài toán này. Temperature chỉ có một tham số và không sửa được độ lệch prior; Platt có hai.

Thứ tự hiệu quả giảm dần của tín hiệu tin cậy, theo bằng chứng:

1. **Guard cấu trúc** (deterministic) — AUROC không áp dụng, nhưng precision phát hiện lỗi rất cao.
2. **Agreement trên beam/nhiễu loạn** — AUROC 0.74–0.78 (arXiv:2604.12491, Bảng 6 tr.6).
3. **Verifier độc lập ≥ 4B** chấm lại.
4. **Self-evaluation của model** — AUROC 0.52–0.57. Chỉ dùng để phá hoà, **không** dùng để quyết định.

> [!WARNING] Đừng hỏi model "bạn chắc không"
> ECE trên dữ liệu bảng là **0.35–0.64**, so với **0.10–0.15** trên textual QA (arXiv:2604.12491). Model rất kém tự đánh giá trên bảng. Tín hiệu phải đến từ **nhiễu loạn** (đổi serialization, đổi thứ tự cột, đổi cách diễn đạt), không từ lời tự khai.

### 3.5. Hiệu chỉnh lại sau lượng tử hoá

**20/26** cấu hình lượng tử hoá làm model **im lặng nhiều hơn** (arXiv:2610.29657). Nghĩa là calibration fit trên FP16 sẽ over-abstain khi chạy 4-bit. Phải refit **sau** khi chốt quantization, và phải đo lại coverage.

### 3.6. Sanity check bắt buộc: cực đại phải ở ~0.5

Vì payoff tuyến tính, một calibrator đúng đặc tả **phải** đạt cực đại PA quanh ngưỡng 0.5. Nếu `threshold_diagnostic` cho cực đại ở 0.75, đó là bằng chứng **calibrator sai**, không phải bằng chứng ngưỡng đúng. Sửa feature hoặc refit — **đừng chép 0.75 vào production**.

Quan sát trên demo synthetic của `src/abstention.py`: ngưỡng tốt nhất theo lưới = **0.5**, khớp đúng lý thuyết. Đây là test hồi quy cho calibrator.

## 4. Code mẫu (Implementation)

```python
# src/abstention.py — quy tắc quyết định, không phải ngưỡng chép tay
EV_ANSWER       = 2*c - (1 - u)
EV_UNANSWERABLE = 2*u - 1
action = "answer" if EV_ANSWER >= max(0.0, EV_UNANSWERABLE) else (
         "unanswerable" if EV_UNANSWERABLE > 0 else "abstain")
```

Demo synthetic (đã chạy):

```text
always-answer PA 0.2333  vs  policy 0.41 [0.313, 0.497]
coverage 0.873
actions {answer: 262, unanswerable: 19, abstain: 19}
best single threshold = 0.5
answer_coef {'agree': 0.8845, ...}
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Dùng ngưỡng 0.8 chép từ blog | Mất điểm có hệ thống ở $c \in (0.5, 0.8)$ | Dùng `Policy.decide`, không dùng hằng số |
| Bê ngưỡng dev → test | Vi phạm 1.3–30.6 điểm % (arXiv:2608.05064) | Refit hoặc dùng 0.5 lý thuyết với calibrator đã fit |
| Calibrator fit trên FP16, chạy 4-bit | Over-abstention | Refit sau quantize |
| Trộn $c$ và $u$ vào một classifier | $c$ bị chặn dưới | Hai bộ Platt riêng |
| Phát `unanswerable` cho 20% câu khi base rate 8% | PA giảm ~2 điểm nhưng trông như nhiễu | Đo precision/recall **riêng** nhánh unanswerable |
| Chấm type lẫn value | Đánh giá cao hơn thực tế → trả lời quá nhiều | $c$ phải là xác suất đồng thời |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] `Policy.decide` cho kết quả giống `argmax(0, 2c-(1-u), 2u-1)` trên ≥ 1.000 tổ hợp $(c, u)$ sinh ngẫu nhiên.
- [ ] Demo synthetic: ngưỡng tốt nhất = 0.5 ± 0.02.
- [ ] `bootstrap_pa` cho CI 95%, không báo điểm đơn.
- [ ] Có báo cáo riêng precision/recall của nhánh `unanswerable`.
- [ ] Calibration được fit lại sau khi chốt quantization, và có log coverage trước/sau.
- [ ] Có một lần chạy "tắt abstention" để biết trần PA.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
