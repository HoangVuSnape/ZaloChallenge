# 23: Chọn few-shot theo dạng câu (che giá trị trước khi so)

**What to build:** `query/context.py` chọn few-shot bằng TF-IDF trên từ chưa che, nên ví dụ được chọn theo tên hàng trùng thay vì theo cách hỏi. Che tên hàng/khách (span ứng viên của linking), số và mốc thời gian thành placeholder trước khi tính độ giống, để "bán được bao nhiêu [X] tháng [T]" gặp ví dụ cùng measure. Ý lấy từ DAIL-SQL (chọn ví dụ theo câu đã che giá trị; ghi từ trí nhớ, cần kiểm lại paper).

**Blocked by:** 09 (cần pool nhãn)

**Status:** needs-triage

- [ ] Thêm `few_shot_method = "masked"` cạnh `lexical`, tất định, dùng span từ `EntityCandidate` và resolver thời gian.
- [ ] Pool few-shot chỉ dựng từ split train của seed đang dùng; loại câu cùng business như hiện tại.
- [ ] So `masked` với `lexical` bằng `eval_train` trên cùng split theo shop: PA và tỉ lệ `wrong_answer` do nhầm measure.

## Comments

- 2026-11-14: mở theo `docs/research/07_paper_research.md` mục 10 (nhánh `tuan/preprocessing`) (D8, mục 9.3 hạng 2). Mục tiêu là lỗi chọn nhầm measure mà query vẫn hợp lệ (ticket 13).
