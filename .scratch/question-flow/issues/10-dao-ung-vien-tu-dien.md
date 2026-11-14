# 10: Đào ứng viên từ điển từ cặp câu train

**Blocked by:** None (làm được ngay).

**Status:** ready-for-agent

**What to build:**

Script dev `scripts/experiments/question_preprocessing/mine_abbreviations.py` đọc `data/derived/reference_questions/<run>/questions.jsonl` (chỉ train), dóng hàng token câu gốc với `normalized_question`, rồi xuất ứng viên.

- [ ] Ghi `data/derived/question_preprocessing/abbrev_candidates.tsv` (không commit) đúng các cột của ticket 09, `review = pending`, kèm cột `canonical_share` và 3 ngữ cảnh mẫu.
- [ ] Đánh dấu `eligible` theo luật ticket 02: ≥ 3 lần, ≥ 2 cửa hàng, ≥ 90% cùng dạng chuẩn, không chứa chữ số; ghi riêng danh sách token nhiều nghĩa.
- [ ] Báo cáo số liệu gộp (không câu hỏi nguyên văn) dưới `docs/04_experiments/` theo `00_documentation_guidelines.md`.
- [ ] Test dóng hàng trên vài cặp tổng hợp trong `scripts/experiments/tests/`.
