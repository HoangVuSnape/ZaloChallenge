# 01: Đào ứng viên từ điển từ cặp câu train

Type: task
Status: resolved

## Question

Từ 3.000 cặp `question` → `normalized_question` trong `data/derived/reference_questions/20261112T090019Z-1a14c438.../questions.jsonl` (model lớn viết lại offline, chưa review), dóng hàng từng token để rút ra các cặp viết tắt / thiếu dấu / sai chính tả → dạng chuẩn. Ghi cho mỗi cặp: số lần, số business, các dạng chuẩn khác nhau đã gặp (một nghĩa hay nhiều nghĩa), vài ngữ cảnh mẫu, và có trùng với số / mã / tên riêng không.

Kết quả là một bảng ứng viên (trong `data/derived/`, không commit) và một báo cáo tổng hợp (chỉ số liệu gộp) dưới `docs/04_experiments/`. Không chấp nhận mục nào; ticket 02 quyết. AFK.

## Answer

Gộp vào triển khai: việc đào ứng viên thành ticket [10 Đào ứng viên từ điển](10-dao-ung-vien-tu-dien.md), vì luật nhận mục (ticket 02) đã chốt được mà không cần số liệu trước.
