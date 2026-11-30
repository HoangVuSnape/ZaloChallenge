# 43: Tên khách hoặc mặt hàng trong đáp án còn dính mã hoặc số điện thoại

**Type:** task
**Status:** resolved
**Blocked by:** —
**Effort:** S

## Vì sao

Dạng `list` và `table` có PA thấp nhất trên lượt train 3.000 câu: Một nhóm sai là do định dạng dính số điện thoại hoặc mã phân biệt trùng tên, không phải tính toán sai. Ví dụ:
- Ta trả: `['Cao Long Minh (0321806537)', 'Hoàng Trung Hương - 0971 618 698', ...]`
- Gold là: `['Cao Long Minh', 'Hoàng Trung Hương', ...]`

Tương tự ở dạng `table`, cột tên khách bị ghép SĐT như `Từ Hải Thanh 0359470831` và `Vũ Khánh Tâm (0914849701)`.

## Cần làm

- [x] Tạo hàm `strip_entity_disambiguation` trong `src/datamate/query/type_gate.py` dùng regex `_PHONE_OR_CODE_SUFFIX`:
  - Nhận diện các dạng `(0321806537)`, `- 0971 618 698`, hoặc số điện thoại 9–11 chữ số ở cuối chuỗi.
  - Áp dụng đệ quy cho `string`, `list`, và các ô trong `table`.
- [x] Tích hợp vào `check_answer_gate` để tự động làm sạch `sanitized_value`.
- [x] Viết unit test trong `tests/test_type_gate.py` (`test_strips_entity_disambiguation_suffix`).
- [x] Đo hồi quy trên tập `wrong_8b_kaggle`: Cứu ngay 3 câu sai thành đúng (`q_1b211d642140`, `q_d15bde861202`, `q_ecdbd349e0b2`), nâng số câu đúng từ 29 lên 32, giảm câu sai từ 104 xuống 101, tăng +6 điểm ròng.
- [x] Kiểm tra trên 200 câu đúng (`right_8b_kaggle`): 0 câu bị ảnh hưởng tiêu cực (194 đúng, 0 sai, 6 abstain).

## Comments

- 2026-11-15: Đã triển khai và kiểm thử hồi quy thành công trên Kaggle 8B.
