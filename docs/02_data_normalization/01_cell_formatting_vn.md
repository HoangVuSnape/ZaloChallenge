---
id: "01_cell_formatting_vn"
title: "Cell Formatting VN — Số, ngày, thời gian tương đối và định dạng đáp án"
category: "data_normalization"
status: "draft"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Data Engineer"
source_ref: "src/vn_normalize.py; VialectBench 2608.10414; arXiv:2610.31422"
tags:
  - vietnamese
  - number-format
  - date-parsing
  - relative-time
---

# Cell Formatting VN — Số, ngày, thời gian tương đối và định dạng đáp án

## 1. Mục tiêu (Objective)

Đặc tả cách chuẩn hoá **giá trị ô** và **câu hỏi** sang dạng máy hiểu được, và cách **phát ngược lại** đúng định dạng mà grader mong đợi. Đây là module rẻ nhất và cũng là nơi mất điểm oan nhiều nhất.

## 2. Bối cảnh & Ràng buộc (Context & Constraints)

- Grader so **exact match theo type**, không partial credit. `1.5` vs `1500000` vs `"1,5 triệu"` là ba kết quả khác nhau về điểm.
- Số kiểu Việt Nam: `.` phân cách nghìn, `,` phân cách thập phân, `(1.234)` là âm.
- Ngày: Excel serial, `dd/mm/yyyy`, `T3/2024`, `Q3/2024`, `2024-Q3`.
- Câu hỏi dùng teencode/viết tắt (`sp`, `dt`, `cn`, `bh`, `ko`, `dc`).
- **Giữ dấu trong prompt.** Bỏ dấu làm giảm **9.51–15.47** macro-F1 — mức giảm lớn nhất trong các nhiễu loạn đã đo (arXiv:2610.31422). Chỉ bỏ dấu cho **khoá so khớp**.
- Chuẩn hoá phương ngữ/viết tắt có lợi ích đo được: thiệt hại trung bình **2.82%** và **QA là task giảm mạnh nhất** (VialectBench, arXiv:2608.10414).

## 3. Đặc tả kỹ thuật (Specification)

### 3.1. `parse_number` — số kiểu Việt Nam

| Input | Output | Ghi chú |
|---|---|---|
| `1.234` | `1234` | `.` là phân cách nghìn |
| `1.234,5` | `1234.5` | có `,` ⇒ `,` là thập phân, `.` là nghìn |
| `1,5` | `1.5` | một dấu phẩy, không có dấu chấm ⇒ thập phân |
| `(1.234)` | `-1234` | ngoặc = âm (kế toán) |
| `500k` | `500000` | hậu tố `k`/`K`/`nghìn` |
| `1,5 tr` | `1500000` | hậu tố `tr`/`triệu`/`M` |
| `12.500.000đ` | `12500000` | bỏ ký hiệu tiền |
| `15%` | `15` | giữ dạng phần trăm thô, type do nơi gọi quyết định |

**Nguyên tắc bất biến:** một ô không bao giờ tự nói `1.234` là 1234 hay 1.234. Xem §3.2.

### 3.2. `infer_numeric_style` — suy theo **cột**, không theo ô

Đếm phiếu trên toàn cột và chỉ chốt khi bằng chứng rõ:

| Bằng chứng trong cột | Kết luận |
|---|---|
| Có ít nhất một giá trị dạng `1.234,5` | `,` = thập phân, `.` = nghìn |
| Có `1,5` và không có `1.234` | `,` = thập phân |
| Chỉ có `2.000` | **mơ hồ — không bỏ phiếu**, dùng prior của cột/đơn vị |
| Có `1.234.567` (≥ 2 dấu chấm) | `.` = nghìn chắc chắn |

Đây là lý do `parse_number` phải nhận `style` từ cột, không tự quyết từng ô.

### 3.3. `parse_date`

| Input | Output |
|---|---|
| Excel serial `45000` | ngày tương ứng (epoch 1899-12-30, có xử lý leap bug) |
| `01/03/2026` | mơ hồ dd/mm vs mm/dd → dùng `style` của cột |
| `T3/2024`, `tháng 3/2024` | `2024-03` |
| `Q3/2024`, `2024-Q3` | `2024-Q3` (giữ dạng quý, không ép về ngày) |
| `2024` | `2024` (giữ dạng năm) |

**Không bao giờ ép quý/năm về ngày cụ thể** — grader có thể so `date` theo đúng độ phân giải của gold.

### 3.4. `resolve_relative` — nguồn lỗi âm thầm số một

| Cụm | `calendar` | `rolling7` |
|---|---|---|
| "tuần rồi" | thứ Hai–Chủ nhật **tuần trước** | 7 ngày kết thúc hôm qua |
| "tháng này" | 1 → hết tháng hiện tại | 30 ngày kết thúc hôm nay |
| "quý này" | đầu quý → hết quý | 90 ngày |

Hai định nghĩa lệch nhau **tới 6 ngày** và **không thể phát hiện từ định dạng output** — cả hai đều trả về một con số trông hợp lý. Vì vậy:

1. Tham số `last_week` được chốt **một lần** trong rulebook và ghi vào `run_config.json`.
2. `as_of_date` là mốc duy nhất, không dùng `today()` của hệ thống.
3. "cùng kỳ năm ngoái" = `same_period_last_year(window)`, xử lý 29/02.

### 3.5. Lịch âm — chỉ tra bảng

Không bao giờ tự tính chuyển đổi âm–dương. Chỉ tra **bảng lịch được cấp** trong data package. Nếu không tra được → flag `lunar_miss` → nhánh quyết định chuyển sang `abstain`, vì đoán sai lịch âm lệch tới **một tháng**.

### 3.6. `expand_abbreviations` — Chuẩn hóa viết tắt, sửa lỗi Telex và giải tỏa nhập nhằng theo domain

#### 3.6.1. Dữ liệu thực nghiệm trên 3.000 câu hỏi thật của Zalo Challenge
Quét toàn bộ 3.000 câu hỏi trong tập train cho thấy tần suất người dùng sử dụng viết tắt, teencode và lỗi gõ bàn phím Unikey xuất hiện dày đặc:

| Viết tắt / Teencode | Số lần xuất hiện | Ví dụ trong dữ liệu thật | Ý nghĩa chuẩn hóa |
|---|---:|---|---|
| `dthu` | **482** | *"thang 7/2026 co bao nhiu don co dthu tu 55.000 dong tro len"* | `doanh thu` |
| `bn`, `bnhiu`, `bao nhiu` | **580** | *"ti le don huy la bnhiu %"*, *"quán bán đc bn ly"* | `bao nhiêu` |
| `dc`, `đc` | **229** | *"sp bán dc nhiều nhất tuần rồi là gì"* | `được` |
| `hnay`, `hqa` | **72** | *"check gium hnay kho còn tồn bnhiu"* | `hôm nay`, `hôm qua` |
| `sp` | **13** | *"Top 3 sp bán nhiều nhất tháng 3 năm 2026"* | `sản phẩm` |
| `ko`, `k`, `hok` | **22** | *"nha thuoc ban hang k ke don dc bao nhieu tien"* | `không` |
| **Lỗi Telex Unikey** | Thường gặp | *"bán qua **ddieenj thoại**"*, *"đến **heets** ngày"*, *"mặt hàng **ees**"* | `điện thoại`, `hết`, `ế` |

#### 3.6.2. Cơ chế vì sao LLM dễ bị "lừa" hoặc suy giảm hiệu năng khi gặp viết tắt
1. **Nhập nhằng ngữ nghĩa (Polysemy) phụ thuộc vào ngành hàng:**
   - Từ `cn`: Có thể là **công nợ** (kế toán), **chi nhánh** (cửa hàng chuỗi), hoặc **Chủ nhật** (lịch).
   - Từ `dt`: Có thể là **doanh thu**, **điện thoại** (kênh bán), hoặc **diện tích**.
   - Từ `bh`: Có thể là **bán hàng** (sổ bán hàng), **bảo hành** (điện tử), hoặc **bảo hiểm**.
   - Nếu để LLM tự đoán mà không cấp ngữ cảnh nghiệp vụ, model rất dễ map nhầm sang tên cột sai trong database (ví dụ chọn cột `chi_nhanh` thay vì `cong_no`).
2. **Hiện tượng băm nát Token (Subword Fragmentation):**
   - Khi gặp từ chuẩn: `điện thoại` được Tokenizer mã hóa thành 1-2 tokens ngữ nghĩa quen thuộc.
   - Khi gặp lỗi gõ dính phím Unikey như `ddieenj thoại` hay teencode `bnhiu`, bộ Tokenizer (BPE/WordPiece) sẽ băm nhỏ từ này thành 4-6 subwords rời rạc (`['d', 'dien', 'j']`), làm suy giảm nghiêm trọng cơ chế Attention và khả năng liên kết thực thể (Entity Grounding).
3. **Bằng chứng học thuật:**
   - Theo **VialectBench (arXiv:2608.10414)**: Question Answering (QA) là task bị tụt điểm mạnh nhất khi gặp phương ngữ/viết tắt (giảm trung bình 2.82%).
   - Theo **arXiv:2610.31422**: Nhiễu loạn gõ phím, mất dấu hoặc sai chính tả làm giảm từ **9.51 – 15.47 điểm macro-F1** của mô hình.

#### 3.6.3. Thuật toán chuẩn hóa 4 bước (`QuestionNormalizer`)
Quy trình tiền xử lý câu hỏi chạy trước khi gửi vào Fast-Path hoặc LLM Slow-Path (chi phí tính toán < 1ms):

```mermaid
flowchart LR
    A["Câu hỏi thô<br/>'thang 7 dthu qua ddieenj thoại la bnhiu'"] 
    --> B["Bước 1: Sửa lỗi gõ dính phím Telex<br/>(ddieenj -> điện thoại)"]
    --> C["Bước 2: Mở rộng Teencode & Viết tắt chuẩn<br/>(dthu -> doanh thu, bnhiu -> bao nhiêu)"]
    --> D["Bước 3: Giải tỏa nhập nhằng theo Domain<br/>(cn -> công nợ nếu shop không có chi nhánh)"]
    --> E["Câu hỏi chuẩn ngữ nghĩa<br/>'tháng 7 doanh thu qua điện thoại là bao nhiêu'"]
```

1. **Bước 1 (Telex Autocorrect):** Sửa lỗi dính phím Unikey phổ biến:
   - `ddieenj` → `điện`, `thoaij` → `thoại`, `heets` → `hết`, `ees` → `ế`, `cuar` → `của`.
2. **Bước 2 (General Teencode Mapping):** Áp dụng từ điển toàn cục:
   - `dthu` → `doanh thu`, `sp` → `sản phẩm`, `bn` / `bnhiu` / `bao nhiu` → `bao nhiêu`, `hnay` → `hôm nay`, `dc` / `đc` → `được`, `ko` / `k` → `không`.
3. **Bước 3 (Domain-Scoped Resolution):** Phân xử các từ nhập nhằng dựa vào cấu trúc của chính SME đó:
   - Tra cứu `business_id` trong `SMERegistry` hoặc `rule_card.yaml`:
     - Nếu SME **không có bảng/cột `chi_nhanh`** → `cn` được chốt là `công nợ`.
     - Nếu SME có chi nhánh → `cn` được chốt là `chi nhánh`.
     - Nếu câu hỏi có từ khóa `kênh`, `gọi` → `dt` là `điện thoại`; nếu đi kèm `tháng`, `tiền`, `tổng` → `dt` là `doanh thu`.
4. **Bước 4 (Duy trì dấu tiếng Việt):**
   - Giữ nguyên toàn bộ thanh dấu tiếng Việt trong câu hỏi đã chuẩn hóa, không được bỏ dấu vì bỏ dấu làm mất ngữ nghĩa trầm trọng khi đưa vào LLM.

### 3.7. `normalize_key` — chỉ dùng cho so khớp

```text
normalize_key(s) = lower(strip_diacritics(s)) với mọi khoảng trắng gộp thành 1
```

**Chỉ dùng cho**: tên cột, alias entity, fuzzy match. **Không dùng** cho nội dung đưa vào model.

### 3.8. `format_answer` — định dạng ngược

| Type | Quy ước | Lưu ý |
|---|---|---|
| `number` | số thô, không phân cách nghìn | `1234.5`, không `1.234,5` |
| `percent` | **phải chốt `10` hay `0.1` từ dev gold** | Sai quy ước mất **toàn bộ** câu hỏi phần trăm |
| `date` | ISO `YYYY-MM-DD`, hoặc giữ độ phân giải gold (`YYYY-MM`, `YYYY-Qn`) | Sao chép định dạng gold từ dev |
| `boolean` | phải chốt `true/false` hay `Có/Không` | Đọc từ dev gold |
| `string` | chuỗi gốc, giữ dấu | Không normalize |
| `list` | dấu phân cách phải chốt (`, ` / `;` / `\|`) | Đọc từ dev gold |
| `table` | phải chốt shape (list of objects? TSV?) | Đọc từ dev gold |

## 4. Code mẫu (Implementation)

`src/vn_normalize.py` — API: `parse_number`, `infer_numeric_style`, `parse_date`, `resolve_relative`, `expand_abbreviations`, `normalize_key`, `format_answer`.

```bash
python src/vn_normalize.py     # self-test trên ~20 ca số/ngày/tuần
# → "vn_normalize: all self-tests passed"
```

## 5. Rủi ro & Trường hợp biên (Edge Cases & Risks)

| Rủi ro | Hậu quả | Giảm thiểu |
|---|---|---|
| `percent` `10` vs `0.1` | Mất **toàn bộ** câu phần trăm | Chốt từ dev gold trước khi viết pipeline |
| "tuần rồi" mơ hồ | Lệch 1–6 ngày, không thấy từ output | `run_config.last_week`, không dùng `today()` |
| Bỏ dấu cả prompt | Mất 9.51–15.47 macro-F1 | Bỏ dấu chỉ cho `normalize_key` |
| `identifier_like` bị ép số | Mất `0` đầu, `09xx` → `9e8` | Cờ từ tầng 1, `coerce_numeric=False` |
| Tự tính lịch âm | Lệch tới 1 tháng | Chỉ tra bảng, trượt → `lunar_miss` |
| Quý/năm bị ép về ngày | Grader so `date` sai độ phân giải | Giữ nguyên độ phân giải gold |
| Viết tắt nhập nhằng (`cn`) | Chọn sai nghĩa, sai cả câu | Giữ 2 giả thuyết, phân xử bằng agreement |

## 6. Checklist kiểm thử (Acceptance Criteria)

- [ ] Self-test pass (`vn_normalize: all self-tests passed`).
- [ ] `infer_numeric_style` trả "mơ hồ" cho cột chỉ có `2.000`.
- [ ] `resolve_relative("tuần rồi", as_of)` khác nhau đúng 1–6 ngày giữa hai chế độ, và chế độ được đọc từ `run_config`.
- [ ] `format_answer` cho `percent`, `date`, `boolean`, `list` khớp **đúng byte** với 5 mẫu gold lấy từ dev.
- [ ] `normalize_key` idempotent và không được gọi trong đường build prompt (kiểm tra bằng grep import).

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
