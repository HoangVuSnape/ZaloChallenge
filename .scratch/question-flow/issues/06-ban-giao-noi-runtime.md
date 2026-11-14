# 06: Bàn giao nối luồng vào runtime

Type: grilling
Status: resolved
Blocked by: 03, 05

## Question

Team nối luồng vào runtime thế nào, và bàn giao bằng gì khi code chỉ nằm trên `tuan/preprocessing`?

- `runtime/loop.py`: khi vào một cửa hàng, gọi `apply_dictionary` cho mọi câu, gom prompt viết lại vào một lượt `generate_many`, chạy `accept_rewrite`, rồi truyền `normalized_question` vào `answer_question`. Mặc định `k = 2` trong `predict.sh`.
- Log từng câu thêm gì (câu sau từ điển, câu viết lại, lý do guard bỏ, thời gian lượt viết lại).
- Khi gần hết giờ: bỏ qua lượt viết lại hay vẫn chạy (lượt viết lại batch nên rẻ).
- Bàn giao: một ticket trong `.scratch/answer-path/` của team kèm patch mẫu, hay một PR do team mở; ai review.

## Answer

Không còn là bàn giao: nhánh `feature/integrate-datamate-preprocessing` đã merge vào `tuan/preprocessing` (commit 2d8f0c5), nên nối runtime làm trực tiếp ở đây. Mặc định: cờ `--normalize off|dict|full`, viết lại theo batch mỗi cửa hàng, bỏ lượt viết lại khi còn dưới `2 × reserve_s`, k = 2 khi bật. Triển khai: [13](13-noi-runtime.md).
