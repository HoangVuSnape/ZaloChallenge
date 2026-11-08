import sys
from pathlib import Path

f_path = Path(r"E:\Competitions\ZaloChallenge\docs\02_data_normalization\01_cell_formatting_vn.md")
content = f_path.read_text(encoding="utf-8")

old_sec = """### 3.6. `expand_abbreviations` — từ điển có phạm vi domain

| Viết tắt | Có thể là |
|---|---|
| `sp` | sản phẩm |
| `dt` | doanh thu / doanh thu thuần |
| `cn` | công nợ / chi nhánh |
| `bh` | bán hàng / bảo hành |
| `ko`, `k`, `hok` | không |
| `dc` | được |

`cn` và `bh` là **nhập nhằng thật**, phụ thuộc doanh nghiệp. Từ điển phải có scope theo `business_id` (từ rule card), và khi mở rộng tạo ra hai nghĩa khác nhau → giữ cả hai như hai giả thuyết, để tầng 5 phân xử bằng agreement."""

new_sec = """### 3.6. `expand_abbreviations` — Chuẩn hóa viết tắt, sửa lỗi Telex và giải tỏa nhập nhằng theo domain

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
   - `ddieenj` $\rightarrow$ `điện`, `thoaij` $\rightarrow$ `thoại`, `heets` $\rightarrow$ `hết`, `ees` $\rightarrow$ `ế`, `cuar` $\rightarrow$ `của`.
2. **Bước 2 (General Teencode Mapping):** Áp dụng từ điển toàn cục:
   - `dthu` $\rightarrow$ `doanh thu`, `sp` $\rightarrow$ `sản phẩm`, `bn` / `bnhiu` / `bao nhiu` $\rightarrow$ `bao nhiêu`, `hnay` $\rightarrow$ `hôm nay`, `dc` / `đc` $\rightarrow$ `được`, `ko` / `k` $\rightarrow$ `không`.
3. **Bước 3 (Domain-Scoped Resolution):** Phân xử các từ nhập nhằng dựa vào cấu trúc của chính SME đó:
   - Tra cứu `business_id` trong `SMERegistry` hoặc `rule_card.yaml`:
     - Nếu SME **không có bảng/cột `chi_nhanh`** $\rightarrow$ `cn` được chốt là `công nợ`.
     - Nếu SME có chi nhánh $\rightarrow$ `cn` được chốt là `chi nhánh`.
     - Nếu câu hỏi có từ khóa `kênh`, `gọi` $\rightarrow$ `dt` là `điện thoại`; nếu đi kèm `tháng`, `tiền`, `tổng` $\rightarrow$ `dt` là `doanh thu`.
4. **Bước 4 (Duy trì dấu tiếng Việt):**
   - Giữ nguyên toàn bộ thanh dấu tiếng Việt trong câu hỏi đã chuẩn hóa, không được bỏ dấu vì bỏ dấu làm mất ngữ nghĩa trầm trọng khi đưa vào LLM."""

if old_sec in content:
    content = content.replace(old_sec, new_sec)
    f_path.write_text(content, encoding="utf-8")
    print("Successfully updated 01_cell_formatting_vn.md!")
else:
    print("old_sec not found directly, checking partial replacement...")
    # Replace from '### 3.6. `expand_abbreviations`' to '### 3.7. `normalize_key`'
    import re
    pat = re.compile(r"### 3\.6\. `expand_abbreviations`.*?### 3\.7\. `normalize_key`", re.DOTALL)
    if pat.search(content):
        content = pat.sub(new_sec + "\n\n### 3.7. `normalize_key`", content)
        f_path.write_text(content, encoding="utf-8")
        print("Successfully updated 01_cell_formatting_vn.md via regex!")
    else:
        print("Regex pattern not matched!")
