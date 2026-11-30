# 42: Ràng buộc trên thuộc tính không có trong dữ liệu bị bỏ qua lặng lẽ

**Type:** task
**Status:** done
**Blocked by:** —
**Effort:** M

## Vì sao

Lượt train 3.000 câu: 70 câu gold là `unanswerable`, ta đúng 0, sai 14, abstain 56 (PA −0,20 trên nhóm này). **Pipeline chưa từng trả `unanswerable` lần nào.**

14 câu sai cùng một kiểu: câu hỏi có ràng buộc trên một thuộc tính mà shop không có. Model bỏ ràng buộc đó rồi trả số của toàn bộ tập. Ví dụ:

- "khách ở đường Nguyễn Văn Linh mua bao nhiêu": trả doanh thu của mọi khách (không có cột địa chỉ dùng được);
- "đơn bị huỷ vì giao trễ": trả mọi đơn huỷ (không có lý do huỷ);
- "khách nữ chiếm bao nhiêu % doanh thu", "khách nam mua bao nhiêu" (không có giới tính);
- "lãi gộp tháng 3": trả một con số dù shop không có giá vốn;
- "ai được khách quý mến nhất" (câu chủ quan, rulebook §7).

## Cần làm

- [ ] Phân loại 14 câu sai và 56 câu abstain theo thuộc tính bị thiếu (giới tính, địa chỉ, lý do huỷ, giá vốn, câu chủ quan...).
- [ ] Phát hiện ràng buộc trong câu hỏi mà metric query không thể hiện. Có hai cách:
  - (a) model khai báo ràng buộc chưa ánh xạ được trong `reasoning` hoặc `needs`;
  - (b) luật từ vựng: từ khoá thuộc tính (nam/nữ, địa chỉ/đường, lý do, lãi gộp) mà shop không có dimension hoặc measure tương ứng.
- [ ] Mặc định chuyển câu đó thành **abstain**. Chỉ trả `unanswerable` khi rulebook §7 khớp rõ và đo trên train thấy độ chính xác trên 0,5.
- [ ] Đo trên log train: số câu sai bớt được, số câu đúng mất đi.

## Comments

- 2026-11-15: **chốt cách làm.**
  - (a) Thêm trường tuỳ chọn `unmapped` (danh sách cụm từ trong câu hỏi mà query không thể hiện được) vào JSON của model. Prompt yêu cầu liệt kê, ví dụ `"vì giao trễ"`. Trường khác rỗng thì abstain với lý do `unmapped_constraint`; không tự trả `unanswerable`.
  - (b) Thêm từ chủ quan (`quý mến`, `được lòng`, `dễ thương`...) vào type gate (ticket 33). Câu "Ai được khách quý mến nhất" đang bị trả `'khac'`.
  - Đo bằng Qwen3-14B qua OpenRouter trên mẫu train: 70 câu gold `unanswerable` cộng một mẫu ngẫu nhiên, để biết `unmapped` có cắt nhầm câu đúng không.

- 2026-11-15: **đã làm.**
  - Trường `unmapped` nằm cuối schema; khác rỗng thì abstain với lý do `unmapped_constraint`, stage `gate`.
  - Thêm từ chủ quan vào type gate.
  - Đo bằng Qwen3-14B (OpenRouter) với pipeline mới trên 239 câu train (`data/derived/ticket42_44_probe`, các run `answer_path_eval/*-t42-44-s*`), so với lượt 8B cũ trên cùng câu.
  - Nhóm gold `unanswerable`: câu sai 14 → 1.
  - Nhóm ngẫu nhiên: `unmapped` chặn nhầm 1 câu đúng ("nha thuoc" chỉ chính cửa hàng). Đã thêm vào prompt: không liệt kê cụm chỉ cửa hàng hay mốc thời gian đã nằm trong `time`. Chưa đo lại.
  - Nhóm ngẫu nhiên (150 câu): PA 0,827 → 0,800. 6 trong 8 câu mất là do OpenRouter trả chuỗi rỗng (lỗi hạ tầng), không phải do thay đổi.
