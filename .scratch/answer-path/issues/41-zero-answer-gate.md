# 41: Chặn đáp án tổng bằng 0 (filter không khớp thực thể)

**Type:** task
**Status:** done
**Blocked by:** —
**Effort:** S

## Vì sao

Lượt train đủ 3.000 câu (`data/derived/train_shards/merged_calibrated`, PA 0,732) có 53 câu trả `number` hoặc `percent` bằng đúng 0: **50 câu sai, 3 câu đúng**. Số 0 gần như luôn có nghĩa là filter không khớp dòng nào, chứ không phải số thật bằng 0:

- linking chọn sai thực thể: "Gofen bán được bao nhiêu viên", trả 0, gold 588;
- giá trị filter không tồn tại: "doanh thu đơn bán qua điện thoại", trả 0;
- thuộc tính không có trong dữ liệu: "khách nam mua bao nhiêu", trả 0, gold `unanswerable`.

Phân bố 53 câu theo `output`:

| `output` | sai | đúng |
|---|---|---|
| `value` | 34 | 1 (đếm "mặt hàng ế", 0 là đúng) |
| `share_of_total` | 11 | 0 |
| `having_count` | 4 | 0 |
| `compare` | 1 | 2 (thay đổi 0% là hợp lệ) |

## Cần làm

- [x] `check_answer_gate(..., output=...)`: với `output` thuộc `value`, `share_of_total`, `having_count` mà đáp án `number`/`percent` bằng 0, trả `keep=False`, `reason="zero_total"`. Không chặn `compare`, `trend`, các output xếp hạng.
- [x] Truyền `output` từ `answer_question` và từ `public_shards calibrate`.
- [x] Test ở `tests/test_type_gate.py`.
- [x] Đo lại trên log train 3.000 câu.

## Rủi ro

Câu mà 0 là đáp án thật (ví dụ "bao nhiêu đơn bị huỷ" khi không có đơn nào) sẽ thành abstain. Trên train tỉ lệ là 1 đúng trên 50 sai, nên vẫn lợi rõ.

## Comments

- 2026-11-15: đã làm.
  - `ZERO_SUSPECT_OUTPUTS` và tham số `output=` trong `src/datamate/query/type_gate.py`.
  - Truyền `output` từ `answer_question` và `public_shards calibrate`.
  - 2 test mới ở `tests/test_type_gate.py`.
  - **Đo trên train 3.000 câu** (áp lên `merged_calibrated`): PA **0,7323 → 0,7483** (+0,016). Chặn 49 câu sai và 1 câu đúng; abstain 405 → 455.
  - Public test (chỉ đếm, không dùng đáp án): luật chặn 42/709 câu đã trả lời.
  - Muốn submission public có luật mới thì chạy lại `public_shards calibrate`.
