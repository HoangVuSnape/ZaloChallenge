# 13: Nối luồng chuẩn hoá vào runtime

**Blocked by:** 09, 12

**Status:** ready-for-agent

**What to build:**

Trong `src/datamate/runtime/loop.py`, sau khi dựng gold của một cửa hàng: áp từ điển cho mọi câu, lấy cụm đã khớp tên riêng của từng câu (`gold.entity_index().candidates(raw)`), gom mọi prompt viết lại vào **một** lượt `generate_many`, chạy `accept_rewrite`, rồi truyền câu cuối vào `answer_question(normalized_question=...)`.

- [ ] Cờ `--normalize off|dict|full` trong `__main__.py` (mặc định `off` cho tới ticket 16) và trong `RunSettings.record()`; `dict` chỉ áp từ điển, `full` thêm LLM viết lại.
- [ ] Bỏ lượt viết lại (vẫn áp từ điển) khi `remaining() < 2 × reserve_s`; lượt viết lại lỗi thì cả cửa hàng dùng câu sau từ điển, không bỏ trống câu nào vì lý do này.
- [ ] Log từng câu thêm `question_dict`, `question_rewrite`, `rewrite_rejected` (lý do), và log cửa hàng thêm thời gian lượt viết lại.
- [ ] Test trong `tests/test_runtime_loop.py` với model giả: một lượt batch cho cả cửa hàng; câu bị guard bỏ dùng bản từ điển; `off` giữ nguyên hành vi cũ; k = 2 cho lượt 0 đọc câu viết lại, lượt 1 đọc câu gốc.
