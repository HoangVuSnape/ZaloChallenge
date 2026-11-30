---
id: "01_open_questions"
title: "Open Questions — Cần chốt với BTC trước khi huấn luyện"
category: "reviews"
status: "resolved"
last_updated: "2026-11-07"
author: "Big Pickle"
model: "big-pickle"
role: "Reviewer"
source_ref: "Official_competition_rules.md; data/raw/train/rulebook.md"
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

| # | Câu hỏi | Trạng thái | Câu trả lời & nguồn |
|---|---|---|---|
| Q1 | "15B cộng dồn" tính thế nào? Embedding/reranker có tính? | ✅ Đã chốt | Cộng **tổng tất cả** model dùng lúc inference (LLM, embedding, reranker, classifier), **kể cả khi không load cùng lúc**, MoE tính toàn bộ tham số. Nguồn: Rule 2, `Official_competition_rules.md` §2. |
| Q2 | Gold `percent` là `10` hay `0.1`? | ✅ Đã chốt | **Số phần trăm**: 12,4 % → `12.4`; `0.124` là sai. Làm tròn 2 chữ số thập phân, giảm ra số âm. Nguồn: `Official_competition_rules.md`, rulebook §1 & §9. |
| Q3 | `abstain` trên câu unanswerable được 0 hay −1? | ✅ Đã chốt | Abstain luôn = **0** bất kể đáp án. Trả lời bất kỳ giá trị nào cho câu unanswerable = **−1**; chỉ `unanswerable` mới được +1. Nguồn: `Official_competition_rules.md`. |
| Q4 | "Tuần rồi", "tháng này" theo lịch hay rolling? | ✅ Đã chốt | **Theo lịch.** Tuần bắt đầu thứ Hai; "tuần này" = thứ Hai của tuần chứa hôm nay → hết hôm nay; "tuần trước/tuần rồi" = **cả** tuần liền trước (T2–CN); "tháng này" = tháng chứa as-of date, tới hết ngày đó; "N ngày gần nhất" gồm hôm nay. Nguồn: rulebook §2, `Official_competition_rules.md`. ⚠️ Rulebook khác nhau giữa các split → luôn đọc `/data/rulebook.md` lúc chạy. |
| Q5 | 6 giờ có tính load model, build DB, đọc/ghi file? | ✅ Đã chốt | **Có tính tất cả**, kể cả load model. Private test ~500 câu. Nguồn: Rule 7, `Official_competition_rules.md` §7. |
| Q6 | `list` dùng dấu phân cách gì? `table` dạng gì? | ✅ Đã chốt | `list` = **mảng JSON** có thứ tự (1 phần tử vẫn là mảng). `table` = `{"columns": [...], "rows": [[...]]}`, cột đầu là tên đối tượng, ô số là JSON number. Nguồn: `Official_competition_rules.md`, rulebook §9. |
| Q7 | Lịch âm nằm ở đâu, phạm vi năm nào? | ✅ Đã chốt | **Một file** `/data/calendar.csv` (không phải thư mục). Cột: `date,weekday,lunar_day,lunar_month,lunar_year,lunar_leap,holiday`; 1.461 ngày. Nguồn: `Official_competition_rules.md` §3.1, dữ liệu train. |
| Q8 | Có được dùng public test để fit ngưỡng abstain / calibration không? | ✅ Đã chốt (phần lớn) | **Không fit trên dữ liệu test.** Rule 6: không dùng public/private test để huấn luyện, không thu thập đáp án test "by any means"; Docker guide §8: "Never train on public/private test data or collect test answers"; Thể lệ §4.2: không dùng nhãn thủ công hay dự đoán của người trên tập validation/test. → Ngưỡng, calibration, prompt few-shot chỉ lấy từ **train (`answers.jsonl`) + dữ liệu tự sinh**, và phải khai báo trong `data_manifest.json`. **Được:** xem điểm public leaderboard như tham chiếu để so sánh *cả cấu hình* (Rule tab: "for reference only during development"), tối đa 5 lần/ngày. **Cấm:** tự gán nhãn câu public test; nộp nhiều biến thể để dò đáp án từng câu; bất kỳ điều chỉnh nào dựa trên private test (image đã đóng băng, không có người can thiệp). **Vùng xám duy nhất:** chọn giá trị ngưỡng bằng cách so điểm LB của các lần nộp chỉ khác ngưỡng → tránh, hoặc hỏi aichallenge@zalo.me. Lưu ý: private test có loại hình kinh doanh mới và rulebook khác, nên ngưỡng overfit public test cũng khó tổng quát. |
| Q9 | Có được dùng training data để fit calibration? | ✅ Đã chốt | **Được** (Rule 6). Train có `answers.jsonl` để tự chấm PA. |

## 4. Code mẫu (Implementation)

Không áp dụng.

## 5. Rủi ro & Trường hợp biên

| Rủi ro | Hậu quả |
|---|---|
| Không hỏi mà đoán Q2/Q4 | Mất điểm hệ thống, không tự phát hiện được |
| Hỏi quá muộn (sau khi freeze) | Không kịp sửa kiến trúc |
| Nhận câu trả lời không chính thức rồi dựa vào | Không bảo vệ được khi re-run |

## 6. Checklist

- [x] Q1–Q9 đã được trả lời bởi tài liệu chính thức (2026-11-07); Q8 còn một vùng xám nhỏ (xem bảng).
- [ ] Mỗi câu trả lời nhận được đã được ghi vào file ảnh hưởng tương ứng.
- [x] Q2 và Q4 được trả lời **trước** khi viết pipeline serialize.

---

> [!INFO] **Agent Attribution**
> Tài liệu này được khởi tạo bởi **Big Pickle (big-pickle)** vào ngày 2026-11-03.
> Cập nhật trạng thái bởi **Claude Code (Claude Opus 5.5)** vào ngày 2026-11-07.
