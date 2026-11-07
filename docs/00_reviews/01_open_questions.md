---
id: "01_open_questions"
title: "Open Questions — Cần chốt với BTC trước khi huấn luyện"
category: "reviews"
status: "open"
last_updated: "2026-11-03"
author: "Big Pickle"
model: "big-pickle"
role: "Reviewer"
source_ref: "Rule_submission.md; Evaluation.md"
tags:
  - open-questions
  - clarification
---

# Open Questions — Cần chốt với BTC trước khi huấn luyện

## 1. Mục tiêu (Objective)

Gom các câu hỏi mà **câu trả lời làm thay đổi kiến trúc**, tách khỏi đặc tả kỹ thuật để không lẫn "điều đã biết" với "điều đang đoán".

## 2. Bối cảnh & Ràng buộc

Mỗi câu dưới đây có một **giả định mặc định** đang được dùng trong `docs/`. Nếu BTC trả lời khác, phải sửa đúng file được ghi ở cột "Ảnh hưởng".

## 3. Đặc tả kỹ thuật (Specification) — Danh sách câu hỏi

| # | Câu hỏi | Giả định đang dùng | Ảnh hưởng nếu sai |
|---|---|---|---|
| Q1 | "15B cộng dồn" tính theo tổng các model **khác nhau**, hay model lớn nhất **resident**? Embedding/reranker có tính? | Tính tổng tất cả → 13.4B | Nếu chỉ tính lớn nhất: quay lại phương án 14B + verifier nhỏ (`01_architecture/00_system_blueprint.md` §3.2) |
| Q2 | Gold `percent` là `10` hay `0.1`? | Chưa biết — chờ dev gold | Sai quy ước mất **toàn bộ** câu hỏi phần trăm (`02_data_normalization/01_cell_formatting_vn.md` §3.8) |
| Q3 | `abstain` trên câu **unanswerable** có được 0 không, hay cũng bị −1? | Được 0 (theo `Evaluation.md`: abstain = 0) | Nếu bị −1, nhánh `unanswerable` thành bắt buộc, không còn là lựa chọn (`01_architecture/02_abstain_framework.md` §3.1) |
| Q4 | "Tuần rồi", "tháng này" định nghĩa theo **lịch** hay **rolling**? | Chưa chốt — `run_config.last_week` | Lệch 1–6 ngày, **không phát hiện được từ output** |
| Q5 | 6 giờ có tính thời gian load model, build DuckDB, đọc/ghi file? | Có tính tất cả | Nếu không tính load: có thêm ~10 phút |
| Q6 | `list` dùng dấu phân cách gì? `table` là list-of-objects hay TSV? | Chờ dev gold | Mất điểm hàng loạt ở type `list`/`table` |
| Q7 | Lịch âm: bảng tra được cấp nằm ở đâu, phạm vi năm nào? | Trong `/data/calendar/` | Nếu thiếu, mọi câu hỏi âm lịch phải abstain |
| Q8 | Ngưỡng `P(re-run)` có được dùng **cùng** test set không? | Không biết | Ảnh hưởng khả năng refit ngưỡng trên phân phối test |
| Q9 | Có cho phép dùng `training data` công bố để fit calibration không? | Cho phép | Nếu không, phải fit trên dev tự tạo |

## 4. Code mẫu (Implementation)

Không áp dụng.

## 5. Rủi ro & Trường hợp biên

| Rủi ro | Hậu quả |
|---|---|
| Không hỏi mà đoán Q2/Q4 | Mất điểm hệ thống, không tự phát hiện được |
| Hỏi quá muộn (sau khi freeze) | Không kịp sửa kiến trúc |
| Nhận câu trả lời không chính thức rồi dựa vào | Không bảo vệ được khi re-run |

## 6. Checklist

- [ ] Q1–Q9 đã gửi BTC.
- [ ] Mỗi câu trả lời nhận được đã được ghi vào file ảnh hưởng tương ứng.
- [ ] Q2 và Q4 được trả lời **trước** khi viết pipeline serialize.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
