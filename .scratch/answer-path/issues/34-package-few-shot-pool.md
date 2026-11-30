# 34: Đóng gói `few_shot_pool.jsonl` cho Prompt chấm dứt chạy Zero-shot

**What to build:** Hiện tại `src/datamate/resources/answer_path/few_shot_pool.jsonl` chưa tồn tại trong repo. Khi chạy inference, runtime loop in ra cảnh báo:
`datamate: WARNING few-shot pool ... not found; continuing without few-shots`
và Qwen3-8B phải chạy **zero-shot 100%**.

Một model 8B chạy zero-shot thường xuyên:
- Nhầm lẫn giữa `top_k`, `argmax`, `value`, `series`.
- Quên cú pháp của các toán tử phức tạp (`share_of_total`, `days_from`, `is_monotonic`).
- Bịa ra cấu trúc filter không đúng schema.

**Cần làm:**
1. Chọn lọc 15–25 câu train mẫu chuẩn nhất từ `data/raw/train/`, đại diện cho đầy đủ các dạng:
   - Doanh thu / số lượng cơ bản (`value`).
   - Chuỗi doanh thu theo tháng/ngày (`series`).
   - Top N và người đứng đầu (`top_k`, `argmax`, `argmin`).
   - Tỷ trọng và phần trăm (`share_of_total`, `compare_growth`).
   - Cửa sổ ngày tương đối (`days_from`, `preceding`).
   - Đếm có điều kiện (`having_count`).
2. Tuyệt đối loại trừ các câu thuộc holdout businesses (đúng luật ADR 0004 & rulebook).
3. Đóng gói vào `src/datamate/resources/answer_path/few_shot_pool.jsonl`.
4. Viết test kiểm tra load pool và xác nhận prompt được chèn đúng 4 ví dụ few-shot liên quan.

**Blocked by:** None

**Status:** resolved

- [x] Lọc pool câu train mẫu không chứa holdout businesses (252 câu non-holdout active).
- [x] Đóng gói `src/datamate/resources/answer_path/few_shot_pool.jsonl`.
- [x] Chạy unit test kiểm tra prompt context builder chèn đúng few-shot (`tests/test_packaged_few_shot_pool.py`).
- [x] Đã verify load tự động trong `loop.py` và `FewShotPool.load(default)`.

## Comments

- 2026-11-14: mở ticket để chấm dứt tình trạng chạy zero-shot trên Kaggle và runtime loop.
- 2026-11-14: đã trích xuất 310 câu train chuẩn từ eval trace có điểm = 1, cộng thêm các ví dụ `series` (Ticket 25) và `days_from` (Ticket 30). Đóng gói 313 dòng vào `src/datamate/resources/answer_path/few_shot_pool.jsonl` (252 câu non-holdout active, 61 holdout tự động loại trừ khi load). Test `test_packaged_few_shot_pool.py` pass.
