# 44: Đếm mặt hàng không bán được trong kỳ ("mặt hàng ế")

**Type:** task
**Status:** done
**Blocked by:** —
**Effort:** S–M

## Vì sao

Mẫu câu "Có mấy mặt hàng ế, không ai mua cái nào trong giai đoạn X?" lặp lại khoảng 12 lần trong train. Metric query hiện **không diễn đạt được**: mặt hàng không bán thì không có dòng trong `cube_sales`, nên `group_by mat_hang` không tạo ra nhóm có số lượng 0. Model hiểu đúng ý nhưng chỉ có hai đường, cả hai đều hỏng:

- `having_count` thiếu `having` → validator từ chối (abstain);
- `value` với `value_filters so_luong_ban = 0` → trả 0 (sai, nay bị gate ticket 41 chặn).

## Cần làm

- [x] Output mới `unsold_count`, cần `group_by.dimension` (ví dụ `mat_hang`) và `time`, không nhận value filter. Tập thành viên là **mọi thành viên từng xuất hiện trong dữ liệu bán tới hết `as_of`** (mọi trạng thái đơn, trừ các dòng mà dimension loại ra, ví dụ phí phục vụ). Không dùng danh mục `cube_products`: trên 19 câu train, đếm theo danh mục lệch gold ở phần lớn các câu, còn cách này khớp 19/19.
- [x] Đăng ký trong schema, luật ghép trường (`_OUTPUT_NEEDS`), mô tả output trong prompt, compiler SQL (`_unsold_count`), executor.
- [x] ~~Không có danh mục sản phẩm thì báo `data_absent`~~: không cần, vì tập thành viên lấy từ chính dữ liệu bán.
- [x] Test trên gold tổng hợp (`tests/test_unsold_count.py`).
- [x] Đo bằng Qwen3-14B (xem Comments).

## Comments

- 2026-11-15: **đã làm.**
  - Output `unsold_count`: thành viên dimension từng xuất hiện tới `as_of` mà không có measure > 0 trong kỳ. Định nghĩa khớp gold 19/19 khi query đúng.
  - Luật sửa tất định `zero_to_unsold`: `having = 0` hoặc value filter `= 0` trên measure của chính query, ghép với group theo dimension.
  - Đo bằng Qwen3-14B (OpenRouter) với pipeline mới trên 239 câu train (`data/derived/ticket42_44_probe`, các run `answer_path_eval/*-t42-44-s*`), so với lượt 8B cũ trên cùng câu. Nhóm "mặt hàng ế" (19 câu): PA −0,37 → +0,32 (đúng 6, sai 0).
  - Phát lại `zero_to_unsold` trên chính đầu ra đó: **đúng 12**, sai 0 (câu `having_count > 0` bị type gate chặn), 4 câu OpenRouter trả rỗng, 2 câu abstain do `unmapped`.
