# 43: Tên khách hoặc mặt hàng trong đáp án còn dính mã hoặc số điện thoại

**Type:** task
**Status:** ready-for-agent
**Blocked by:** —
**Effort:** S

## Vì sao

Dạng `list` có PA thấp nhất trên lượt train 3.000 câu: +0,45 (đúng 118, sai 31, abstain 44). Một nhóm sai là do định dạng, không phải tính toán sai. Ví dụ:

- ta trả `['Cao Long Minh (0321806537)', 'Ông Quang Hoàng', ...]`;
- gold là `['Cao Long Minh', 'Ông Quang Hoàng', ...]`.

Tên hiển thị đang ghép thêm mã hoặc số điện thoại để tách các khách trùng tên.

## Cần làm

- [ ] Liệt kê các câu `list`, `string`, `table` sai mà sau khi bỏ phần `(…)` cuối tên thì khớp gold, kể cả `alias`.
- [ ] Đọc rulebook §9 (cách ghi đáp án) để chốt cách hiển thị tên trùng: gold dùng tên, còn `alias` có thể là mã.
- [ ] Sửa phần định dạng đáp án (không sửa dữ liệu gold), có test.
- [ ] Đo lại trên log train.

## Comments
