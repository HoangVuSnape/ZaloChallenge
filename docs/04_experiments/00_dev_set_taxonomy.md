---
id: "00_dev_set_taxonomy"
title: "Dev Set Taxonomy — Phân loại câu hỏi và đo phân bố thật"
category: "experiments"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Evaluation Designer"
source_ref: "Evaluation.md; Desc.md; EntSQL 2606.03363"
tags:
  - dev-set
  - taxonomy
  - distribution
  - measurement
---

# Dev Set Taxonomy — Phân loại câu hỏi và đo phân bố thật

## 1. Mục tiêu (Objective)

Định nghĩa các trục phân loại để (a) xây dev set cùng phân bố với private test, và (b) **thay thế mọi con số phân bố đang được truyền miệng bằng số đo được**. Không có dev set đúng phân bố thì mọi hiệu chỉnh ngưỡng đều vô nghĩa.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

### 2.1. Cảnh báo về con số "80% câu hỏi là tính toán số liệu"

Trong quá trình thảo luận kiến trúc có xuất hiện phát biểu *"khoảng 80% câu hỏi là tính toán số liệu trên toàn bảng"*. **Phát biểu này không có nguồn.** Đề bài không công bố phân bố; `Evaluation.md` chỉ định nghĩa 7 type + `unanswerable`/`abstain` mà không nói tỉ lệ.

Nó sai theo hướng nguy hiểm: nếu tin 80%, ta dồn hết công sức vào scalar aggregate và bỏ đói `list`, `table`, `boolean`, `string`, `date`. Một câu `table` sai cũng là **−1** như một câu `SUM`. Trước khi có số đo, **thiết kế cho hỗn hợp, không thiết kế cho 80%**.

### 2.2. Kích thước

| Quy mô | Số câu | Dùng được cho |
|---|---|---|
| Tối thiểu | ~600 | Fit Platt 2 tham số, đo PA có CI, phân loại lỗi thô |
| Lý tưởng | 2.000 | Ablation E0–E6 có ý nghĩa; CI ±1–2 điểm |
| Không đủ | < 300 | Không phân biệt được ablation với nhiễu — đừng dùng để chốt ngưỡng |

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Trục 1 — Answer type (bắt buộc, theo `Evaluation.md`)

`number` · `percent` · `string` · `date` · `boolean` · `list` · `table` · `unanswerable`

Mỗi câu trong dev set **phải** có nhãn này, vì `type` sai ⇒ −1 dù value đúng.

### 3.2. Trục 2 — Phép suy luận

| Nhãn | Mô tả | Ví dụ |
|---|---|---|
| `lookup` | Một ô | "Giá niêm yết của SP001 là bao nhiêu?" |
| `filter_count` | Đếm sau lọc | "Có bao nhiêu đơn chưa thanh toán?" |
| `aggregate` | `SUM`/`AVG`/`MIN`/`MAX` | "Tuần rồi bán được bao nhiêu ly?" |
| `group_rank` | `GROUP BY` + sắp xếp + lấy top-$k$ | "SP bán chạy nhất tuần rồi?" |
| `share` | Tỉ lệ / phần trăm | "Chiết khấu chiếm bao nhiêu % doanh thu?" |
| `delta` | So sánh hai kỳ | "Doanh thu tăng bao nhiêu so cùng kỳ năm ngoái?" |
| `multi_hop` | 3+ bảng | "KH mua nhiều nhất của NV doanh số cao nhất tháng trước?" |
| `existence` | Có/không | "Còn khách nào nợ quá 30 ngày không?" |
| `enumerate` | `list` / `table` | "Liệt kê 5 mặt hàng sắp hết hạn" |
| `definition` | Cần rulebook để trả lời | "Doanh thu thuần quý này?" |

### 3.3. Trục 3 — Độ phức tạp cấu trúc nguồn

| Nhãn | Điều kiện |
|---|---|
| `S0` | Một bảng phẳng, $H = 1$, không merge |
| `S1` | Một bảng, $H \ge 2$ hoặc $d \ge 0.10$ |
| `S2` | Nhiều sheet / nhiều file, join được bằng shared key |
| `S3` | Nhiều file, join cần entity resolution (alias/fuzzy) |

### 3.4. Trục 4 — Biểu thức thời gian

`none` · `absolute` · `relative_calendar` · `relative_rolling` · `lunar` · `fiscal`

Trục này quan trọng vì "tuần rồi" có **hai định nghĩa lệch tới 6 ngày** và không thể phát hiện từ output (`01_cell_formatting_vn.md` §3.4). Dev set phải tách riêng để đo thiệt hại của việc chọn sai quy ước.

### 3.5. Trục 5 — Nguồn khó

`clean` · `typo` · `teencode` · `ambiguous_entity` · `ambiguous_metric` · `missing_rule` · `no_data`

`no_data` là nhãn con của `unanswerable`: câu hỏi hợp lệ về ngữ pháp nhưng dữ liệu không đủ.

### 3.6. Giao thức đo phân bố (làm trước mọi ablation)

```mermaid
flowchart LR
    A["dev set ≥ 600 câu"] --> B["Gán 5 nhãn/câu"]
    B --> C["Bảng phân bố type × operation"]
    C --> D{"type nào < 5%?"}
    D -->|có| E["Thêm câu cho type đó<br/>hoặc chấp nhận và ghi rõ"]
    D -->|không| F["Chốt phân bổ công sức"]
    F --> G["Đo base rate unanswerable"]
    G --> H["Tính LR cần thiết<br/>cho ngưỡng 0.5"]
```

**Đầu ra bắt buộc** — bảng sau phải được điền số thật trước khi phân bổ công sức:

| Type | Count | % | PA nếu luôn trả lời sai type này |
|---|---:|---:|---:|
| number | ? | ? | — |
| percent | ? | ? | — |
| string | ? | ? | — |
| date | ? | ? | — |
| boolean | ? | ? | — |
| list | ? | ? | — |
| table | ? | ? | — |
| unanswerable | ? | ? | — |

Và: **base rate `unanswerable` = ?** → từ đó suy ra **LR cần thiết** theo `02_abstain_framework.md` §3.2.

### 3.7. Kiểm tra phân bố có khớp private test không

Không thể so trực tiếp (không có nhãn private). Ba proxy:

1. So phân bố **độ dài câu hỏi** và **tỉ lệ teencode** với một mẫu câu hỏi public nếu có.
2. So phân bố **`business_id`** — nếu dev chỉ có 5 SME thì không đại diện.
3. So phân bố **type** với mẫu output public (nếu BTC công bố ví dụ).

Nếu không có proxy nào: **ghi rõ dev set là xấp xỉ** và giữ ngưỡng lý thuyết 0.5 thay vì ngưỡng fit quá sát.

## 4. Code mẫu (Implementation)

Chưa implement. Dev set lưu dạng JSONL, mỗi dòng:

```json
{"id": "d_0001", "business_id": "biz_local_01", "question": "...", "as_of_date": "2026-03-04",
 "type": "number", "answer": 1234.5,
 "labels": {"operation": "group_rank", "structure": "S1", "time": "relative_calendar",
            "source_difficulty": ["teencode"], "note": "..."}}
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Dev set do chính ta viết câu hỏi | Lệch phân bố so với người thật | Lấy câu từ log thật nếu có; nếu không, ít nhất 2 người viết độc lập |
| Type hiếm (`table`, `list`) bị bỏ qua | Mất điểm ở nhóm ít nhưng chắc chắn có | Đặt sàn 5% mỗi type hoặc ghi rõ rủi ro |
| Base rate `unanswerable` quá thấp | Không đủ mẫu để fit $u$ | Oversample khi **fit**, reweight khi **đánh giá** |
| Câu hỏi mơ hồ không có đáp án duy nhất | Nhãn sai, làm hỏng calibrator | Loại khỏi dev; không "đoán ý" |
| Dev và test khác doanh nghiệp | Rule Card không transfer | Tách SME giữa dev và test, không chia theo câu |
| Chỉ đo PA tổng | Không thấy nhánh `unanswerable` hỏng | Báo cáo riêng precision/recall nhánh unanswerable |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] ≥ 600 câu, ≥ 2 người gán nhãn độc lập, có đo inter-annotator agreement.
- [ ] Mỗi câu có đủ 5 nhãn của §3.1–§3.5.
- [ ] Bảng phân bố ở §3.6 được điền **số thật**, và con số "80%" bị thay thế hoặc bị bác bỏ bằng dữ liệu.
- [ ] Base rate `unanswerable` được đo, kèm LR cần thiết suy ra.
- [ ] Không có SME nào xuất hiện ở cả dev và test.
- [ ] Dev set có ít nhất 30 câu cho mỗi type trong 7 type của `Evaluation.md`.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
