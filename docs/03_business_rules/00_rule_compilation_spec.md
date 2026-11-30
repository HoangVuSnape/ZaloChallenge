---
id: "00_rule_compilation_spec"
title: "Rule Compilation Spec — Biên dịch README thành Rule Card và SQL View"
category: "business_rules"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "System Architect"
source_ref: "EntSQL 2606.03363; GROUND 2608.26157; 00_documentation_guidelines.md §4"
tags:
  - rulebook
  - rule-card
  - semantic-layer
  - business-rules
---

# Rule Compilation Spec — Biên dịch README thành Rule Card và SQL View

## 1. Mục tiêu (Objective)

Biến `README.md` của từng doanh nghiệp thành tập **Rule Card** có cấu trúc, mỗi card biên dịch được thành một **SQL View** đã verify trên dữ liệu thật. Mục tiêu không phải "tóm tắt README" mà là **loại bỏ quyền quyết định filter khỏi model**.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

- README dài 1–5 KB mỗi doanh nghiệp, ngôn ngữ nghiệp vụ, không có cấu trúc cố định.
- Nhồi cả README vào prompt **làm tăng** lỗi: base **6.8%** → nhồi cả doc **15.9%** → **evidence cô đọng 21.4%** (EntSQL, tr.5).
- `WRONG_FILTER` chiếm **54.6%** lỗi (EntSQL, tr.7). Đây chính là lỗi mà Rule Card sinh ra để chặn.
- Rule Card **phải qua review**. Một rule sai biến một lỗi thành $k$ lỗi — dưới PA có dấu, đó là thứ tệ nhất có thể xảy ra.
- Rulebook **dùng chung** cho mọi doanh nghiệp trong một split; Rule Card là **theo doanh nghiệp**.

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. Schema Rule Card (chuẩn dự án)

Theo `00_documentation_guidelines.md` §4, mỗi card là một file YAML:

```yaml
---
rule_id: "RULE_DOANH_THU_001"
business_id: "biz_118"
name: "Doanh thu thuần theo ngày đặt"
aliases:
  - "doanh thu"
  - "dt"
  - "revenue"
  - "tiền bán hàng"
formula: "SUM(ct.so_luong * ct.don_gia * (1 - ct.chiet_khau))"
default_filters:
  - "don.trang_thai = 'Đã giao'"
  - "don.ngay_huy IS NULL"
  - "don.la_don_tra = 0"
sql_view_template: |
  CREATE OR REPLACE VIEW v_doanh_thu AS
  SELECT don.ngay_dat AS ngay,
         SUM(ct.so_luong * ct.don_gia * (1 - ct.chiet_khau)) AS doanh_thu
  FROM chi_tiet_don ct
  JOIN don ON don.id = ct.don_id
  WHERE don.trang_thai = 'Đã giao'
    AND don.ngay_huy IS NULL
    AND don.la_don_tra = 0
  GROUP BY 1;
gold_verification:
  test_query: "SELECT SUM(doanh_thu) FROM v_doanh_thu WHERE ngay >= DATE '2025-01-01' AND ngay < DATE '2026-01-01'"
  expected_value: 4825000000
---
```

**Khoá mở rộng được phép** (không thay thế khoá chuẩn, chỉ bổ sung):

| Khoá | Kiểu | Mục đích |
|---|---|---|
| `base_table` | string | Bảng gốc, dùng cho `default_filter_check` |
| `time_column` | string | Cột thời gian chuẩn để áp `TimeWindow` |
| `unit` | enum | `VND`, `percent`, `count`… → dùng cho `magnitude_conflict` |
| `grain` | string | `ngay`, `thang`, `quy`, `nam` — dùng cho kiểm tra grain tồn tại |
| `valid_from` / `valid_to` | date | Cạnh thời gian của metric DAG (`03_knowledge_graph_layer.md` §3.7) |
| `precedence` | int | Rule nào override rule nào khi trùng tên |
| `tol` | float | Dung sai so sánh trong `gold_verification` (mặc định 1e-3 tương đối) |

### 3.2. Quy trình biên dịch

```mermaid
flowchart TD
    A["README.md + data_card"] --> B["LLM pass 1: trích candidate rules<br/>1 lần/SME, ~2-4k token"]
    B --> C["Deterministic schema check:<br/>bảng/cột được nhắc có tồn tại?"]
    C -->|không| Z["reject + log missing_column"]
    C -->|có| D["Compile sql_view_template"]
    D --> E["Chạy gold_verification.test_query"]
    E -->|khớp expected_value| F["PROMOTE: view dùng được ở tầng 5"]
    E -->|lệch| G["UNVERIFIED: ghi unverified_metrics<br/>tầng 5 không dùng view"]
    F --> H["Rule Card + view + review note"]
    G --> H
```

Ba nguyên tắc:

1. **Knowledge check trước compile.** Nếu rule nhắc bảng/cột không tồn tại trong `data_card` → reject ngay, không cần chạy SQL. Đây là dùng chính `03_knowledge_graph_layer.md` §3.1 (schema graph) như bộ lọc.
2. **Gold check là cổng duy nhất.** View chỉ được promote khi `test_query` chạy đúng `expected_value` trên **dữ liệu thật**. Không có ngoại lệ "chắc là đúng".
3. **Không promote được thì không dùng.** Ghi vào `unverified_metrics`; tầng 5 quay về SQL tự do + guard `default_filter_check`. Một view không verify còn nguy hiểm hơn không có view.

### 3.3. Vì sao view thắng prompt

Lợi ích không nằm ở tốc độ. Nó nằm ở chỗ: **model không thể quên filter, vì filter không nằm trong quyền quyết định của nó.** Model chỉ sinh mệnh đề `WHERE` thời gian trên một view đã đúng.

Đây là dạng "governed semantic layer" đã có bằng chứng: validate → retry → abstain, với **0 hallucination đo được** trên 6 nhóm lỗi (GROUND, arXiv:2608.26157).

### 3.4. Bảy metric then chốt cần Rule Card

Đây là nơi phần lớn điểm nằm:

| Metric | Vì sao khó |
|---|---|
| Doanh thu | Có thể có **3 định nghĩa** tuỳ doanh nghiệp (gộp VAT, sau chiết khấu, sau trả hàng) |
| Số đơn hợp lệ | "Hợp lệ" là định nghĩa nghiệp vụ, không phải cờ trong dữ liệu |
| Công nợ | Cần biết đã trả bao nhiêu, trả khi nào |
| Tồn kho | Cần biết nhập/xuất/điều chỉnh, và `as_of_date` |
| Chiết khấu | Theo dòng hay theo đơn, trước hay sau thuế |
| Lợi nhuận gộp | Cần giá vốn, thường nằm ở file khác |
| Số khách hàng | Phân biệt khách có giao dịch và khách trong danh bạ |

### 3.5. Cấu trúc Rule Card khi review

Mỗi card khi review phải trả lời được 5 câu:

1. Filter mặc định này đến từ **câu nào** trong README? (trích nguyên văn)
2. Nếu bỏ filter này, số thay đổi bao nhiêu? (đo, không đoán)
3. Metric này áp dụng từ ngày nào đến ngày nào?
4. Có metric khác cùng tên nhưng định nghĩa khác không?
5. `gold_verification` có chạy được **bây giờ** không?

## 4. Code mẫu (Implementation)

Chưa implement. API dự kiến:

```python
extract_rule_candidates(readme_text, data_card) -> list[RuleDraft]
compile_rule(draft, con) -> RuleCard | None      # None = reject ở schema check
verify_rule(card, con) -> tuple[bool, float]     # (ok, actual_value)
promote(card) -> None                            # ghi rule_cards/<metric>.yaml
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| Rule sai nhưng verify pass do `expected_value` cũng sai | Sai hàng loạt, tự tin cao | `expected_value` phải lấy từ nguồn độc lập (báo cáo có sẵn của doanh nghiệp) |
| Hai rule cùng alias | Model gọi nhầm metric | `precedence` + log xung đột khi compile |
| README mâu thuẫn nội bộ | Không biết chọn định nghĩa nào | Ghi cả hai, `precedence` theo vị trí/độ cụ thể, flag để review |
| Rule đúng nhưng chỉ áp dụng một giai đoạn | Sai ở câu hỏi ngoài giai đoạn | `valid_from`/`valid_to` bắt buộc khi README có mốc thời gian |
| README dùng từ địa phương không có trong từ điển | Alias trượt → model dùng SQL tự do | Fallback `default_filter_check` vẫn chạy |
| View promoted nhưng dữ liệu đổi giữa dev và test | Gold check cũ vô hiệu | Verify lại mỗi lần build, không cache cross-run |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] Mỗi Rule Card validate được theo schema ở §3.1 (khoá bắt buộc đủ, không thừa khoá lạ).
- [ ] 100% card promoted có `gold_verification` chạy đúng trên dữ liệu SME thật.
- [ ] Card bị reject có log lý do (`missing_column`, `verify_failed`, `ambiguous`).
- [ ] `unverified_metrics` được tầng 5 đọc và **không** dùng view tương ứng.
- [ ] Với mỗi metric then chốt ở §3.4: có ít nhất một card hoặc một quyết định rõ ràng "không có định nghĩa trong README".
- [ ] Không có card nào chứa giá trị hard-code từ test set (kiểm tra §Rule 4 của đề bài).

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
