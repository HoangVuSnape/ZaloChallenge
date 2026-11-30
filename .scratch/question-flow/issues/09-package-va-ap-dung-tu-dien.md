# 09: Package chuẩn hoá câu hỏi và áp dụng từ điển

**Blocked by:** None (làm được ngay).

**Status:** ready-for-agent

**What to build:**

Tạo `src/datamate/question_preprocessing/` (chỉ import `contracts`, `values`, đúng `tests/test_import_boundaries.py`) với `apply_dictionary(text, entries) -> DictResult`.

- [ ] Định dạng từ điển `abbreviations.tsv` trong package: `variant`, `canonical`, `count`, `businesses`, `source`, `review` (`accepted`/`pending`); `load_dictionary()` chỉ nạp dòng `accepted`.
- [ ] Thay theo từng token nguyên (không thay giữa từ), không phân biệt hoa thường, bỏ qua token chứa chữ số; giữ nguyên dấu câu và khoảng trắng còn lại.
- [ ] `DictResult` giữ câu gốc, câu sau thay, danh sách chỗ sửa `(start, end, variant, canonical)`.
- [ ] Test: `dthu`, `sp`, `bnhiu` thay đúng; `50k`, `SP001`, `k` không đụng; từ trong tên riêng (vd. "Tiệm Sp") chỉ thay khi là token nguyên; câu không có gì để thay trả nguyên văn.
