# 07: Đo luồng trước khi bật mặc định

Type: grilling
Status: resolved
Blocked by: 02, 04

## Question

Đo gì để biết luồng có giúp trước khi bật mặc định cho bản nộp?

- Offline, không cần runtime: trên 3.000 câu train, tỉ lệ câu bị từ điển sửa, tỉ lệ guard bỏ bản viết lại, số lần làm hỏng số / mã / tên (so với câu gốc), so với `normalized_question` tham chiếu.
- End-to-end (cần team chạy trên nhánh runtime): `eval_train` trên cùng split theo shop với (a) câu gốc, k = 1; (b) luồng mới, k = 2. So điểm, số câu sai, số câu bỏ trống, giây/câu. Bật mặc định chỉ khi điểm tăng thật.
- Ngưỡng quyết định và ai chạy phần (b) khi code nằm ở hai nhánh.

## Answer

Chốt với driver (2026-11-14): đo offline guard và từ điển trên 3.000 câu train ([15](15-do-offline.md)); bật mặc định trong `predict.sh` chỉ khi `eval_train` cùng split theo shop cho điểm (đúng − sai) tăng so với câu gốc k = 1 và giây/câu còn trong ngân sách; không đạt thì ship với cờ tắt ([16](16-eval-train-va-bat-mac-dinh.md)).
