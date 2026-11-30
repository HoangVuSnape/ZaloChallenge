# 11: Driver duyệt từ điển

**Blocked by:** 09, 10

**Status:** ready-for-human

**What to build:**

Driver xem các mục `eligible` của ticket 10, đổi `review` thành `accepted` cho mục đúng, sửa `canonical` nếu cần, bỏ mục sai.

- [ ] Chép các mục `accepted` vào `src/datamate/question_preprocessing/abbreviations.tsv` (commit được: chỉ là cặp từ, không có câu hỏi hay dữ liệu cửa hàng).
- [ ] Ghi vào ticket: số mục nhận, số mục bỏ, ví dụ bị bỏ và lý do.
