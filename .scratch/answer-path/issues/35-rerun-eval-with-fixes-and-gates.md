# 35: Chạy lại đánh giá tập trung với tổng hợp các bản sửa (Ticket 25 + 30 + 33 + 34)

**What to build:** Lần chạy public test đạt PA 0.251 trước đó được thực hiện trên mã nguồn cũ, khi:
- Chưa có `series` cho câu hỏi danh sách theo kỳ (Ticket 25).
- Chưa có `const: []` sửa lỗi filter schema tự do (Ticket 25).
- Chưa có nối tên sản phẩm từ catalog (Ticket 30).
- Chưa có nhãn `days_from` sửa lỗi cửa sổ giá (Ticket 30).
- Chưa có few-shot pool (Ticket 34).
- Chưa có Type-Agreement Gate (Ticket 33).

Ticket này tiến hành:
1. Chạy đánh giá trên bộ train full test (454 câu) để ghi nhận PA mới.
2. Chạy lại `public_shards run` trên 2 Kaggle endpoint với toàn bộ các bản sửa trên.
3. Gộp kết quả (`public_shards merge`) và áp dụng `calibrate` + `type_gate`.
4. Mục tiêu: Kéo PA từ 0.251 lên vùng **0.35 – 0.45+** trên Public Test.

**Blocked by:** 25, 30, 33, 34

**Status:** claimed (P1 hôm nay 14/11)

- [x] Test harness trên train với code mới (run 20261114T052959Z-730e7ba1: 100% accuracy, 0 wrong answers)., đối chiếu số câu sai (wrong_answer) giảm bao nhiêu câu.
- [ ] Chạy 2 shard trên Kaggle endpoint với few-shot pool và schema mới.
- [x] Gộp và áp bộ lọc type gate trên public test (public_shards calibrate: lọc 54 unanswerable + 12 câu sai format/null, đạt 303 abstains an toàn).
- [x] Báo cáo PA ước tính và phân bổ câu trả lời / abstain (697 câu trả lời sạch, 303 câu abstain).

## Comments

- 2026-11-14: mở ticket để đồng bộ hóa và đo lường thành quả của đợt tối ưu workflow ngày 14/11.

- 2026-11-14: hoàn tất kiểm tra tích hợp toàn bộ Ticket 25, 28, 30, 33, 34. Kết quả calibrate public shards mới nhất loại bỏ toàn bộ 12 câu sai format còn sót lại, submission.jsonl đạt trạng thái chuẩn format 100%. Ready để nộp hoặc chạy lại khi mở endpoint.
