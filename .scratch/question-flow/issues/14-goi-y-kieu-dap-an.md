# 14: Gợi ý kiểu đáp án trong prompt

**Blocked by:** None (làm được ngay).

**Status:** ready-for-agent

**What to build:**

`answer_question` tính `expected_answer_type(question)` trên câu gốc và truyền vào `build_context`; prompt có thêm đúng một dòng "Câu hỏi cần đáp án kiểu X" ngay trước câu hỏi khi có kiểu, không có gì khi `None`. Không đổi JSON schema.

- [ ] Tham số `ContextParams.type_hint` (mặc định bật) và cờ `--type-hint/--no-type-hint` cho `eval_train`; `QuestionContext.log()` ghi kiểu đã gợi ý.
- [ ] Dùng lại `question_shape.expected_answer_type`; không thêm regex mới.
- [ ] Test trong `tests/test_query_context.py`: "khách nào mua nhiều nhất" có dòng `string`; câu không khớp mẫu không có dòng nào; enum `output` không đổi.
