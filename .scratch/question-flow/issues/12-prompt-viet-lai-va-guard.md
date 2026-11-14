# 12: Prompt viết lại câu và guard

**Blocked by:** 09

**Status:** ready-for-agent

**What to build:**

Trong package: `rewrite_prompt(text) -> (prompt, schema)` và `accept_rewrite(raw, dict_result, llm_output, protected) -> RewriteResult`.

- [ ] Prompt tiếng Việt ngắn: viết lại câu cho đủ dấu, đúng chính tả, bỏ viết tắt; giữ nguyên số, ngày, mã, tên riêng; không thêm hay bớt ý; câu đã chuẩn thì trả nguyên văn. Schema JSON `{"question": string}`, độ dài tối đa có giới hạn.
- [ ] Guard theo ticket 03: token chứa chữ số còn đủ; mọi chuỗi trong `protected` còn nguyên (so sau `fold`); độ dài trong khoảng 1/2–2 lần; JSON hỏng cũng tính là vi phạm.
- [ ] `RewriteResult` giữ câu cuối cùng, nguồn (`rewrite` hay `dictionary`), lý do bỏ nếu có.
- [ ] Test: mất số, đổi `SP001`, đổi tên đã khớp, thêm câu dài, JSON hỏng đều quay về câu sau từ điển; câu viết lại hợp lệ được nhận.
