import sys
from pathlib import Path

f_path = Path(r"E:\Competitions\ZaloChallenge\docs\01_architecture\04_semantic_cube_and_metric_layer.md")
content = f_path.read_text(encoding="utf-8")

old_sec = "## 3. Cơ Chế Định Tuyến Lai (Hybrid Interaction Protocol)"

new_sec = """## 3. Cơ Chế Định Tuyến Lai (Hybrid Interaction Protocol)

### 3.0. Tầng Tiền Xử Lý Câu Hỏi (Question Normalizer & Telex Cleaner)
Trước khi câu hỏi được đưa vào bất kỳ luồng nào (Fast-Path hay Slow-Path), câu hỏi phải đi qua module `QuestionNormalizer` (xem chi tiết tại `docs/02_data_normalization/01_cell_formatting_vn.md` §3.6):
1. **Sửa lỗi dính phím Unikey/Telex:** Khắc phục tình trạng Tokenizer băm nhỏ token (`ddieenj thoại` -> `điện thoại`, `heets` -> `hết`, `ees` -> `ế`).
2. **Mở rộng Teencode & Viết tắt chuẩn:** Giải mã `dthu` (482 lần trong dataset) -> `doanh thu`, `bn/bnhiu` (580 lần) -> `bao nhiêu`, `dc/đc` (229 lần) -> `được`, `hnay` (60 lần) -> `hôm nay`.
3. **Giải tỏa nhập nhằng theo Domain (Domain-scoped Polysemy):** Phân xử `cn` thành `công nợ` hay `chi nhánh`, `dt` thành `doanh thu` hay `điện thoại` dựa trên lược đồ bảng của chính SME đó."""

content = content.replace(old_sec, new_sec)

# Also update Section 4
old_sec4 = """1. **`src/zalochallenge/semantic/cube_builder.py`**:
   - Chịu trách nhiệm nhận các `CleanedTable` từ tầng Ingestion và tạo 3 Dynamic Views `cube_sales`, `cube_inventory`, `cube_debt` trong DuckDB session."""

new_sec4 = """0. **`src/zalochallenge/nlp/question_normalizer.py`**:
   - Engine tiền xử lý câu hỏi: sửa lỗi gõ Telex, mở rộng teencode (`dthu`, `bnhiu`, `sp`), và phân giải từ nhập nhằng (`cn`, `dt`) theo domain SME.
1. **`src/zalochallenge/semantic/cube_builder.py`**:
   - Chịu trách nhiệm nhận các `CleanedTable` từ tầng Ingestion và tạo 3 Dynamic Views `cube_sales`, `cube_inventory`, `cube_debt` trong DuckDB session."""

content = content.replace(old_sec4, new_sec4)

f_path.write_text(content, encoding="utf-8")
print("Successfully updated 04_semantic_cube_and_metric_layer.md!")
